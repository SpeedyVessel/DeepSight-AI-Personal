import os
import sys
import time
import json
import pika
import pandas as pd # Kept for future flexibility, though not used for primary data loading here
import uuid

from typing import Optional
from pydantic import BaseModel, Field

# LangChain and Vector Store Imports
from langchain_community.llms import Ollama
from langchain.docstore.document import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_community.embeddings import OllamaEmbeddings
from langchain_community.vectorstores import Milvus
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import PydanticOutputParser

# --- RAG PIPELINE COMPONENTS (Moved to global scope for reuse) ---

# --- 1. LLM SETUP ---
ollama_host = os.getenv('OLLAMA_HOST', 'http://localhost:11434')
try:
    # NOTE: Ollama will be running as a Docker service named 'ollama' in your compose file
    llm = Ollama(model="mistral", base_url=ollama_host)
    print("RAG Processor: Successfully connected to the Mistral model.")
except Exception as e:
    print(f"RAG Processor: Failed to connect to the Ollama model. Error: {e}")
    # In a real service, you might want to retry or handle this gracefully.
    # For now, we will allow it to continue to allow the file to be generated, 
    # but the subsequent code will likely fail without the connection.
    llm = None 
    # sys.exit(1) # Commented out to allow file generation

# --- 2. ENTITY EXTRACTION MODEL (MGRS) ---
class Location(BaseModel):
    mgrs: Optional[str] = Field(description="The Military Grid Reference System (MGRS) coordinate string mentioned in the question.")

parser = PydanticOutputParser(pydantic_object=Location)

extraction_prompt = ChatPromptTemplate.from_messages([
    ("system",
     """You are a helpful assistant that extracts a single, complete MGRS coordinate string (e.g., 16S CC 74332 32906) from a user's question.
    CRITICAL: You must remove all spaces from the MGRS string before returning it (e.g., 16SCC7433232906). Please only return a JSON object with the string value, and do not include any other text.
     If a coordinate is not mentioned, return null.

     Example 1: What was the weather at 12S 43500 50000? -> {{"mgrs": "12S 43500 50000"}}
     
     {format_instructions}
     """),
    ("user", "{input}")
])
# Only create the chain if llm is successfully initialized
if llm:
    extraction_chain = extraction_prompt | llm | parser
else:
    extraction_chain = None
    print("Warning: LLM chain not initialized due to connection error.")

# --- 3. RAG PROMPT TEMPLATE ---
rag_prompt_template_string = """
Answer the following question based only on the provided context.
Provide a concise answer and include the date and MGRS location from the context.
If you don't know the answer, just say that you don't know based on the provided information.

<context>
{context}
</context>

Question: {input}
"""
# ----------------------------------------------------------------------

def setup_rabbitmq_connection():
    """Establishes connection to RabbitMQ with retries."""
    rmq_host = os.getenv('RMQ_HOST', 'rmq_broker')
    max_retries = 10
    retry_delay = 5

    for attempt in range(max_retries):
        try:
            print(f"RMQ Setup: {attempt + 1}/{max_retries}: Connecting to: {rmq_host}...")
            # Pika.ConnectionParameters(host=rmq_host) is often sufficient in Docker Compose
            connection = pika.BlockingConnection(pika.ConnectionParameters(host=rmq_host))
            print("RMQ Setup: Connected Successfully!")
            return connection
        except pika.exceptions.AMQPConnectionError as e:
            if attempt < max_retries - 1:
                print(f"RMQ Setup: Connection failed: {e}. Retrying in {retry_delay}s...")
                time.sleep(retry_delay)
            else:
                print("RMQ Setup: Max retries reached. Exiting.")
                raise e
    return None

