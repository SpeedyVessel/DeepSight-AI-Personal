import os
import sys
import time
import logging, signal

# LangChain and Vector Store Imports

from langchain_community.llms import Ollama

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
    ]
)

from rmq_client import Rmq_Receiver, Rmq_Publisher


EXCHANGE_NAME = "events"

#RMQ publisher setup

# this object will be passed into code.  allowing to call publisher.publish(<routing_key>, dict[str, any])

RMQ_HOST = os.getenv('RMQ_HOST', 'rmq_broker')

PUBLISHER = Rmq_Publisher(RMQ_HOST, EXCHANGE_NAME)

OLLAMA_HOST = os.getenv('OLLAMA_HOST', 'http://ollama:11434')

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




if __name__ == '__main__':

    from vector_store import warm_start_vector_store
    from jobs.piracy_jobs import handle_parse_request, handle_geo_estimate_request, handle_threat_classify_request
    from jobs.rag_jobs import process_rag_query, handle_indexing_request

    # Dictionaries of routing keys : handlers
    # Routing keys are messages you would like to receive.
    # handlers are any callable code (can be object, method, lambda etc)
    handlers = {
        "rag.process": lambda msg: process_rag_query (msg, LLM, PUBLISHER),
        "rag.index": handle_indexing_request,
        "rag.parse": lambda msg: handle_parse_request(msg, LLM, PUBLISHER),
        "rag.geo_estimate": lambda msg: handle_geo_estimate_request(msg, LLM, PUBLISHER),
        "rag.threat_classify": lambda msg: handle_threat_classify_request(msg, LLM, PUBLISHER),

    }

    # Dictionary of queue name : routing key
    # These are the queues you consume from, along with routing keys
    queue_bindings = {
        "rag_priority_queue": {
            "routing_keys": ["rag.process", "rag.parse", "rag.geo_estimate", "rag.threat_classify"],
            "prefetch_count": 1,
            "max_priority": 10
        },
        "rag_data": {
            "routing_keys": ["rag.index"]
        },

    }

# ---- Pre-initialize Milvus + models to avoid first-hit latency ----

    try:
        warm_start_vector_store(LLM,"weather_mgrs_data")

    except Exception as e:
        logging.error(f"Warm Start: unexpected error: {e}")

    # This builds receiver object, and will spawn a thread for each entry in queue_bindings dictionary
    # Everytime you get a message it will be routed to the appropriate handler in handlers dictionary
    receiver = Rmq_Receiver(RMQ_HOST, EXCHANGE_NAME, queue_bindings, handlers)
    receiver.consume()

    logging.info("RAG processor is running and waiting for messages...")

    while True:
        time.sleep(1) 
