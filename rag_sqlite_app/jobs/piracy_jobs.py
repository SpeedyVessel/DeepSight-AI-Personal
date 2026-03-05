import json
import time
import logging
from typing import Any

### Prompt ###

# TODO: Potentially move prompt templates into their own folder/independant file per prompt.

# TODO: Test the effects of "You are a maritime security analyst," on the results. Theoretically, it should
# improve smaller model's performance.

PIRACY_PARSE_TEMPLATE = """You are a maritime security analyst. Extract structured data from the incident report below.

Return ONLY valid JSON with these exact fields. CRITICAL: You MUST include ALL fields. Use null for truly unknown data.

{{
    "incident_date": "ISO datetime (YYYY-MM-DDTHH:MM:SSZ)",
    "report_date": "ISO datetime (YYYY-MM-DDTHH:MM:SSZ)",
    "location": {{
        "latitude": float (use 0.0 if completely unknown),
        "longitude": float (use 0.0 if completely unknown),
        "precision_rating": "exact|approximate|region|unknown",
        "location_description": "string describing location"
    }},
    "attack_type": "boarding|attempted_boarding|hijacking|suspicious_approach|armed_robbery|firing|unknown",
    "vessel_name": "string or null",
    "vessel_type": "string or null (e.g., tanker, cargo, fishing)",
    "threat_level": "low|moderate|high|critical",
    "violence_level": "none|threatened|minor|serious (if weapons fired, always serious)",
    "description": "brief summary of incident",
    "parser_confidence": float between 0.0 and 1.0
}}

LOCATION INSTRUCTIONS:
- If exact coordinates are provided in the text: use them exactly, set precision_rating="exact"
- If a specific distance and direction from a known location is given (e.g., "12nm off Somalia"):
  * Estimate coordinates based on that reference point
  * Set precision_rating="approximate"
- If only a general region, sea, or territorial waters is mentioned:
  * You MUST estimate the central coordinates for that region using your geographic knowledge
  * Set precision_rating="region"
- Reserve latitude=0.0, longitude=0.0, precision_rating="unknown" ONLY when absolutely no location is mentioned

CRITICAL: If any geographic name appears (ocean, sea, gulf, country, island, port, strait), provide coordinate
estimates using your knowledge of world geography. Do not default to unknown.

Incident report:
{raw_text}
"""

PIRACY_GEO_TEMPLATE = """What are the approximate central coordinates for this maritime region?

Region: {location_description}

Provide ONLY a JSON response with latitude and longitude:
{{
    "latitude": float,
    "longitude": float
}}
"""

### Helpers ###

def _needs_geo_estimation(parsed_data: dict) -> bool:
    """
    Returns True if the parse result has geographic text but no coordinates.
    This is the routing condition between piracy.geo_estimate and piracy.parsed.
    """
    location = parsed_data.get('location', {})
    if location.get('precision_rating') != 'unknown':
        return False
    if location.get('latitude') != 0.0 or location.get('longitude') != 0.0:
        return False
    desc = location.get('location_description', '')
    return bool(desc and desc != 'Location not specified' and len(desc) > 5)


### Handlers ###

