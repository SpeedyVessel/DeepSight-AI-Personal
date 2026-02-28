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

# --- GLOBAL VECTOR STORE AND WARM START ---

MILVUS_CONNECTION_ARGS = {"alias": "default", "host": "standalone", "port": "19530"}

VECTOR_STORE = None # Initialize as None, will be set by warm start and/or first indexing

EXCHANGE_NAME = "events"

#RMQ publisher setup

# this object will be passed into code.  allowing to call publisher.publish(<routing_key>, dict[str, any])

RMQ_HOST = os.getenv('RMQ_HOST', 'rmq_broker')

PUBLISHER = Rmq_Publisher(RMQ_HOST, EXCHANGE_NAME)


OLLAMA_HOST = os.getenv('OLLAMA_HOST', 'http://ollama:11434')

# --- EMBEDDING MODEL SELECTION  ---

# This allows to choose a lightweight embedding model like nomic-embed-text
# via Docker env: EMBED_MODEL=nomic-embed-text
# It defaults to nomic-embed-text if not set.

EMBED_MODEL = os.getenv("EMBED_MODEL", "nomic-embed-text")

EMBEDDER = OllamaEmbeddings(model=EMBED_MODEL, base_url=OLLAMA_HOST)

def shut_down(sig, frame):

     logging.info(f"Shutting down")

     PUBLISHER.close()

     sys.exit(0)


signal.signal(signal.SIGINT, shut_down)   # Ctrl+C

signal.signal(signal.SIGTERM, shut_down)  # Docker stop


try:

    # NOTE: Ollama will be running as a Docker service named 'ollama' in compose file

    LLM = Ollama(model="mistral", base_url=OLLAMA_HOST)

    #llm = Ollama(model=os.getenv("LLM_MODEL", "phi3:mini"), base_url=ollama_host)  

    logging.info(f"RAG Processor: Successfully connected to the Mistral model.")

except Exception as e:

    logging.error(f"RAG Processor: Failed to connect to the Ollama model. Error: {e}")

    LLM = None

    # sys.exit(1) # Commented out to allow file generation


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

rag_prompt_template_string = """

You are an advisor to the command officers of a sailing vessel.   You must follow these rules:

1. Use ONLY the information in the <context> block. Do NOT use outside knowledge.

2. Answer only about weather, sea state, wave, piracy and operational risk for the given grid/location and time. 

3. If the question is not about weather/sailing/sea conditions/pirate activity, or the context does not contain relevant data, 
clearly say you CANNOT answer from the available database.

4. If there is not enough information in context to answer safely, say that you cannot answer

based on the provided data.

5. Do not answer general questions, about people, history,music, etc. Just say that the database ONLY

contains weather, wave, and piracy metrics and cannot answer that type of question.

6. Base your advice on the information given but if more information is needed state that as well.

Unless otherwise noted the temp is in degrees fahrenheit, wind speed is in knots, and

precipitation is in inches.  

7. At the very end of your answer, always include a section titled "Source" and list the source URLs, one per each line, and only repeat

exactly what appears after 'Source URL:' in the context.


<context>

{context}

</context>


Question: {input}

"""

# TODO We need a new piracy_parse_template_string similar to the prompt string above for the pirate parsing
piracy_parse_template_string = ""

# ------------------------------------------ index settings

# IVF_FLAT (trainable, good baseline,large dataset,slower. keeping it here for future use)

# HNSW (non-trainable, very fast, great recall,fast,small to mid dataset).

#tell Milvus what indexing algorithm to use internally for fast similarity search

INDEX_PARAMS = {"index_type": "HNSW", "metric_type": "L2", "params": {"M": 16, "efConstruction": 200}}

#INDEX_PARAMS = {"index_type": "IVF_FLAT", "metric_type": "COSINE", "params": {"nlist": 1024}}


#tell Milvus how the search should behave — how many clusters or graph edges to scan when looking for the most similar vectors.

SEARCH_PARAMS = {"metric_type": "L2", "params": {"ef": 64}}

#SEARCH_PARAMS = {"metric_type": "COSINE", "params": {"nprobe": 16}}


# --------------------- DATA INGEST + VECTOR STORE BUILD -----------------------

