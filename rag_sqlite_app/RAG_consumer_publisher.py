import os
import sys
import time
import json
import pika
import pandas as pd # Kept for future flexibility, though not used for primary data loading here
import uuid
import logging, signal, threading

from typing import Optional
from pydantic import BaseModel, Field
from pymilvus import connections, utility, Collection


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

vector_store_lock = threading.Lock()
#RMQ publisher setup
exchange_name = "events"
rmq_host = os.getenv('RMQ_HOST', 'rmq_broker')

# this object will be passed into code.  allowing to call publisher.publish(<routing_key>, dict[str, any]) 
# that's it for the publisher!
publisher = Rmq_Publisher(rmq_host, exchange_name)

def shut_down(sig, frame):
     logging.info(f"Shutting down")
     publisher.close()
     sys.exit(0)

signal.signal(signal.SIGINT, shut_down)   # Ctrl+C
signal.signal(signal.SIGTERM, shut_down)  # Docker stop

#added to handle time series report coming from webscraper
def preprocess_timeseries_data(report_data: dict) -> list[dict]:
    """
    "Unzips" a single data report containing arrays into a list of 
    dictionaries, one for each timestamp.
    """
    
    # 1. Identify scalar metadata (data that applies to all records)
    scalar_data = {}
    array_data_str = {}
    array_keys = []
    
    for key, value in report_data.items():
        # Check if value is a string that looks like a JSON list
        if isinstance(value, str) and value.startswith('[') and value.endswith(']'):
            array_data_str[key] = value
            array_keys.append(key)
        else:
            scalar_data[key] = value
            
    # 2. Check for the essential 'date' array which we will loop over
    if 'date' not in array_keys:
        logging.warning(f"Skipping report: 'date' array not found. Keys: {report_data.keys()}")
        # Return it as a single (un-processed) record.
        return [report_data]

    # 3. Parse all array strings into Python lists
    parsed_arrays = {}
    try:
        for key in array_keys:
            parsed_arrays[key] = json.loads(array_data_str[key])
    except json.JSONDecodeError as e:
        logging.error(f"Failed to parse JSON array in report: {e}. Data: {array_data_str}")
        return [] # Failed to process
        
    # 4. Get the number of records (based on the 'date' array length)
    try:
        num_records = len(parsed_arrays['date'])
    except TypeError:
         logging.error(f"Failed to get length of 'date' array. Data: {parsed_arrays.get('date')}")
         return []
    
    logging.info(f"Preprocessing 1 report into {num_records} time-step records.")
    
    # 5. "Unzip" the arrays into individual records
    flattened_records = []
    for i in range(num_records):
        new_record = scalar_data.copy() # Start with all scalar data (like grid, url)
        
        # Add the specific value from each array for this index 'i'
        for key in array_keys:
            try:
                # Check if array is long enough (for safety)
                if i < len(parsed_arrays[key]):
                    new_record[key] = parsed_arrays[key][i]
                else:
                    new_record[key] = None # Data was missing for this key at this index
            except (IndexError, TypeError):
                logging.warning(f"Array '{key}' was shorter than 'date' array or not an array.")
                new_record[key] = None
        
        flattened_records.append(new_record)
        
    return flattened_records

# --- RAG PIPELINE COMPONENTS (Moved to global scope for reuse) ---

# --- 1. LLM SETUP ---
ollama_host = os.getenv('OLLAMA_HOST', 'http://localhost:11434')
# --- EMBEDDING MODEL SELECTION (smaller, purpose-built) ---
# This allows to choose a lightweight embedding model like nomic-embed-text
# via Docker env: EMBED_MODEL=nomic-embed-text
# It defaults to nomic-embed-text if not set.
#EMBED_MODEL = os.getenv("EMBED_MODEL", "nomic-embed-text")
try:
    # NOTE: Ollama will be running as a Docker service named 'ollama' in compose file
    llm = Ollama(model="mistral", base_url=ollama_host)
    #llm = Ollama(model=os.getenv("LLM_MODEL", "phi3:mini"), base_url=ollama_host)  

    logging.info("RAG Processor: Successfully connected to the Mistral model.")