def load_data_and_setup_vector_store(data_records: list) -> Milvus:
    """
    Builds the RAG index using the provided list of JSON records (dictionaries).
    Fix: Explicitly cast metadata values to string to satisfy Milvus schema requirements.
    """
    
    # --- DEFINE THE EXPECTED COLUMN MAPPING (MANDATORY FOR FILTERING) ---
    MANDATORY_COLS = {
        'mgrs_col': 'GridCoordinates',
        'date_col': 'DateFull',
    }
    
     # Helper function to guarantee a clean, non-empty string
    def _safe_str_cast(value, default_prefix="UNKNOWN"):
        """
        Ensures the value is a stripped, non-empty string suitable for Milvus scalar fields.
        Avoids complex Pandas reliance for robustness.
        """
        
        if value is None:
            return default_prefix

        # Convert to string and strip whitespace
        s = str(value).strip()
        # --- ADDING THIS LINE TO REMOVE ALL SPACES FOR ROBUST FILTERING ---
        s = s.replace(' ', '')
        # Check for common "empty" string representations like 'nan' or empty string
        s_lower = s.lower()
        # Removed pd.isna() check here
        if not s or s_lower == 'nan' or s_lower == 'none' or s_lower == '<na>':
            return default_prefix
        
        return s
    # --- DATA LOADING AND VALIDATION ---
    try:
        if not data_records:
            raise ValueError("No data records provided for indexing.")
    
        first_record = data_records[0]
    
        if not isinstance(first_record, dict):
            # This handles cases where RabbitMQ might incorrectly parse the JSON list elements
            raise TypeError(f"Expected dictionary record for validation, but got: {type(first_record)}")

        first_record_keys = first_record.keys()
    
        missing_cols = []
        # Check for all required column names defined in MANDATORY_COLS
        for mandatory_key, mandatory_name in MANDATORY_COLS.items():
            if mandatory_name not in first_record_keys:
                missing_cols.append(mandatory_name)

        if missing_cols:
            raise ValueError(f"Data is missing mandatory keys: {missing_cols}. Required: {list(MANDATORY_COLS.values())}. Found keys: {list(first_record_keys)}")
    
        print(f"Data Loader: Successfully received {len(data_records)} records for indexing.")
    
    except Exception as e:
        # Use repr(e) to ensure the full error message is always printed
        print(f"Data Loader: Indexing failed during validation: {repr(e)}")
        raise

    documents = []
    mandatory_col_names = list(MANDATORY_COLS.values())
    
    # Iterate directly over the list of dictionaries
    for index, record in enumerate(data_records):
        # --- 1. Extract Mandatory Data ---
        # CRITICAL FIX: Using the safe cast to ensure consistent, non-empty string types.
        mgrs_coord = _safe_str_cast(record[MANDATORY_COLS['mgrs_col']], default_prefix="UNKNOWN_MGRS")
        date_str = _safe_str_cast(record[MANDATORY_COLS['date_col']], default_prefix="UNKNOWN_DATE")
        
        # --- 2. Build Dynamic Content from All Other Keys ---
        weather_details = []
        for key, value in record.items():
            if key not in mandatory_col_names:
                key_name = key.replace('_', ' ').strip()
                # Ensure values used in content are also sanitized
                value_str = _safe_str_cast(value, default_prefix="N/A") 
                weather_details.append(f" - {key_name}: {value_str}")
        
        # --- 3. Construct Final Document Content ---
        content = (
            f"Record for {date_str} at MGRS grid coordinate {mgrs_coord}. "
            f"The weather station reported the following metrics:\n"
            f"{'\n'.join(weather_details)}"
        )
        doc_id = str(uuid.uuid4())
        doc = Document(
    # NOTE: page_content is still needed for chunking/display, but Milvus uses the metadata field for its schema.
    page_content=content, 
    metadata={    
        
        'date': date_str, 
        'mgrs': mgrs_coord,
        'source':f'weather_record_{index}'        
    }
)
        documents.append(doc)

    text_splitter = RecursiveCharacterTextSplitter(chunk_size=1000, chunk_overlap=200)
    docs = text_splitter.split_documents(documents)
    print(f"Data Loader: Processed data into {len(docs)} chunks.")

    print("Milvus Setup: Creating embeddings and building the vector store...")
    embeddings = OllamaEmbeddings(model="mistral", base_url=ollama_host)
    
    collection_name = "weather_mgrs_data" 
    
    try:
        milvus_connection_args = {
            "host": "standalone", 
            "port": "19530"
        }
        from pymilvus import connections, utility
        connections.connect(
            alias="default",
            host=milvus_connection_args['host'],
            port=milvus_connection_args['port']
        )
        
        if utility.has_collection(collection_name):
            print(f"Milvus Setup: Dropping existing collection '{collection_name}'...")
            utility.drop_collection(collection_name)
        vector = Milvus.from_documents(
            docs,
            embeddings,
            collection_name=collection_name,
            connection_args=milvus_connection_args          
        
        )
        print(f"Milvus Setup: Vector store '{collection_name}' updated successfully.")
        return vector
    except Exception as e:
        print(f"Milvus Setup: An error occurred while creating the Milvus vector store: {e}")
        # Re-raise the exception after logging
        raise