def handle_parse_request(message: dict, llm: Any, publisher: Any) -> None:
    """
    Primary parse job. Takes raw scraped text, extracts structured incident
    data via LLM, then routes to either piracy.geo_estimate or piracy.parsed
    depending on whether coordinate estimation is needed.
    """

    # Extract message data
    grid = message.get('grid')
    raw_text = message.get('raw_text', '')
    request_id = message.get('request_id') # TODO: Decide if source_id is replacing this or something else.
    url = message.get('url', 'unknown')
    source_name = message.get('source_name', 'unknown')
    source_id = message.get('source_id')
    # There should always be a source ID
    if not source_id:
        logging.warning(f"Parse: No source_id in message for grid: {grid}, up stream pipeline failure likely.")
        # TODO: Do we want to skip here as well?

    logging.info(f"\n--- Piracy Parse Request Received for grid: {grid} ---")

    if not raw_text:
        logging.warning("Parse: Empty raw_text received, skipping.")
        return

    try:
        formatted_prompt = PIRACY_PARSE_TEMPLATE.format(raw_text=raw_text)

        logging.info("Parse: Invoking LLM for structured extraction...")
        llm_response = llm.invoke(formatted_prompt)
        logging.info("Parse: LLM response received.")

        try:
            parsed_data = json.loads(llm_response.strip())
        except json.JSONDecodeError:
            logging.warning(f"Parse: LLM did not return valid JSON. Raw response: {llm_response}")
            parsed_data = {"raw_llm_response": llm_response.strip(), "parse_error": True}

        # Normalize attack_type markers that mean unknown
        # This can occur when "attack type" is called out in source with different markers for it being absent
        if not parsed_data.get('parse_error'):
            attack_type = parsed_data.get('attack_type', 'unknown').lower()
            if attack_type in ['na', 'n/a', 'not available', 'missing', '', 'none']:
                parsed_data['attack_type'] = 'unknown'

            # Ensure location block exists
            if 'location' not in parsed_data or not parsed_data['location']:
                parsed_data['location'] = {
                    'latitude': 0.0,
                    'longitude': 0.0,
                    'precision_rating': 'unknown',
                    'location_description': 'Location not specified'
                }

        # Attach source metadata for downstream jobs
        parsed_data['source_id'] = source_id
        parsed_data['source_name'] = source_name

        response_payload = {
            'grid': grid,
            'url': url,
            'parsed_data': parsed_data,
            'timestamp': time.time(),
        }
        if request_id:
            response_payload['request_id'] = request_id

        # Routing decision
        if not parsed_data.get('parse_error') and _needs_geo_estimation(parsed_data):
            publisher.publish("piracy.geo_estimate", response_payload)
            logging.info(f"Parse: Routed to geo estimation for grid: {grid} "
                         f"(region: {parsed_data['location'].get('location_description')})")
        else:
            publisher.publish("piracy.parsed", response_payload)
            logging.info(f"--- Parse Complete for grid: {grid} ---")

    except Exception as e:
        logging.error(f"Parse Error: Failed during LLM extraction: {e}")
        import traceback
        traceback.print_exc()


def handle_geo_estimate_request(message: dict, llm: Any, publisher: Any) -> None:
    """
    Secondary geo estimation job. Receives a parsed record where the LLM
    found geographic text but failed to estimate coordinates. Runs a focused
    geography prompt to patch the location fields, then publishes to piracy.parsed.
    """
    grid = message.get('grid')
    parsed_data = message.get('parsed_data', {})
    request_id = message.get('request_id')

    location_desc = parsed_data.get('location', {}).get('location_description', '')
    logging.info(f"\n--- Geo Estimate Request Received for grid: {grid}, region: '{location_desc}' ---")

    if not location_desc:
        logging.warning("Geo Estimate: No location_description in payload, publishing as-is.")
        publisher.publish("piracy.parsed", message)
        return

    try:
        formatted_prompt = PIRACY_GEO_TEMPLATE.format(location_description=location_desc)

        logging.info("Geo Estimate: Invoking LLM for coordinate estimation...")
        llm_response = llm.invoke(formatted_prompt)
        logging.info("Geo Estimate: LLM response received.")

        try:
            coords = json.loads(llm_response.strip())
            lat = coords.get('latitude')
            lon = coords.get('longitude')

            if lat is not None and lon is not None:
                parsed_data['location']['latitude'] = lat
                parsed_data['location']['longitude'] = lon
                parsed_data['location']['precision_rating'] = 'region'
                logging.info(f"Geo Estimate: Coordinates estimated as {lat}, {lon}")
            else:
                logging.warning("Geo Estimate: LLM returned JSON but missing lat/lon fields.")

        except json.JSONDecodeError:
            logging.warning(f"Geo Estimate: LLM did not return valid JSON. Raw: {llm_response}")

    except Exception as e:
        logging.error(f"Geo Estimate Error: {e}")
        import traceback
        traceback.print_exc()

    # Always publish to piracy.parsed regardless of estimation success
    message['parsed_data'] = parsed_data
    message['timestamp'] = time.time()
    publisher.publish("piracy.parsed", message)
    logging.info(f"--- Geo Estimate Complete for grid: {grid} ---")