except Exception as e:
    logging.error(f"RAG Processor: Failed to connect to the Ollama model. Error: {e}")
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
    logging.warning("Warning: LLM chain not initialized due to connection error.")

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
#index settings
# we'll keep both for now, for future testing
# IVF_FLAT (trainable, good baseline,large dataset,slower)
#tell Milvus what indexing algorithm to use internally for fast similarity search.Uncomment to use:
#INDEX_PARAMS = {"index_type": "IVF_FLAT", "metric_type": "COSINE", "params": {"nlist": 1024}} 
#tell Milvus how the search should behave — how many clusters or graph edges to scan when looking for the most similar vectors.
#SEARCH_PARAMS = {"metric_type": "COSINE", "params": {"nprobe": 16}}

# HNSW (non-trainable, very fast, great recall,fast,small to mid dataset). 
#tell Milvus what indexing algorithm to use internally for fast similarity search
INDEX_PARAMS = {"index_type": "HNSW", "metric_type": "L2", "params": {"M": 16, "efConstruction": 200}}
#tell Milvus how the search should behave — how many clusters or graph edges to scan when looking for the most similar vectors.
SEARCH_PARAMS = {"metric_type": "L2", "params": {"ef": 64}}

# --------------------- DATA INGEST + VECTOR STORE BUILD -----------------------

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

    logging.info(f"Data Loader: Created {len(documents)} documents from {len(data_records)} records")

    text_splitter = RecursiveCharacterTextSplitter(chunk_size=1000, chunk_overlap=200)
    docs = text_splitter.split_documents(documents)
    logging.info(f"Data Loader: Processed data into {len(docs)} chunks.")

    logging.info("Milvus Setup: Creating embeddings and building the vector store...")
    embeddings = OllamaEmbeddings(model="mistral", base_url=ollama_host)
    #embeddings = OllamaEmbeddings(model=EMBED_MODEL, base_url=ollama_host)
    collection_name = "weather_mgrs_data" 
    
    try:
        milvus_connection_args = {
            "host": "standalone", 
            "port": "19530"
        }
        connections.connect(
            alias="default",
            host=milvus_connection_args['host'],
            port=milvus_connection_args['port']
        )
        # 'auto_id=True' tells Milvus to automatically assign a unique ID to each vector
        # Set auto_id=False to manually control vector IDs (needed for updates/deletes).

        if utility.has_collection(collection_name):
            logging.info(f"Milvus Setup: Appending to '{collection_name}'")
            # Load the existing collection
            vector = Milvus(
                embeddings,
                collection_name=collection_name,
                connection_args=milvus_connection_args,
                auto_id=True,
                index_params=INDEX_PARAMS,
                search_params=SEARCH_PARAMS
            )
            # Add new docs
            vector.add_documents(docs)  # docs = list of Document objects
        else:
            logging.info(f"Milvus Setup: Creating new collection '{collection_name}'")
            vector = Milvus.from_documents(
                docs,
                embeddings,
                collection_name=collection_name,
                connection_args=milvus_connection_args,
                auto_id=True,
                index_params=INDEX_PARAMS,
                search_params=SEARCH_PARAMS
            )
            # addition: Load collection to memory after indexing
        # try:
        #     utility.load_collection(collection_name)
        #     logging.info(f"Milvus Setup: '{collection_name}' loaded to memory.")
        # except Exception as e:
        #     logging.warning(f"Milvus Setup: load_collection failed (non-fatal): {e}")
        try:
            coll = Collection(collection_name)   # attaches to existing collection
            coll.load()                          # loads segments to memory
            logging.info(f"Milvus Setup: '{collection_name}' loaded to memory.")
        except Exception as e:
            logging.warning(f"Milvus Setup: collection load failed (non-fatal): {e}")

        logging.info(f"Milvus Setup: Vector store '{collection_name}' updated successfully.")
        return vector
    except Exception as e:
        logging.error(f"Milvus Setup: An error occurred while creating the Milvus vector store: {e}")
        # Re-raise the exception after logging
        raise


# --- GLOBAL VECTOR STORE AND WARM START ---
vector_store = None # Initialize as None, will be set by warm start and/or first indexing 

