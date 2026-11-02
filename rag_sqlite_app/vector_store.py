import os
import json
import logging
import requests

from typing import Optional

#LangChain imports to use current package structure. Document now comes from langchain_core, and the Milvus vector store comes from the dedicated langchain_milvus package
from pymilvus import connections, utility, Collection, CollectionSchema, FieldSchema, DataType
from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_community.embeddings import OllamaEmbeddings
from langchain_community.vectorstores import Milvus
### Constants ###

MILVUS_CONNECTION_ARGS = {"alias": "default", "host": "standalone", "port": "19530"}

# IVF_FLAT (trainable, good baseline, large dataset, slower — kept for future use)
# HNSW (non-trainable, very fast, great recall, small to mid dataset)

#tell Milvus what indexing algorithm to use internally for fast similarity search
INDEX_PARAMS = {"index_type": "HNSW", "metric_type": "L2", "params": {"M": 16, "efConstruction": 200}}
# INDEX_PARAMS = {"index_type": "IVF_FLAT", "metric_type": "COSINE", "params": {"nlist": 1024}}

#tell Milvus how the search should behave — how many clusters or graph edges to scan when looking for the most similar vectors.
SEARCH_PARAMS = {"metric_type": "L2", "params": {"ef": 64}}
# SEARCH_PARAMS = {"metric_type": "COSINE", "params": {"nprobe": 16}}


# Embedding model
# Configurable via Docker env: EMBED_MODEL=nomic-embed-text
# Defaults to nomic-embed-text if not set
OLLAMA_HOST = os.getenv('OLLAMA_HOST', 'http://ollama:11434')
EMBED_MODEL = os.getenv("EMBED_MODEL", "nomic-embed-text")
EMBEDDER = OllamaEmbeddings(model=EMBED_MODEL, base_url=OLLAMA_HOST)

# AI-Generated fix: Use collection name environment variable
COLLECTION_NAME = os.getenv(
    "MILVUS_COLLECTION_NAME",
    f"weather_mgrs_data_{EMBED_MODEL.replace('-', '_')}"
)

VECTOR_STORE = None

### Utilities ###

def ensure_ollama_model(model_name: str):
    """
    Automates the downloading of Ollama models via the REST API.
    Logs download progress safely for Docker environments.
    """
    logging.info(f"Checking/Pulling Ollama model '{model_name}'. This may take a while...")
    try:
        response = requests.post(f"{OLLAMA_HOST}/api/pull", json={"name": model_name}, stream=True)
        response.raise_for_status()
        
        last_printed_percent = -10 # Triggers a log every 10%
        
        for line in response.iter_lines():
            if line:
                data = json.loads(line)
                status = data.get("status", "")
                
                # If downloading, print progress every 10%
                if "completed" in data and "total" in data and data["total"] > 0:
                    percent = (data["completed"] / data["total"]) * 100
                    
                    if percent >= last_printed_percent + 10:
                        completed_mb = data["completed"] / (1024 * 1024)
                        total_mb = data["total"] / (1024 * 1024)
                        logging.info(f"Downloading {model_name}: {percent:.1f}% ({completed_mb:.1f}MB / {total_mb:.1f}MB)")
                        last_printed_percent = percent
                        
                elif status == "success":
                    logging.info(f"Successfully pulled and verified '{model_name}'.")
                    
    except Exception as e:
        logging.error(f"Failed to pull model '{model_name}' from Ollama: {e}")
                    
    except Exception as e:
        logging.error(f"\nFailed to pull model '{model_name}' from Ollama: {e}")

def safe_str_cast(value, default_prefix="UNKNOWN") -> str:
    """
    Ensures the value is a stripped, non-empty string suitable for Milvus scalar fields.
    Also removes spaces to ensure consistency (e.g., for MGRS grids).
    """
    if value is None:
        return default_prefix
    s = str(value).strip().replace(' ', '')
    s_lower = s.lower()
    if not s or s_lower in ('nan', 'none', '<na>'):
        return default_prefix
    return s

