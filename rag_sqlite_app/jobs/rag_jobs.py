import json
import time
import logging

from vector_store import (
    get_vector_store,
    load_data_and_setup_vector_store,
    preprocess_timeseries_data,
    safe_str_cast  # Import the normalization function
)

### Prompt template ###

RAG_PROMPT_TEMPLATE = """
You are an advisor to the command officers of a sailing vessel. You must follow these rules:

1. Use ONLY the information in the <context> block. Do NOT use outside knowledge.

2. Answer only about weather, sea state, wave, piracy and/or  operational risk for the given grid/location and time.

3. If the question is not about weather/sailing/sea conditions/pirate activity, or the context does not contain
relevant data, clearly say you CANNOT answer from the available database.

4. If the user asks for incident IDs, do not provide them with our internal hash IDs. You may provide temporary IDs 
for each instance of a question, but you must state that those IDs are temporary. In the situation where there are multiple
incidents at the same grid; give the oldest incident the temporary ID of '1' and then the second oldest '2' and so on.

5. If there is not enough information in context to answer safely, say that you cannot answer
based on the provided data.

6. Do not answer general questions, about people, history, music, etc. Just say that the database ONLY
contains weather, wave, and piracy metrics and cannot answer that type of question.

7. Base your advice on the information given but if more information is needed state that as well.
Unless otherwise noted the temp is in degrees fahrenheit, wind speed is in knots, and
precipitation is in inches.

8. At the very beginning of your answer, always include the grid location or the prompt-provided label. At the very end of your answer, 
always include a section titled "Sources" and list the source URLs, one per each line, and only repeat exactly what appears after 'Source URL:' 
in the context. NEVER include URLs elsewhere.

9. Format output in markdown with clear sections and bullet points where appropriate. For example, if the user wants piracy and weather data,
piracy and weather information, "Piracy" will be a header, and each incident will be a subheader with a bulleted list detailing the incident,
then "Weather" will be the next header with each weather metric as a bulleted list. Use bold for bullet point headers (e.g., 'Temperature:', 
'Incident Vessels:', etc.). DO NOT embed or include URLs in the text. Do not include any code, tables, or images in your answer.

<context>
{context}
</context>

Question: {input}
"""


### Handlers ###