def warm_start_vector_store(collection_name: str = "weather_mgrs_data") -> Optional[Milvus]:
    """    
    Connects to Milvus, loads an existing collection into memory (if present),
    warms embeddings/LLM, and returns a Milvus vector store handle.
    """
    global llm

    milvus_connection_args = {"host": "standalone", "port": "19530"}
    try:
        # 1) Connect early
        connections.connect(alias="default",
                            host=milvus_connection_args["host"],
                            port=milvus_connection_args["port"])
        logging.info("Warm Start: Connected to Milvus.")

        # 2) Prepare embeddings early (pulls model into memory)
        embeddings = OllamaEmbeddings(model="mistral", base_url=ollama_host)
        try:
            _ = embeddings.embed_query("warmup")
            logging.info("Warm Start: Embeddings model is warm.")
        except Exception as e:
            logging.warning(f"Warmup: embeddings failed (non-fatal): {e}")

        # 3) Warm the LLM so the first real call isn't cold
        if llm is not None:
            try:
                _ = llm.invoke("Warm up and return 'ok'")
                logging.info("Warm Start: LLM is warm.")
            except Exception as e:
                logging.warning(f"Warmup: llm failed (non-fatal): {e}")

        # 4) If the collection exists, load it into memory now
        vector = None
        if utility.has_collection(collection_name):
            try:
                coll = Collection(collection_name)   # attaches to existing collection
                coll.load()                          # loads segments to memory
                logging.info(f"Milvus Setup: '{collection_name}' loaded to memory.")
            except Exception as e:
                logging.warning(f"Milvus Setup: collection load failed (non-fatal): {e}")

            # Create vector store handle pointing to existing collection
            vector = Milvus(
                embeddings,
                collection_name=collection_name,
                connection_args=milvus_connection_args,
                auto_id=True,
                index_params=INDEX_PARAMS,
                search_params=SEARCH_PARAMS,
            )

            # Optional tiny retrieval to warm search path
            #This warmup retrieval doesn’t affect data or indexes
            #one-time micro-query to make sure every part of RAG pipeline is “awake” before handling real tasks(dummy query).
            try:
                retriever = vector.as_retriever(search_kwargs={"k": 1})
                _ = retriever.invoke("warmup")
                logging.info("Warm Start: Retriever path is warm.")
            except Exception as e:
                logging.warning(f"Warmup: retriever failed (non-fatal): {e}")
        
        else:
            logging.warning(f"Milvus Warm Start: Collection '{collection_name}' not found yet (will be created on first ingest).")
            # Return a handle anyway; it will be used to create the collection
            vector = Milvus(
                embeddings,
                collection_name=collection_name,
                connection_args=milvus_connection_args,
                auto_id=True,
                index_params=INDEX_PARAMS,
                search_params=SEARCH_PARAMS,
            )
        return vector

    except Exception as e:
        logging.error(f"Milvus Warm Start: failed with error: {e}")
        return None

# --- RABBITMQ MESSAGE HANDLERS ---

# def handle_indexing_request(message):
#     """Callback function for incoming dataset/indexing messages."""
#     global vector_store
#     try:

#         logging.info(f"\n--- Indexing Request Received: {len(message)} records ---")

#         # Build the new vector store and update the global reference
#         vector_store = load_data_and_setup_vector_store(message)

#         logging.info("--- Indexing Complete. RAG Processor is ready for queries. ---")
        
#     except json.JSONDecodeError:
#         logging.error(f"Indexing Error: Failed to decode JSON body. Nacking.")
#     except Exception as e:
#         logging.error(f"Indexing Error: Failed during vector store creation: {e}")
#         import traceback
#         traceback.print_exc()

#second version that handles different data formats
# def handle_indexing_request(message):
#     """
#     Callback function for incoming dataset/indexing messages.
#     Handles two data formats:
#     1. A LIST of pre-processed records (from data_processor).
#     2. A SINGLE report dictionary (from web_scraper) which may contain
#        time-series arrays that need flattening OR be a "No Data" report.
#     """
#     global vector_store
    
#     all_flattened_records = []
    
#     try:
#         if isinstance(message, list):
#             # --- CASE 1: Data from Data Processor ---
#             # The message is ALREADY a list of flat records.
#             logging.info(f"\n--- Indexing Request Received: {len(message)} pre-processed records (from data_processor) ---")
#             all_flattened_records = message
            