def load_data_and_setup_vector_store(data_records: list[dict]) -> Milvus:

    """

    Builds the RAG index using the provided list of JSON records (dictionaries).

    Fix: Explicitly cast metadata values to string to satisfy Milvus schema requirements.

    """  

    # --- DEFINE THE EXPECTED COLUMN MAPPING (MANDATORY FOR FILTERING) ---

    mandatory_col_names = ["grid"]   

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

    # Iterate directly over the list of dictionaries

    for index, record in enumerate(data_records):

        # --- 2. Build Dynamic Content from All Other Keys ---

        details = []
        is_piracy = False

        for key, value in record.items():
            if key not in mandatory_col_names:
                # Detection logic: if common piracy keys are present, we treat as piracy
                # These are likely to come from the Mistral structured output
                if key.lower() in ["incident", "threat", "vessel", "description", "severity"]:
                    is_piracy = True

                key_name = key.replace('_', ' ').strip()
                value_str = _safe_str_cast(value, default_prefix="N/A")
                details.append(f" - {key_name}: {value_str}")       

        # --- 3. Construct Final Document Content ---

        mgrs_coord = _safe_str_cast(record.get("grid"), "UNKNOWN_GRID")
        label = "Security/Piracy details" if is_piracy else "Weather/Environmental metrics"

        content = (
            f"Record for MGRS grid coordinate {mgrs_coord}. "
            f"{label}:\n{chr(10).join(details)}"
        )

        doc = Document(

            # NOTE: page_content is still needed for chunking/display, but Milvus uses the metadata field for its schema.

            page_content=content,

            metadata={

                'mgrs': mgrs_coord,

                'url': record.get('url', 'unknown')      

            }

        )

        logging.info(f"Document going to be embedded: \n{doc}")

        documents.append(doc)


    logging.info(f"Data Loader: Created {len(documents)} documents from {len(data_records)} records")


    text_splitter = RecursiveCharacterTextSplitter(chunk_size=1000, chunk_overlap=200)

    docs = text_splitter.split_documents(documents)

    logging.info(f"Data Loader: Processed data into {len(docs)} chunks.")  



    logging.info(f"Milvus Setup: Creating embeddings using '{EMBED_MODEL}' and building the vector store...")

    collection_name = "weather_mgrs_data"

    collection = Collection(collection_name)   

    # --- 4. Handle cleanup (Upsert Logic) ---
    # We collect all grids in this batch and delete existing records to ensure a clean "upsert"
    unique_grids = list(set([doc.metadata['mgrs'] for doc in docs]))

    for g in unique_grids:
        results = collection.query(f'mgrs=="{g}"')
        ids_to_delete = [r['pk'] for r in results]
        if ids_to_delete:
            id_strs = ",".join([str(_id) for _id in ids_to_delete])
            expr = f"pk in [{id_strs}]"
            collection.delete(expr)
            logging.info(f"Upsert: Deleted {len(ids_to_delete)} old records for grid: {g}.")

    try:

        VECTOR_STORE.add_documents(docs)        

        logging.info(f"Milvus Setup: Vector store '{collection_name}' updated successfully with {len(docs)} new chunks.")

    except Exception as e:

        logging.error(f"Milvus Setup: An error occurred while creating the Milvus vector store: {e}")

        # Re-raise the exception after logging

        raise



def warm_start_vector_store(collection_name: str = "weather_mgrs_data") -> Optional[Milvus]:

    """    

    Connects to Milvus, loads an existing collection into memory (if present),

    warms embeddings/LLM, and returns a Milvus vector store handle.

    """

    global VECTOR_STORE



    try:

        # 1) Connect early

        connections.connect(**MILVUS_CONNECTION_ARGS)

        logging.info("Warm Start: Connected to Milvus.")

        # Uncomment to delete all collections

        for name in utility.list_collections():

            Collection(name).drop()

            print(f"Dropped collection: {name}")



        # 2) Prepare embeddings early (pulls model into memory)

       

        try:
            warmup_vector = EMBEDDER.embed_query("warmup")
            logging.info(f"Warm Start: Embeddings model ({EMBED_MODEL}) is warm. Vector dimension: {len(warmup_vector)}")
        except Exception as e:
            logging.warning(f"Warmup: embeddings failed (non-fatal): {e}")



        # 3) Warm the LLM so the first real call isn't cold

        if LLM is not None:

            try:

                _ = LLM.invoke("Warm up and return 'ok'")

                logging.info("Warm Start: LLM is warm.")

            except Exception as e:

                logging.warning(f"Warmup: llm failed (non-fatal): {e}")


        # 4) If the collection exists, load it into memory now

        if utility.has_collection(collection_name):

            try:

                Collection(collection_name).load()    # attaches to existing collection and loads segments to memory

                logging.info(f"Milvus Setup: '{collection_name}' loaded to memory.")

            except Exception as e:

                logging.warning(f"Milvus Setup: collection load failed (non-fatal): {e}")


            # Create vector store handle pointing to existing collection

            VECTOR_STORE = Milvus(

                EMBEDDER,

                connection_args=MILVUS_CONNECTION_ARGS,

                auto_id=True,

                index_params=INDEX_PARAMS,

                search_params=SEARCH_PARAMS,

            )

        else:

            init_doc = Document(

                page_content="Schema inference content",

                metadata={

                    'mgrs': 'example',

                    'url': "https://example.com"

                }

            )

            VECTOR_STORE = Milvus.from_documents(

                [init_doc],

                EMBEDDER,

                collection_name=collection_name,

                connection_args=MILVUS_CONNECTION_ARGS,

                index_params=INDEX_PARAMS,

                search_params=SEARCH_PARAMS,

            )

        # Optional tiny retrieval to warm search path

        #This warmup retrieval doesn’t affect data or indexes

        #one-time micro-query to make sure every part of RAG pipeline is “awake” before handling real tasks(dummy query).

        try:

            retriever = VECTOR_STORE.as_retriever(search_kwargs={"k": 1})

            _ = retriever.invoke("warmup")

            logging.info("Warm Start: Retriever path is warm.")

        except Exception as e:

            logging.warning(f"Warmup: retriever failed (non-fatal): {e}")

    except Exception as e:

        logging.error(f"Milvus Warm Start: failed with error: {e}")

        return None   