### Preprocessing ###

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
        if isinstance(value, str) and value.startswith('[') and value.endswith(']'):
            array_data_str[key] = value
            array_keys.append(key)
        else:
            scalar_data[key] = value

    # 2. Check for the essential 'date' array which we will loop over
    if 'date' not in array_keys:
        logging.warning(f"Skipping report: 'date' array not found. Keys: {report_data.keys()}")
        return [report_data]

    # 3. Parse all array strings into Python lists
    parsed_arrays = {}
    try:
        for key in array_keys:
            parsed_arrays[key] = json.loads(array_data_str[key])
    except json.JSONDecodeError as e:
        logging.error(f"Failed to parse JSON array in report: {e}. Data: {array_data_str}")
        return []

    # 4. Get the number of records based on the 'date' array length
    try:
        num_records = len(parsed_arrays['date'])
    except TypeError:
        logging.error(f"Failed to get length of 'date' array. Data: {parsed_arrays.get('date')}")
        return []

    logging.info(f"Preprocessing 1 report into {num_records} time-step records.")

    # 5. "Unzip" the arrays into individual records
    flattened_records = []
    for i in range(num_records):
        new_record = scalar_data.copy()
        for key in array_keys:
            try:
                new_record[key] = parsed_arrays[key][i] if i < len(parsed_arrays[key]) else None
            except (IndexError, TypeError):
                logging.warning(f"Array '{key}' was shorter than 'date' array or not an array.")
                new_record[key] = None
        flattened_records.append(new_record)

    return flattened_records


### Vector store build ###

def load_data_and_setup_vector_store(data_records: list[dict]) -> None:
    """
    Builds the RAG index using the provided list of JSON records (dictionaries).
    Explicitly casts metadata values to string to satisfy Milvus schema requirements.
    """
    global VECTOR_STORE

    #Adding a fail-fast check incase something went wrong with warm_start_vector_store
    if VECTOR_STORE is None:
        error_msg = "Milvus Error: VECTOR_STORE is not initialized. Cannot index documents."
        logging.error(error_msg)
        raise RuntimeError(error_msg)

    mandatory_col_names = ["grid"]
    documents = []

    for index, record in enumerate(data_records):
        details = []
        is_piracy = False

        for key, value in record.items():
            if key not in mandatory_col_names:
                if key.lower() in ["incident", "threat", "vessel", "description", "severity"]:
                    is_piracy = True
                key_name = key.replace('_', ' ').strip()
                value_str = safe_str_cast(value, default_prefix="N/A")
                details.append(f" - {key_name}: {value_str}")

        mgrs_coord = safe_str_cast(record.get("grid"), "UNKNOWN")
        label = "Security/Piracy details" if is_piracy else "Weather/Environmental metrics"
        record_type = "piracy" if is_piracy else "weather"

        content = (
            f"Record for MGRS grid coordinate {mgrs_coord}. "
            f"{label}:\n{chr(10).join(details)}"
        )

        doc = Document(
            page_content=content,
            metadata={
                'mgrs': mgrs_coord,
                'url': record.get('url', 'unknown'),
                'record_type': record_type,
                'incident_id': str(record.get('incident_id', 'unknown')),
                'incident_date': str(record.get('incident_date', '')),
            }
        )

        logging.info(f"Document going to be embedded: \n{doc}")
        documents.append(doc)

    logging.info(f"Data Loader: Created {len(documents)} documents from {len(data_records)} records")

    text_splitter = RecursiveCharacterTextSplitter(chunk_size=1000, chunk_overlap=200)
    docs = text_splitter.split_documents(documents)
    logging.info(f"Data Loader: Processed data into {len(docs)} chunks.")

    logging.info(f"Milvus Setup: Creating embeddings using '{EMBED_MODEL}' and building the vector store...")

    # AI-Generated: Use COLLECTION_NAME instead of hardcoded value
    collection_name = COLLECTION_NAME
    
    # Ensure collection is loaded before querying
    if utility.has_collection(collection_name):
        collection = Collection(collection_name)
        collection.load()

        '''
        #TODO Can we improve this in the optimization step?
        # Upsert logic — delete existing records for each (grid, type) pair before reinserting
        # This prevents weather data from overwriting piracy data and vice versa.
        upsert_targets = list(set([(doc.metadata['mgrs'], doc.metadata['record_type']) for doc in docs]))
        for g, t in upsert_targets:
            results = collection.query(f'mgrs=="{g}" and record_type=="{t}"')
            ids_to_delete = [r['pk'] for r in results]
            if ids_to_delete:
                id_strs = ",".join([str(_id) for _id in ids_to_delete])
                collection.delete(f"pk in [{id_strs}]")
                logging.info(f"Upsert: Deleted {len(ids_to_delete)} old {t} records for grid: {g}.")
        '''
    else:
        logging.info(f"Milvus Setup: Collection '{collection_name}' does not exist yet. It will be created during insertion.")

    try:
        VECTOR_STORE.add_documents(docs)
        logging.info(f"Milvus Setup: Vector store '{collection_name}' updated successfully with {len(docs)} new chunks.")
    except Exception as e:
        logging.error(f"Milvus Setup: An error occurred while updating the vector store: {e}")
        raise