# --- GLOBAL VECTOR STORE AND CONNECTION SETUP ---
vector_store = None # Initialize as None, will be set by the indexing message
rmq_connection = setup_rabbitmq_connection()


# --- RABBITMQ MESSAGE HANDLERS ---

def handle_indexing_request(ch, method, properties, body):
    """Callback function for incoming dataset/indexing messages."""
    global vector_store
    
    try:
        # Expecting the entire dataset as a list of dictionaries in the message body
        data_records = json.loads(body)
        print(f"\n--- Indexing Request Received: {len(data_records)} records ---")
        
        # Build the new vector store and update the global reference
        new_vector_store = load_data_and_setup_vector_store(data_records)
        vector_store = new_vector_store
        
        print("--- Indexing Complete. RAG Processor is ready for queries. ---")
        ch.basic_ack(method.delivery_tag)
        
    except json.JSONDecodeError:
        print(f"Indexing Error: Failed to decode JSON body. Nacking.")
        ch.basic_nack(method.delivery_tag)
    except Exception as e:
        print(f"Indexing Error: Failed during vector store creation: {e}")
        import traceback
        traceback.print_exc()
        ch.basic_nack(method.delivery_tag)


def process_rag_query(question: str, channel, properties):
    """Executes the RAG pipeline for a given question and publishes the answer."""
    print(f"\n--- RAG Processing Started for: '{question}' ---")
    
    # Check if the vector store is initialized and LLM is ready
    if vector_store is None or llm is None or extraction_chain is None:
        error_msg = "RAG Error: Core components (Vector Store or LLM) are not initialized. Please ensure the 'indexing_requests' queue was processed successfully."
        print(error_msg)
        response_payload = {"original_prompt": question, "error": error_msg, "timestamp": time.time()}
        publish_answer(response_payload, channel, properties)
        return
        
    try:
        # Step 1: Extract MGRS coordinate
        location = extraction_chain.invoke({"input": question, "format_instructions": parser.get_format_instructions()})
        mgrs_query = location.mgrs.strip() if location.mgrs else None
        print(f"RAG Step 1 (Extraction): MGRS identified: {mgrs_query}")

        # Step 2: Retrieve relevant documents with Milvus filter
        search_kwargs = {"k": 8}
        if mgrs_query:
            # We enforce that the mgrs metadata field is a string in indexing, 
            # so this filter should now work reliably.
            filter_expr = f'mgrs == "{mgrs_query}"'
            search_kwargs['expr'] = filter_expr
            print(f"RAG Step 2 (Retrieval): Using filter: {filter_expr}")

        retriever = vector_store.as_retriever(search_kwargs=search_kwargs)
        retrieved_docs = retriever.invoke(question)
        print(f"RAG Step 2 (Retrieval): Retrieved {len(retrieved_docs)} documents.")

        # Step 3: Format prompt
        formatted_prompt = rag_prompt_template_string.format(
            input=question,
            context='\n\n'.join([doc.page_content for doc in retrieved_docs])
        )

        # Step 4: Invoke LLM
        llm_response_text = llm.invoke(formatted_prompt)
        print("RAG Step 4 (LLM): Response generated successfully.")
        
        # Assemble final JSON payload
        response_payload = {
            "original_prompt": question,
            "mgrs_filter": mgrs_query,
            "retrieved_count": len(retrieved_docs),
            "llm_answer": llm_response_text.strip(),
            "timestamp": time.time()
        }
        
    except Exception as e:
        print(f"RAG Error: Failed during pipeline execution: {e}")
        import traceback
        traceback.print_exc()
        response_payload = {
            "original_prompt": question,
            "error": str(e),
            "timestamp": time.time()
        }
        
    # --- RabbitMQ Producer Action (Send the answer back) ---
    publish_answer(response_payload, channel, properties)
    print(f"--- RAG Processing Finished ---")