def process_rag_query(message: dict, llm, publisher) -> None:
    """Executes the RAG pipeline for a given question and publishes the answer."""

    question = message.get("prompt", "")
    logging.info(f"\n--- RAG Processing Started for: '{question}' ---")

    vector_store = get_vector_store()

    # Check if the vector store is initialized and LLM is ready
    if vector_store is None or llm is None:
        error_msg = ("RAG Error: Core components (Vector Store or LLM) are not initialized. "
                     "Please ensure the 'rag.index' queue was processed successfully.")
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
        # Normalize the incoming grid query to match the database format (no spaces)
        mgrs_query = safe_str_cast(message.get('grid')) 

        logging.info(f"RAG Step 1 (Extraction): MGRS identified and normalized: {mgrs_query}")

        # Step 2A: Retrieve relevant weather documents (Precise)
        retrieved_weather_docs = []
        if mgrs_query and mgrs_query != "UNKNOWN":
            weather_filter = f'mgrs == "{mgrs_query}" and record_type == "weather"'
            weather_retriever = vector_store.as_retriever(search_kwargs={"k": 5, "expr": weather_filter})
            retrieved_weather_docs = weather_retriever.invoke(question)
            logging.info(f"RAG Step 2A (Weather): Retrieved {len(retrieved_weather_docs)} documents.")

        # Step 2B: Retrieve relevant Piracy documents
        retrieved_piracy_docs = []
        if mgrs_query and mgrs_query != "UNKNOWN":
            # 1. First, check for an exact match at this grid
            exact_piracy_filter = f'mgrs == "{mgrs_query}" and record_type == "piracy"'
            retriever_exact = vector_store.as_retriever(search_kwargs={"k": 6, "expr": exact_piracy_filter})
            retrieved_piracy_docs = retriever_exact.invoke(question)

            if retrieved_piracy_docs:
                logging.info(f"RAG Step 2B (Piracy): Found {len(retrieved_piracy_docs)} exact matches.")
            else:
                # 2. No exact match? Expand search to 10KM or 100KM Grid
                logging.info(f"RAG Step 2B (Piracy): No exact match. Expanding search...")
                
                if len(mgrs_query) >= 7:
                    # 10KM grid (e.g., 38NNG 1XXX 2XXX)
                    prefix = mgrs_query[:5]
                    digits = mgrs_query[5:]
                    half = len(digits) // 2
                    e10k = digits[0]     # First digit of Easting (the '1')
                    n10k = digits[half]  # First digit of Northing (the '2')
                    h_minus_1 = half - 1
                    
                    # Use LIKE with underscores (_) instead of REGEXP for better Milvus compatibility.
                    # Each '_' matches exactly one character, ensuring we match the same resolution
                    # within the target 10km grid square.
                    fill = "_" * h_minus_1
                    piracy_filter = f'mgrs like "{prefix}{e10k}{fill}{n10k}{fill}" and record_type == "piracy"'
                    logging.info(f"RAG Step 2B (Piracy): Precise 10km filter (LIKE): {piracy_filter}")
                else:
                    # Fallback to 100km if grid is too short
                    broad_grid = mgrs_query[:5]
                    piracy_filter = f'mgrs like "{broad_grid}%" and record_type == "piracy"'
                    logging.info(f"RAG Step 2B (Piracy): Grid too short, using 100km filter: {broad_grid}")

                piracy_retriever = vector_store.as_retriever(search_kwargs={"k": 6, "expr": piracy_filter})
                retrieved_piracy_docs = piracy_retriever.invoke(question)
                logging.info(f"RAG Step 2B (Piracy): Expanded search retrieved {len(retrieved_piracy_docs)} documents.")

        combined_docs = retrieved_weather_docs + retrieved_piracy_docs

        # Step 3: Format prompt
        formatted_prompt = RAG_PROMPT_TEMPLATE.format(
            input=question,
            context='\n\n'.join([
                f"{doc.page_content}\nSource URL:{doc.metadata.get('url', 'unknown')}"
                for doc in combined_docs
            ])
        )

        # Step 4: Invoke LLM
        logging.info("RAG Step 4 (LLM): Generating response...")
        llm_response_text = llm.invoke(formatted_prompt)
        logging.info("RAG Step 4 (LLM): Response generated successfully.")

        response_payload = {
            "request_id": request_id,
            "original_prompt": question,
            "grid": mgrs_query,
            "retrieved_count": len(combined_docs),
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

    # Publish answer
    try:
        publisher.publish("rag.response", response_payload)
    except Exception as e:
        logging.error("Failed to publish RAG response. Re-establishing connection...")
        publisher.ensure_connection()
        time.sleep(3)
        publisher.publish("rag.response", response_payload)

    logging.info(f"--- RAG Processing Finished ---")


def handle_indexing_request(message: dict) -> None:
    """
    Callback for incoming dataset/indexing messages.
    Handles two data formats:
    1. A LIST of pre-processed records (from data_processor).
    2. A SINGLE report dictionary (from web_scraper) which may contain
       time-series arrays that need flattening OR be a "No Data" report.
    """
    all_flattened_records = []

    try:
        if isinstance(message, list):
            # Data from data_processor — already a list of flat records
            logging.info(f"\n--- Indexing Request Received: {len(message)} pre-processed records (from data_processor) ---")
            all_flattened_records = message

        elif isinstance(message, dict):
            # Data from web_scraper — single report dictionary
            item_dict = message
            grid = item_dict.get('grid', 'UNKNOWN')
            logging.info(f"\n--- Indexing Request Received: 1 report (from web_scraper) for grid {grid} ---")

            if isinstance(item_dict.get('date'), str) and item_dict['date'].startswith('['):
                # Time-series report — flatten it
                logging.info("Report is time-series, flattening...")
                flattened_records = preprocess_timeseries_data(item_dict)
                all_flattened_records.extend(flattened_records)
            else:
                # Flat report — filter out "No Data" reports
                if item_dict.get("wave_height") == "No Data" or item_dict.get("temperature_2m") == "No Data":
                    logging.warning(f"Skipping 'No Data' report for grid {grid}. No data to index.")
                    return
                logging.info("Report is flat, processing as single record.")
                all_flattened_records.append(item_dict)

        else:
            logging.error(f"Indexing Error: Received message of unexpected type: {type(message)}")
            return

        if not all_flattened_records:
            logging.warning("Indexing: No valid records found after preprocessing.")
            return

        # Build new vector store
        logging.info(f"Total records to index: {len(all_flattened_records)}")
        load_data_and_setup_vector_store(all_flattened_records)
        logging.info("--- Indexing Complete. RAG Processor is ready for queries. ---")

    except json.JSONDecodeError:
        logging.error("Indexing Error: Failed to decode JSON body. Nacking.")
    except Exception as e:
        logging.error(f"Indexing Error: Failed during vector store creation: {e}")
        import traceback
        traceback.print_exc()
