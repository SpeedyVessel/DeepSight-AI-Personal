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
from rmq_client import Rmq_Receiver, Rmq_Publisher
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

def load_data_and_setup_vector_store(data_records: list[dict]) -> Milvus:
    """
    Builds the RAG index using the provided list of JSON records (dictionaries).
    Fix: Explicitly cast metadata values to string to satisfy Milvus schema requirements.
    """
    
    # --- DEFINE THE EXPECTED COLUMN MAPPING (MANDATORY FOR FILTERING) ---
    MANDATORY_COLS = {
        'mgrs_col': 'grid',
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
    
    documents = []
    mandatory_col_names = list(MANDATORY_COLS.values())
    
    # Iterate directly over the list of dictionaries
    for index, record in enumerate(data_records):

        # --- 2. Build Dynamic Content from All Other Keys ---
        weather_details = []
        for key, value in record.items():
            if key not in mandatory_col_names:
                key_name = key.replace('_', ' ').strip()
                value_str = _safe_str_cast(value, default_prefix="N/A") 
                weather_details.append(f" - {key_name}: {value_str}")
        
        # --- 3. Construct Final Document Content ---
        mgrs_coord = _safe_str_cast(record.get("grid"), "UNKNOWN_GRID")
        content = (
            f"Record for MGRS grid coordinate {mgrs_coord}. "
            f"Weather metrics:\n{chr(10).join(weather_details)}"
        )

        doc = Document(
            # NOTE: page_content is still needed for chunking/display, but Milvus uses the metadata field for its schema.
            page_content=content, 
            metadata={ 
                'mgrs': mgrs_coord,
                'source': f'weather_record_{index}',
                'url': record.get('url', 'unknown')       
            }
        )
        documents.append(doc)

    print(f"Data Loader: Created {len(documents)} documents from {len(data_records)} records")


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
            print(f"Milvus Setup: Appending to '{collection_name}'")
            # Load the existing collection
            vector = Milvus(
                embeddings,
                collection_name=collection_name,
                connection_args=milvus_connection_args,
                auto_id=True
            )
            # Add new docs
            vector.add_documents(docs)  # docs = list of Document objects
        else:
            print(f"Milvus Setup: Creating new collection '{collection_name}'")
            vector = Milvus.from_documents(
                docs,
                embeddings,
                collection_name=collection_name,
                connection_args=milvus_connection_args,
                auto_id=True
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

        print(f"\n--- Indexing Request Received: {len(message)} records ---")

        # Build the new vector store and update the global reference
        vector_store = load_data_and_setup_vector_store(message)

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
    max_attempts = 3
    sleep_seconds = 30
    while vector_store is None or llm is None or extraction_chain is None:
        if max_attempts > 0:
            print(f"Waiting on vector store for {sleep_seconds} before retrying")
            max_attempts -= 1
            time.sleep(sleep_seconds)
        
    # Check if the vector store is initialized and LLM is ready
    if vector_store is None or llm is None or extraction_chain is None:
        error_msg = "RAG Error: Core components (Vector Store or LLM) are not initialized. Please ensure the 'indexing_requests' queue was processed successfully."
        print(error_msg)
        response_payload = {"original_prompt": question, "error": error_msg, "timestamp": time.time()}
        try: 
            publisher.publish("rag.response", response_payload)
        except:
            publisher.ensure_connection()
            time.sleep(3)
            publisher.publish("rag.response", response_payload)
        return
        
    try:
        request_id = message.get('request_id')
        mgrs_query = message.get('grid')  # ← Get from message!
        print(f"RAG Step 1 (Extraction): MGRS identified: {mgrs_query}")

        # Step 2: Retrieve relevant documents with Milvus filter
        search_kwargs = {"k": 8}
        if mgrs_query:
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
            "job_id": request_id,
            "original_prompt": question,
            "grid": mgrs_query,
            "retrieved_count": len(retrieved_docs),
            "summary": llm_response_text.strip(),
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
    try:
        publisher.publish("rag.response", response_payload)
    except:
        publisher.ensure_connection()
        time.sleep(3)
        publisher.publish("rag.response", response_payload)
    print(f"--- RAG Processing Finished ---")

if __name__ == '__main__':

    # Dictionaries of routing keys : handlers
    # Routing keys are messages you would like to receive.
    # handlers are any callable code (can be object, method, lambda etc)
    handlers = {
        "rag.process": process_rag_query,
        "rag.index": handle_indexing_request
    }

    # Dictionary of queue name : routing key
    # These are the queues you consume from, along with routing keys
    queue_bindings ={
        "rag_requests": "rag.process",
        "rag_data": "rag.index"
    }

    # This builds your receiver object, and will spawn a thread for each entry in your queue_bindings dictionary
    # Everytime you get a message it will be routed to the appropriate handler in your handlers dictionary
    receiver = Rmq_Receiver(rmq_host, exchange_name, queue_bindings, handlers)
    receiver.consume()

    while True:
        time.sleep(1)