def publish_answer(payload, channel, properties):
    """Publishes the final structured answer to the response queue."""
    channel.queue_declare(queue='rag_responses')
    
    response_queue = 'rag_responses'
    response_body = json.dumps(payload)
    
    channel.basic_publish(
        exchange='',
        routing_key=response_queue,
        body=response_body,
        properties=pika.BasicProperties(
            correlation_id=properties.correlation_id # Use original correlation ID
        )
    )
    print(f"RMQ Producer: Published answer to queue '{response_queue}'")


def callback(ch, method, properties, body):
    """Callback function for incoming RAG query messages."""
    
    # We expect the body to be a JSON string containing the user's prompt
    try:
        message = json.loads(body)
        prompt = message.get("prompt", "")
        
        if not prompt:
            print(f"Consumer: Received empty or invalid message body: {body}. Skipping.")
            ch.basic_ack(method.delivery_tag)
            return

        print(f"Consumer: Received new prompt: {prompt}")
        
        # Process the RAG query
        process_rag_query(prompt, ch, properties)

        # Acknowledge the message to remove it from the queue
        ch.basic_ack(method.delivery_tag)
        
    except json.JSONDecodeError:
        print(f"Consumer: Failed to decode JSON body: {body}. Nacking.")
        ch.basic_nack(method.delivery_tag) # Negative acknowledgment if message is corrupt
    except Exception as e:
        print(f"Consumer: An unexpected error occurred: {e}")
        ch.basic_nack(method.delivery_tag)


def start_consumer(connection):
    """Starts consuming messages from the defined queues."""
    channel = connection.channel()
    
    # 1. Indexing Queue (Receives the dataset)
    channel.queue_declare(queue='indexing_requests')
    channel.basic_consume(queue='indexing_requests', on_message_callback=handle_indexing_request)
    
    # 2. RAG Prompt Queue (Receives user questions)
    channel.queue_declare(queue='rag_prompts')
    channel.basic_consume(queue='rag_prompts', on_message_callback=callback)
    
    # 3. Response Queue (For sending final answers)
    channel.queue_declare(queue='rag_responses')

    print('RAG Consumer: [*] Waiting for messages on "indexing_requests" and "rag_prompts". To exit press CTRL+C')
    
    # Set the QOS to only dispatch one message at a time to this consumer
    channel.basic_qos(prefetch_count=1)
    
    channel.start_consuming()


if __name__ == '__main__':
    if rmq_connection:
        try:
            # The service starts waiting for an indexing request before it can answer queries.
            start_consumer(rmq_connection)
        except KeyboardInterrupt:
            print('RAG Consumer: Interrupted. Closing connection.')
            rmq_connection.close()
            try:
                sys.exit(0)
            except SystemExit:
                os._exit(0)
    else:
        print("RAG Processor failed to start due to connection error.")