#         elif isinstance(message, dict):
#             # --- CASE 2: Data from Web Scraper ---
#             # The message is a SINGLE report dictionary.
#             item_dict = message
#             grid = item_dict.get('grid', 'UNKNOWN')
#             logging.info(f"\n--- Indexing Request Received: 1 report (from web_scraper) for grid {grid} ---")

#             # Check if this single report is a time-series report
#             if isinstance(item_dict.get('date'), str) and item_dict['date'].startswith('['):
#                 # This is the Time-Series Report example
#                 logging.info("Report is time-series, flattening...")
#                 flattened_records = preprocess_timeseries_data(item_dict)
#                 all_flattened_records.extend(flattened_records)
#             else:
#                 # This is a flat report (e.g., the "No Data" example)
#                 # We can add a filter here to IGNORE "No Data" reports
#                 if item_dict.get("wave_height") == "No Data" or item_dict.get("temperature_2m") == "No Data":
#                      logging.warning(f"Skipping 'No Data' report for grid {grid}. No data to index.")
#                      return # Stop processing, don't index this.
                
#                 logging.info("Report is flat, processing as single record.")
#                 all_flattened_records.append(item_dict)
        
#         else:
#             logging.error(f"Indexing Error: Received message of unexpected type: {type(message)}")
#             return
            

#         if not all_flattened_records:
#             logging.warning("Indexing: No valid records found after preprocessing.")
#             return # Nothing to index

#         # Build the new vector store and update the global reference
#         logging.info(f"Total records to index: {len(all_flattened_records)}")
#         vector_store = load_data_and_setup_vector_store(all_flattened_records)

#         logging.info("--- Indexing Complete. RAG Processor is ready for queries. ---")
        
#     except json.JSONDecodeError:
#         logging.error(f"Indexing Error: Failed to decode JSON body. Nacking.")
#     except Exception as e:
#         logging.error(f"Indexing Error: Failed during vector store creation: {e}")
#         import traceback
#         traceback.print_exc()
 
def handle_indexing_request(message):
    """
    Callback function for incoming dataset/indexing messages.
    This now receives the data AND the prompt to run after indexing.
    """
    global vector_store
    
    # 1. Extract all data from the single job message
    try:
        # Get data from the nested 'data_records' key
        data_to_index = message.get('data_records', []) 
        grid = message.get('grid')
        prompt = message.get('prompt')
        request_id = message.get('request_id')

        if not data_to_index or not grid or not prompt:
            logging.error(f"Indexing Error: Message missing 'data_records', 'grid', or 'prompt'.")
            return

        logging.info(f"\n--- Indexing Request Received: {len(data_to_index)} records for request {request_id} ---")
        
        all_flattened_records = []
        if isinstance(data_to_index, list):
            all_flattened_records = data_to_index
        elif isinstance(data_to_index, dict):
            # ( logic for handling single web-scraper dicts)
            logging.warning("Received single dict for indexing, ensure this is intended.")
            item_dict = data_to_index
            if isinstance(item_dict.get('date'), str) and item_dict['date'].startswith('['):
                logging.info("Report is time-series, flattening...")
                flattened_records = preprocess_timeseries_data(item_dict)
                all_flattened_records.extend(flattened_records)
            else:
                if item_dict.get("wave_height") == "No Data" or item_dict.get("temperature_2m") == "No Data":
                     logging.warning(f"Skipping 'No Data' report for grid {grid}. No data to index.")
                     return 
                
                logging.info("Report is flat, processing as single record.")
                all_flattened_records.append(item_dict)
        else:
            logging.error(f"Indexing Error: 'data_records' is not a list or dict: {type(data_to_index)}")
            return
        
        if not all_flattened_records:
            logging.warning("Indexing: No valid records found after preprocessing.")
            return
        # --- End of block ---

        # 2. Build the vector store
        logging.info(f"Total records to index: {len(all_flattened_records)}")
        vector_store = load_data_and_setup_vector_store(all_flattened_records)
        logging.info(f"--- Indexing Complete for {request_id}. ---")

        # 3. NOW trigger the RAG query
        # We create the message payload that process_rag_query expects
        rag_query_payload = {
            "prompt": prompt,
            "grid": grid,
            "request_id": request_id
        }
        # Call the function directly
        process_rag_query(rag_query_payload) 

    except json.JSONDecodeError:
        logging.error(f"Indexing Error: Failed to decode JSON body.")
    except Exception as e:
        logging.error(f"Indexing Error: Failed during vector store creation: {e}")
        import traceback
        traceback.print_exc() 


