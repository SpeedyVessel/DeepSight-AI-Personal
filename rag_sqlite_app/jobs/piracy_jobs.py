import json
import time
import logging
from typing import Any
import uuid
import mgrs
import hashlib

### Prompt ###

# TODO: Potentially move prompt templates into their own folder/independent file per prompt.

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

DATE INSTRUCTIONS:
- When a day of the month is not specified and vague terms like Early, Mid, or Late are used:
    - use 1 for Early
    - use 15 for Mid
    - use 28 for Late

CRITICAL: If any geographic name appears (ocean, sea, gulf, country, island, port, strait), provide coordinate
estimates using your knowledge of world geography. Do not default to unknown.

Incident report:
{raw_text}
"""

PIRACY_GEO_TEMPLATE = """What are the approximate central coordinates for this maritime region?

Region: {location_description}

If the region is a maritime area such as an ocean, sea, gulf, bay, strait, channel, or offshore region:
- The coordinates MUST be over water.
- Do not return coordinates on land.
- Do not return coordinates directly on a coastline.
- Prefer a representative point well inside the named body of water.
- Avoid ports, cities, islands, beaches, and coastal boundaries unless specifically requested.

Provide ONLY a JSON response with latitude and longitude:
{{
    "latitude": float,
    "longitude": float
}}
"""

PIRACY_THREAT_CLASSIFY_TEMPLATE = """You are a maritime security analyst assigning threat and violence ratings to a piracy incident.

Incident description:
{description}

Based on the description above, assign BOTH of the following ratings.

threat_level — overall danger posed by this incident:
  "low"      : suspicious approach, surveillance, or minor opportunistic theft with no confrontation
  "moderate" : boarding or robbery with some intimidation, weapons present but not discharged
  "high"     : weapons discharged, crew threatened at gunpoint, vessel taken temporarily, or kidnap
  "critical" : fatalities, prolonged hijack, vessel seized, or coordinated armed assault

violence_level — actual physical harm or credible physical force used:
  "none"      : no direct confrontation, no weapons shown
  "threatened": weapons shown or verbal threats made, no physical harm
  "minor"     : physical restraint (tied up, held at knifepoint), minor injuries
  "serious"   : shots fired, injuries requiring medical attention, or fatalities