def handle_indexing_request(message):

    """

    Callback function for incoming dataset/indexing messages.

    Handles two data formats:

    1. A LIST of pre-processed records (from data_processor).

    2. A SINGLE report dictionary (from web_scraper) which may contain

       time-series arrays that need flattening OR be a "No Data" report.

    """

    all_flattened_records = []

 

    try:

        if isinstance(message, list):

            # --- CASE 1: Data from Data Processor ---

            # The message is ALREADY a list of flat records.

            logging.info(f"\n--- Indexing Request Received: {len(message)} pre-processed records (from data_processor) ---")

            all_flattened_records = message

         

        elif isinstance(message, dict):

            # --- CASE 2: Data from Web Scraper ---

            # The message is a SINGLE report dictionary.

            item_dict = message

            grid = item_dict.get('grid', 'UNKNOWN')

            logging.info(f"\n--- Indexing Request Received: 1 report (from web_scraper) for grid {grid} ---")

            # Check if this single report is a time-series report

            if isinstance(item_dict.get('date'), str) and item_dict['date'].startswith('['):

                # This is the Time-Series Report example

                logging.info("Report is time-series, flattening...")

                flattened_records = preprocess_timeseries_data(item_dict)

                all_flattened_records.extend(flattened_records)

            else:

                # This is a flat report (e.g., the "No Data" example)

                # We can add a filter here to IGNORE "No Data" reports

                if item_dict.get("wave_height") == "No Data" or item_dict.get("temperature_2m") == "No Data":

                     logging.warning(f"Skipping 'No Data' report for grid {grid}. No data to index.")

                     return # Stop processing, don't index this.
             

                logging.info("Report is flat, processing as single record.")

                all_flattened_records.append(item_dict)     

        else:

            logging.error(f"Indexing Error: Received message of unexpected type: {type(message)}")

            return         

        if not all_flattened_records:

            logging.warning("Indexing: No valid records found after preprocessing.")

            return # Nothing to index

        # Build the new vector store and update the global reference

        logging.info(f"Total records to index: {len(all_flattened_records)}")



        load_data_and_setup_vector_store(all_flattened_records)

        logging.info("--- Indexing Complete. RAG Processor is ready for queries. ---")     

    except json.JSONDecodeError:

        logging.error(f"Indexing Error: Failed to decode JSON body. Nacking.")

    except Exception as e:

        logging.error(f"Indexing Error: Failed during vector store creation: {e}")

        import traceback

        traceback.print_exc()

def handle_parse_request(message):
    """Uses Mistral to parse raw piracy text into structured fields, publishes result back."""

    if LLM is None:
        logging.error("Parse Error: LLM is not initialized.")
        return

    grid = message.get('grid')
    raw_text = message.get('raw_text', '')
    request_id = message.get('request_id')
    url = message.get('url', 'unknown')

    logging.info(f"\n--- Parse Request Received for grid: {grid} ---")

    try:
        #TODO we'll need this template and maybe some formatting, this is very bare bones
        formatted_prompt = piracy_parse_template_string.format(raw_text=raw_text)

        logging.info("Parse: Invoking LLM for structured extraction...")
        llm_response = LLM.invoke(formatted_prompt)
        logging.info(f"Parse: LLM response received.")

        # Try to parse the JSON response from Mistral
        try:
            parsed_data = json.loads(llm_response.strip())
        except json.JSONDecodeError:
            logging.warning(f"Parse: LLM did not return valid JSON. Raw response: {llm_response}")
            parsed_data = {"raw_llm_response": llm_response.strip(), "parse_error": True}

        # Publish structured data back to data_processor
        response_payload = {
            'grid': grid,
            'url': url,
            'parsed_data': parsed_data,
            'timestamp': time.time(),
        }
        if request_id:
            response_payload['request_id'] = request_id

        PUBLISHER.publish("piracy.parsed", response_payload)
        logging.info(f"--- Parse Complete for grid: {grid} ---")

    except Exception as e:
        logging.error(f"Parse Error: Failed during LLM extraction: {e}")
        import traceback
        traceback.print_exc()