### Warm start ###

def warm_start_vector_store(llm, collection_name: str = COLLECTION_NAME) -> None: 
    """
    Connects to Milvus, loads an existing collection into memory if present,
    warms embeddings and LLM, and sets the module-level VECTOR_STORE handle.
    """
    global VECTOR_STORE

    try:
        # 0. Ensure the models actually exist in the Ollama container before warming!
        ensure_ollama_model(EMBED_MODEL)
        if llm is not None:
            ensure_ollama_model(llm.model)

        # 1. Connect to Milvus
        connections.connect(**MILVUS_CONNECTION_ARGS)
        logging.info("Warm Start: Connected to Milvus.")

        # Uncomment to drop all collections
        # for name in utility.list_collections():
        #     Collection(name).drop()
        #     logging.info(f"Dropped collection: {name}")

        # 2. Warm embeddings
        try:
            warmup_vector = EMBEDDER.embed_query("warmup")
            logging.info(f"Warm Start: Embeddings model ({EMBED_MODEL}) is warm. Vector dimension: {len(warmup_vector)}")
        except Exception as e:
            logging.warning(f"Warmup: embeddings failed (non-fatal): {e}")

        # 3. Warm LLM
        if llm is not None:
            try:
                _ = llm.invoke("Warm up and return 'ok'")
                logging.info("Warm Start: LLM is warm.")
            except Exception as e:
                logging.warning(f"Warmup: LLM failed (non-fatal): {e}")

        REBUILD_COLLECTION_ONCE = False

        if REBUILD_COLLECTION_ONCE and utility.has_collection(collection_name):
            logging.warning(
                f"Dropping Milvus collection '{collection_name}' "
                "so it can be recreated with the updated schema."
            )

            Collection(collection_name).drop()

        # 4. Load existing collection or create a new one
        if utility.has_collection(collection_name):
            try:
                Collection(collection_name).load()
                logging.info(f"Milvus Setup: '{collection_name}' loaded to memory.")
            except Exception as e:
                logging.warning(f"Milvus Setup: collection load failed (non-fatal): {e}")

            VECTOR_STORE = Milvus(
                EMBEDDER,
                connection_args=MILVUS_CONNECTION_ARGS,
                collection_name=collection_name,  #added for args consistency
                auto_id=True,
                index_params=INDEX_PARAMS,
                search_params=SEARCH_PARAMS,
            )
        else:
            fields = [
                FieldSchema(name="pk",          dtype=DataType.INT64,       is_primary=True, auto_id=True),
                FieldSchema(name="text",        dtype=DataType.VARCHAR,     max_length=65535),
                FieldSchema(name="vector",      dtype=DataType.FLOAT_VECTOR, dim=768),
                FieldSchema(name="mgrs",        dtype=DataType.VARCHAR,     max_length=50),
                FieldSchema(name="url",         dtype=DataType.VARCHAR,     max_length=1024),
                FieldSchema(name="record_type", dtype=DataType.VARCHAR,     max_length=50),
                FieldSchema(name="incident_id", dtype=DataType.VARCHAR, max_length=100),
                FieldSchema(name="incident_date", dtype=DataType.VARCHAR, max_length=100)
            ]
            schema = CollectionSchema(fields=fields)
            collection = Collection(name=collection_name, schema=schema)
            collection.create_index("vector", INDEX_PARAMS)
            collection.load()
            logging.info(f"Milvus Setup: Collection '{collection_name}' created with explicit schema.")
            VECTOR_STORE = Milvus(
                EMBEDDER,
                collection_name=collection_name,
                connection_args=MILVUS_CONNECTION_ARGS,
                auto_id=True,
                index_params=INDEX_PARAMS,
                search_params=SEARCH_PARAMS,
            )
        
        # 5. Warm retriever path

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


def get_vector_store() -> Optional[Milvus]:
    """Returns the current vector store handle for use by other modules."""
    return VECTOR_STORE