Return ONLY valid JSON with exactly these two fields:
{{
  "threat_level": "<low|moderate|high|critical>",
  "violence_level": "<none|threatened|minor|serious>"
}}"""

### Helpers ###

def _strip_markdown_fences(text: str) -> str:
    """Strip markdown code fences that Mistral sometimes wraps JSON responses in."""
    text = text.strip()
    if text.startswith("```"):
        # Remove opening fence (```json or ``` etc.)
        text = text[text.index("\n") + 1:] if "\n" in text else text
        # Remove closing fence
        if text.endswith("```"):
            text = text[:-3].strip()
    return text

def _extract_json_object(text: str) -> str:
    """
    Extract the first JSON object from an LLM response.
    This allows parsing to succeed even if the LLM adds
    explanatory text before or after the JSON.
    """
    text = _strip_markdown_fences(text)

    start = text.find("{")
    end = text.rfind("}")

    if start == -1 or end == -1 or end < start:
        return text

    return text[start:end + 1]
def _needs_geo_estimation(location: dict) -> bool:
    """
    Returns True if the parse result has geographic text but no coordinates.
    This is the routing condition between piracy.geo_estimate and piracy.parsed.
    """
    if location.get('precision_rating') != 'unknown':
        return False
    if location.get('latitude') != 0.0 or location.get('longitude') != 0.0:
        return False
    desc = location.get('location_description', '')
    return bool(desc and desc != 'Location not specified' and len(desc) > 5)

def _latlng_to_mgrs(parsed_data: dict, precision: int = 4) -> str:
    """
    TODO: Lifted from base_scraper. Likely needs moved to central location for
    consistency should logic need to change. Currently no defined central between
    the two however. Though minor changes were needed since working with a dict.
    maybe just an Global for the precision is needed.

    Converts lat/lon to MGRS.
    """
    location = parsed_data.get('location', {})
    latitude = location.get('latitude') or 0.0
    longitude = location.get('longitude') or 0.0
    converter = mgrs.MGRS()
    mgrs_string = converter.toMGRS(latitude, longitude, MGRSPrecision=precision)

    return mgrs_string

def _fix_date(parsed_date: str) -> str:
    if not parsed_date or not isinstance(parsed_date, str):
        return parsed_date
    
    parts = parsed_date.strip().split("-")

    if len(parts) < 3:
        return parsed_date

    day_part = parts[2].strip().casefold()
    if day_part.startswith("early"):
        day = "01"
    elif day_part.startswith("mid"):
        day = "15"
    elif day_part.startswith("late"):
        day = "28"
    else:
        return parsed_date
    fixed = f"{parts[0]}-{parts[1]}-{day}T00:00:00Z";
    logging.info(f"Fixing date: {parsed_date} -> {fixed}")
    return fixed


### Handlers ###

def handle_parse_request(message: dict, llm: Any, publisher: Any) -> None:
    """
    Primary parse job. Takes raw scraped text, extracts structured incident
    data via LLM, then routes to either piracy.geo_estimate or piracy.parsed
    depending on whether coordinate estimation is needed.
    """

    # Extract message data
    grid = message.get('grid', '')
    raw_text = message.get('raw_text', '')
    # request_id = message.get('request_id') # TODO: Decide if source_id is replacing this or something else.
    url = message.get('url', 'unknown') # TODO: Might need changed to hash
    source_id = message.get('source_id')
    # There should always be a source ID
    if not source_id:
        logging.warning(f"Parse: No source_id in message for source: {source_id}, up stream pipeline failure likely.")
        # TODO: Do we want to skip here as well?

    logging.info(f"\n--- Piracy Parse Request Received for source: {source_id} ---")

    if not raw_text:
        logging.warning("Parse: Empty raw_text received, skipping.")
        return

    try:
        formatted_prompt = PIRACY_PARSE_TEMPLATE.format(raw_text=raw_text)

        logging.info("Parse: Invoking LLM for structured extraction...")
        llm_response = llm.invoke(formatted_prompt)
        logging.info("Parse: LLM response received.")

        try:
            parsed_data = json.loads(_strip_markdown_fences(llm_response))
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

            if 'incident_date' in parsed_data:
                parsed_data['incident_date'] = _fix_date(parsed_data['incident_date'])

            if 'report_date' in parsed_data:
                parsed_data['report_date'] = _fix_date(parsed_data['report_date'])

        # Attach source metadata for downstream jobs
        parsed_data['source_id'] = source_id
        parsed_data['hash_id'] = hashlib.sha256(raw_text.encode()).hexdigest()

        response_payload = {
            'url': url,
            'parsed_data': parsed_data,
            'timestamp': time.time(),
        }

        # Routing decision
        if not parsed_data.get('parse_error') and _needs_geo_estimation(parsed_data.get('location', {})):
            publisher.publish("rag.geo_estimate", response_payload)
            logging.info(f"Parse: Routed to geo estimation for grid: {grid} "
                         f"(region: {parsed_data['location'].get('location_description')})")
        else:
            response_payload['grid'] = _latlng_to_mgrs(parsed_data)
            logging.info(f"Parsed Grid: {response_payload['grid']}")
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

    logging.info(f"Geo task received: {message.get('task')}, request_id: {request_id}")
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
            coords = json.loads(_extract_json_object(llm_response))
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
    message['grid'] = _latlng_to_mgrs(parsed_data)
    logging.info(f"Parsed Geo Est. Grid: {message['grid']}")
    message['parsed_data'] = parsed_data
    message['timestamp'] = time.time()
    if message.get("task") == "ui_geocode":
        publisher.publish("geocode.response",{
            "request_id": request_id,
            "grid": message['grid'],
            "latitude": parsed_data["location"].get("latitude"),
            "longitude": parsed_data["location"].get("longitude"),
            "location": parsed_data["location"].get("location_description"),
        })
        logging.info(f"Geo Estimate: UI geocode result published for {message['grid']}")
        return
    publisher.publish("piracy.parsed", message)
    logging.info(f"--- Geo Estimate Complete for grid: {grid} ---")

def handle_threat_classify_request(message: dict, llm: Any, publisher: Any) -> None:
    """
    Calls the LLM with only a relevant description. All relevant text and information should be condensed
    a single description field. This will get added to the dictionary missing these field values.

    Expected message keys:
        mapped_data: dict of already mapped ParsedIncident fields (minus threat/violence)
        description: str
        source_id: str
        grid: str
    """
    grid = message.get('grid')
    mapped_data = message.get('mapped_data', {})
    description = message.get('description')

    source_id = message.get('source_id')
    if not source_id:
        logging.warning(f"Threat Classify: No source_id in message for grid: {grid}, up stream pipeline failure likely.")
        # TODO: Do we want to skip here as well?

    logging.info(f"\n--- Threat Classify Request Received for grid: {grid} ---")

    if not mapped_data:
        logging.warning("Threat Classify: Empty mapped_data received, skipping.")
        return

    if not description:
        logging.warning("Threat Classify: No description provided, skipping.")
        return

    try:
        formatted_prompt = PIRACY_THREAT_CLASSIFY_TEMPLATE.format(
            description=description,
        )

        logging.info("Threat Classify: Invoking LLM...")
        llm_response = llm.invoke(formatted_prompt)
        logging.info("Threat Classify: LLM response received.")

        try:
            classification = json.loads(_strip_markdown_fences(llm_response))
            threat_level = classification.get('threat_level', 'low')
            violence_level = classification.get('violence_level', 'none')

            # Validate against schema literals before merging
            # TODO: When we get a more established pipeline, probably
            # should replace these with Enums
            valid_threat = {"low", "moderate", "high", "critical"}
            valid_violence = {"none", "threatened", "minor", "serious"}

            # TODO: Do we want to potentially add an "unassigned" value?
            if threat_level not in valid_threat:
                logging.warning(f"Threat Classify: Invalid threat_level '{threat_level}', defaulting to 'low'.")
                threat_level = 'low'
            if violence_level not in valid_violence:
                logging.warning(f"Threat Classify: Invalid violence_level '{violence_level}', defaulting to 'none'.")
                violence_level = 'none'

            mapped_data['threat_level'] = threat_level
            mapped_data['violence_level'] = violence_level
            logging.info(f"Threat Classify: threat={threat_level}, violence={violence_level}")

        except json.JSONDecodeError:
            logging.warning(f"Threat Classify: LLM did not return valid JSON. Raw: {llm_response}")
            # Still publish with safe defaults so the record isn't lost
            # TODO: If above changed, change here as well to "unassigned"
            mapped_data['threat_level'] = 'low'
            mapped_data['violence_level'] = 'none'

    except Exception as e:
        logging.error(f"Threat Classify Error: {e}")
        import traceback
        traceback.print_exc()
        # TODO: If above changed, change here as well to "unassigned"
        mapped_data['threat_level'] = 'low'
        mapped_data['violence_level'] = 'none'

    message['parsed_data'] = mapped_data
    message['timestamp'] = time.time()
    publisher.publish("piracy.parsed", message)
    logging.info(f"--- Threat Classify Complete for grid: {grid} ---")