def process_rag_query(message):
    question = message.get("prompt", "")

    """Executes the RAG pipeline for a given question and publishes the answer."""
    logging.info(f"\n--- RAG Processing Started for: '{question}' ---")
    # max_attempts = 3
    # sleep_seconds = 30
    # while vector_store is None or llm is None or extraction_chain is None:
    #     if max_attempts > 0:
    #         print(f"Waiting on vector store for {sleep_seconds} before retrying")
    #         max_attempts -= 1
    #         time.sleep(sleep_seconds)
        
    # Check if the vector store is initialized and LLM is ready
    if vector_store is None or llm is None or extraction_chain is None:
        error_msg = "RAG Error: Core components (Vector Store or LLM) are not initialized. Please ensure the 'rag.index' queue was processed successfully."
        logging.error(error_msg)
        response_payload = {"original_prompt": question, "error": error_msg, "timestamp": time.time()}
        try: 
            publisher.publish("rag.response", response_payload)
        except Exception as e:
            logging.error(f"Failed to publish error response: {e}")
            publisher.ensure_connection()
            time.sleep(3)
            publisher.publish("rag.response", response_payload)
        return
        
    try:
        request_id = message.get('request_id')
        mgrs_query = message.get('grid')  # ← Get from message!
        logging.info(f"RAG Step 1 (Extraction): MGRS identified: {mgrs_query}")

        # Step 2: Retrieve relevant documents with Milvus filter
        search_kwargs = {"k": 8}
        if mgrs_query:
            filter_expr = f'mgrs == "{mgrs_query}"'
            search_kwargs['expr'] = filter_expr
            logging.info(f"RAG Step 2 (Retrieval): Using filter: {filter_expr}")

        retriever = vector_store.as_retriever(search_kwargs=search_kwargs)
        retrieved_docs = retriever.invoke(question)
        logging.info(f"RAG Step 2 (Retrieval): Retrieved {len(retrieved_docs)} documents.")

        # Step 3: Format prompt
        formatted_prompt = rag_prompt_template_string.format(
            input=question,
            context='\n\n'.join([doc.page_content for doc in retrieved_docs])
        )

        # Step 4: Invoke LLM
        llm_response_text = llm.invoke(formatted_prompt)
        logging.info("RAG Step 4 (LLM): Response generated successfully.")
        
        # Assemble final JSON payload
        response_payload = {
            "request_id": request_id,
            "original_prompt": question,
            "grid": mgrs_query,
            "retrieved_count": len(retrieved_docs),
            "summary": llm_response_text.strip(),
            "timestamp": time.time()
        }
        
    except Exception as e:
        logging.error(f"RAG Error: Failed during pipeline execution: {e}")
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
    except Exception as e:
        logging.error("Failed to publish RAG response. Re-establishing connection...")
        publisher.ensure_connection()
        time.sleep(3)
        publisher.publish("rag.response", response_payload)
    logging.info(f"--- RAG Processing Finished ---")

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
    # ---- Pre-initialize Milvus + models to avoid first-hit latency ----
    try:
        vector_store = warm_start_vector_store("weather_mgrs_data")
        if vector_store is not None:
            logging.info("Warm Start: vector_store handle is ready.")
        else:
            logging.warning("Warm Start: vector_store handle not created (will initialize on first ingest).")
    except Exception as e:
        logging.error(f"Warm Start: unexpected error: {e}")

    # This builds receiver object, and will spawn a thread for each entry in queue_bindings dictionary
    # Everytime you get a message it will be routed to the appropriate handler in handlers dictionary
    receiver = Rmq_Receiver(rmq_host, exchange_name, queue_bindings, handlers)
    receiver.consume()

    logging.info("RAG processor is running and waiting for messages...")
    while True:
        time.sleep(1)