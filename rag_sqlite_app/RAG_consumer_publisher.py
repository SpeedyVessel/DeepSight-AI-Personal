import os
import sys
import time
import json
import pika
import pandas as pd # Kept for future flexibility, though not used for primary data loading here
import uuid
import logging, signal

from typing import Optional
from pydantic import BaseModel, Field
from rmq_client import Rmq_Receiver, Rmq_Publisher

# LangChain and Vector Store Imports
from langchain_community.llms import Ollama
from langchain.docstore.document import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_community.embeddings import OllamaEmbeddings
from langchain_community.vectorstores import Milvus
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import PydanticOutputParser

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
    ]
)
#RMQ publisher setup
exchange_name = "events"
rmq_host = os.getenv('RMQ_HOST', 'rmq_broker')

# this object will be passed into your code.  allowing you to call publisher.publish(<routing_key>, dict[str, any]) 
# that's it for the publisher!
publisher = Rmq_Publisher(rmq_host, exchange_name)

def shut_down(sig, frame):
     logging.info(f"Shutting down")
     publisher.close()
     sys.exit(0)

signal.signal(signal.SIGINT, shut_down)   # Ctrl+C
signal.signal(signal.SIGTERM, shut_down)  # Docker stop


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


# --- RABBITMQ MESSAGE HANDLERS ---

def handle_indexing_request(message):
    """Callback function for incoming dataset/indexing messages."""
    global vector_store
    
    try:
        # Expecting the entire dataset as a list of dictionaries in the message body
        print(f"\n--- Indexing Request Received: {len(message)} records ---")
        if isinstance(message, dict) and "date" in message:
            dates = message.get("date", [])
            temps = message.get("temperature_2m", [])
            precip = message.get("precipitation", [])
            pressure = message.get("pressure_msl", [])
            wind = message.get("wind_speed_10m", [])

            data_records = []
            for i in range(len(dates)):
                record = {
                    "DateFull": dates[i],
                    "GridCoordinates": message.get("mgrs_grid", "UNKNOWN"),
                    "temperature_2m": temps[i] if i < len(temps) else None,
                    "precipitation": precip[i] if i < len(precip) else None,
                    "pressure_msl": pressure[i] if i < len(pressure) else None,
                    "wind_speed_10m": wind[i] if i < len(wind) else None,
                }
                data_records.append(record)
        else:
            data_records = message

        # Build the new vector store and update the global reference
        new_vector_store = load_data_and_setup_vector_store(data_records)
        vector_store = new_vector_store
        
        print("--- Indexing Complete. RAG Processor is ready for queries. ---")
        
    except json.JSONDecodeError:
        print(f"Indexing Error: Failed to decode JSON body. Nacking.")
    except Exception as e:
        print(f"Indexing Error: Failed during vector store creation: {e}")
        import traceback
        traceback.print_exc()


def process_rag_query(message):
    question = message.get("prompt", "")

    """Executes the RAG pipeline for a given question and publishes the answer."""
    print(f"\n--- RAG Processing Started for: '{question}' ---")
    
    # Check if the vector store is initialized and LLM is ready
    if vector_store is None or llm is None or extraction_chain is None:
        error_msg = "RAG Error: Core components (Vector Store or LLM) are not initialized. Please ensure the 'indexing_requests' queue was processed successfully."
        print(error_msg)
        response_payload = {"original_prompt": question, "error": error_msg, "timestamp": time.time()}
        publisher.publish("rag.response", response_payload)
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
    publisher.publish("rag.response", response_payload)
    print(f"--- RAG Processing Finished ---")

if __name__ == '__main__':

    # Dictionaries of routing keys : handlers
    # Routing keys are messages you would like to receive.
    # handlers are any callable code (can be object, method, lambda etc)
    handlers = {
        "rag.process": process_rag_query,
        "rag.index": handle_indexing_request,
        "newdata.weather": handle_indexing_request
    }

    # Dictionary of queue name : routing key
    # These are the queues you consume from, along with routing keys
    queue_bindings ={
        "rag_requests": "rag.process",
        "rag_data": "rag.index",
        "web_data": "newdata.weather"
    }

    # This builds your receiver object, and will spawn a thread for each entry in your queue_bindings dictionary
    # Everytime you get a message it will be routed to the appropriate handler in your handlers dictionary
    receiver = Rmq_Receiver(rmq_host, exchange_name, queue_bindings, handlers)
    receiver.consume()

    while True:
        time.sleep(1)