def process_rag_query(message):

    """Executes the RAG pipeline for a given question and publishes the answer."""
    question = message.get("prompt", "")

    logging.info(f"\n--- RAG Processing Started for: '{question}' ---")

    # Check if the vector store is initialized and LLM is ready

    if VECTOR_STORE is None or LLM is None:

        error_msg = "RAG Error: Core components (Vector Store or LLM) are not initialized. Please ensure the 'rag.index' queue was processed successfully."

        logging.error(error_msg)

        response_payload = {"original_prompt": question, "error": error_msg, "timestamp": time.time()}

        try:

            PUBLISHER.publish("rag.response", response_payload)

        except Exception as e:

            logging.error(f"Failed to publish error response: {e}")

            PUBLISHER.ensure_connection()

            time.sleep(3)

            PUBLISHER.publish("rag.response", response_payload)
        return       

    try:

        request_id = message.get('request_id')

        mgrs_query = message.get('grid')  # ← Get from message!

        logging.info(f"RAG Step 1 (Extraction): MGRS identified: {mgrs_query}")


        # Step 2: Retrieve relevant documents with Milvus filter

        search_kwargs = {"k": 11}

        if mgrs_query:

            filter_expr = f'mgrs == "{mgrs_query}"'

            search_kwargs['expr'] = filter_expr

            logging.info(f"RAG Step 2 (Retrieval): Using filter: {filter_expr}")


        retriever = VECTOR_STORE.as_retriever(search_kwargs=search_kwargs)

        retrieved_docs = retriever.invoke(question)

        logging.info(f"RAG Step 2 (Retrieval): Retrieved {len(retrieved_docs)} documents.")

        logging.info(f"Document retrieved for prompt: \n{retrieved_docs}")


        # Step 3: Format prompt

        formatted_prompt = rag_prompt_template_string.format(

            input=question,

            #context='\n\n'.join([doc.page_content for doc in retrieved_docs])

            context='\n\n'.join([

                f"{doc.page_content}\nSource URL:{doc.metadata.get('url','unknown')}"

                for doc in retrieved_docs                                

            ])

        )

        # Step 4: Invoke LLM

        logging.info("RAG Step 4 (LLM): Generating response...")

        llm_response_text = LLM.invoke(formatted_prompt)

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

        PUBLISHER.publish("rag.response", response_payload)

    except Exception as e:

        logging.error("Failed to publish RAG response. Re-establishing connection...")

        PUBLISHER.ensure_connection()

        time.sleep(3)

        PUBLISHER.publish("rag.response", response_payload)

    QUERYING = False
    logging.info(f"--- RAG Processing Finished ---")



if __name__ == '__main__':

    from jobs.piracy_jobs import handle_parse_request, handle_geo_estimate_request

    # Dictionaries of routing keys : handlers

    # Routing keys are messages you would like to receive.

    # handlers are any callable code (can be object, method, lambda etc)

    handlers = {
        "rag.process": process_rag_query,
        "rag.index": handle_indexing_request,
        "rag.parse": lambda msg: handle_parse_request(msg, LLM, PUBLISHER),
        "piracy.geo_estimate": lambda msg: handle_geo_estimate_request(msg, LLM, PUBLISHER),

    }



    # Dictionary of queue name : routing key

    # These are the queues you consume from, along with routing keys

    queue_bindings = {
        "rag_priority_queue": {
            "routing_keys": ["rag.process", "rag.parse"],
            "prefetch_count": 1,
            "max_priority": 10
        },
        "rag_data": {
            "routing_keys": ["rag.index"]
        },
        "rag_parse": "rag.parse",
        
        "piracy_geo": "piracy.geo_estimate",

    }

# ---- Pre-initialize Milvus + models to avoid first-hit latency ----

    try:

        warm_start_vector_store("weather_mgrs_data")



        if VECTOR_STORE is not None:

            logging.info("Warm Start: vector_store handle is ready.")

        else:

            logging.warning("Warm Start: vector_store handle not created (will initialize on first ingest).")

    except Exception as e:

        logging.error(f"Warm Start: unexpected error: {e}")

    # This builds receiver object, and will spawn a thread for each entry in queue_bindings dictionary

    # Everytime you get a message it will be routed to the appropriate handler in handlers dictionary

    receiver = Rmq_Receiver(RMQ_HOST, EXCHANGE_NAME, queue_bindings, handlers)

    receiver.consume()

    logging.info("RAG processor is running and waiting for messages...")

    while True:

        time.sleep(1) 
