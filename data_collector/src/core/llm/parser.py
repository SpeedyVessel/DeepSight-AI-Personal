import ollama
import json
from datetime import datetime, timezone
from hashlib import sha256
from schemas import ParsedIncident, IncidentLocation

def generate_source_id(raw_text: str, source_name: str) -> str:
    """Generate hash."""
    content = f"{source_name}:{raw_text}".encode('utf-8')
    return sha256(content).hexdigest()[:16]

def parse_datetime(dt_string):
    """Parse datetime from LLM output."""
    if dt_string is None:
        return datetime.now(timezone.utc)
    dt_string = str(dt_string).replace('Z', '+00:00')
    try:
        return datetime.fromisoformat(dt_string)
    except:
        try:
           return datetime.strptime(dt_string.split('+')[0].split('Z')[0], '%Y-%m-%dT%H:%M:%S')
        except:
         return datetime.now(timezone.utc)

def estimate_coordinates_for_region(location_description: str) -> tuple:
    """Backup estimate for coordinates."""
    prompt = f"""What are the approximate central coordinates for this maritime region?

    Region: {location_description}
    Provide ONLY a JSON response with latitude and longitude:
    {{
    "latitude": float,
    "longitude": float
    }}
    """
    response = ollama.chat(
    model='llama3.1:8b',
    messages=[{'role': 'user', 'content': prompt}],
    format='json',
    options={'temperature': 0}
    )
    coords = json.loads(response['message']['content'])

    return coords['latitude'], coords['longitude']

def parse_incident(raw_text: str, source_name: str) -> ParsedIncident:
    """Parse a maritime incident report into structured data."""
    prompt = f"""Extract structured data from this maritime incident report.

    Return ONLY valid JSON with these exact fields.
    CRITICAL: You MUST include ALL fields. Use null for truly unknown data.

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
    "parser_confidence": float between 0.0 and 1.0 (REQUIRED - how confident are you?)
    }}

    LOCATION INSTRUCTIONS:
    - If exact coordinates given: use them, set precision_rating="exact"
    - If location description given (e.g., "off the coast of X", "near Y port"):
    * Estimate reasonable coordinates for that area
    * Set precision_rating="approximate" or "region" based on specificity
    * Include distance/direction info in location_description
    - ONLY use latitude=0.0, longitude=0.0, precision_rating="unknown" if NO geographic information exists at all

    Incident report:
    {raw_text}
    """
    
    print("Sending to LLM for parsing...")
    response = ollama.chat(
        model='llama3.1:8b',
        messages=[{'role': 'user', 'content': prompt}],
        format='json',
        options={'temperature': 0}
        )
    print("Parsing response...")
    llm_output = json.loads(response['message']['content'])
    print("LLM Output:", json.dumps(llm_output, indent=2))

    # Map invalid attack types to "unknown". It will use markers for unknown
    #from the source when they are present, so this reset to correct flag.
    attack_type = llm_output.get('attack_type', 'unknown').lower()
    if attack_type in ['na', 'n/a', 'not available', 'missing', '', 'none']:
        llm_output['attack_type'] = 'unknown'
    # unknown when missing
    if 'location' not in llm_output or not llm_output['location']:
        llm_output['location'] = {
        "latitude": 0.0,
        "longitude": 0.0,
        "precision_rating": "unknown",
        "location_description": "Location not specified"
        }
    
    # If marked unknown by llm but geo text exists/it found that much
    if llm_output['location']['latitude'] == 0.0 and llm_output['location']['longitude'] == 0.0:
        if llm_output['location']['precision_rating'] == 'unknown':
            desc = llm_output['location'].get('location_description', '')
            # Check for geo text
            if desc and desc != "Location not specified" and len(desc) > 5:
                print(f"Location marked unknown, attempting coordinate estimation...")
                print(f"Region: {desc}")
                try:
                    lat, lon = estimate_coordinates_for_region(desc)
                    llm_output['location']['latitude'] = lat
                    llm_output['location']['longitude'] = lon
                    llm_output['location']['precision_rating'] = 'region'
                    print(f"Estimated coordinates: {lat}, {lon}")
                except Exception as e:
                    print(f"Estimation failed: {e}, keeping unknown")
    
    # Build ParsedIncident
    parsed = ParsedIncident(
        source_id=generate_source_id(raw_text, source_name),
        incident_date=parse_datetime(llm_output.get('incident_date')),
        report_date=parse_datetime(llm_output.get('report_date')),
        location=IncidentLocation(**llm_output['location']),
        attack_type=llm_output['attack_type'],
        vessel_name=llm_output.get('vessel_name'),
        vessel_type=llm_output.get('vessel_type'),
        threat_level=llm_output['threat_level'],
        violence_level=llm_output['violence_level'],
        description=llm_output['description'],
        source=source_name,
        parser_confidence=llm_output['parser_confidence']
        )
    return parsed

if __name__ == "__main__":
    #Incident text generated via Claude
    test_incident = """
    On January 15, 2024, the motor tanker SUNRISE was boarded by armed pirates
    approximately 12 nautical miles off the coast of Mogadishu, Somalia
    (coordinates: 2.0469°N, 45.3182°E). Five armed men in a skiff approached
    the vessel at 0230 UTC and successfully boarded. The crew retreated to the
    citadel. Weapons were fired during the approach. The vessel was eventually
    released after 6 hours.
    """
    try:
        parsed = parse_incident(test_incident, "TEST-DATA")
        output = {
        "incident_id": str(parsed.incident_id),
        "source_id": parsed.source_id,
        "parsed_at": parsed.parsed_at.isoformat(),
        "data": parsed.model_dump(mode='json')
        }
        output_file = f"parsed_incident_{parsed.source_id}.json"
        with open(output_file, 'w') as f:
            json.dump(output, f, indent=2, default=str)
            print(f"\nSuccessfully parsed incident")
            print(f"Saved to: {output_file}")
            print(f"\nSummary:")
            print(f"Vessel: {parsed.vessel_name or 'Unknown'}")
            print(f"Date: {parsed.incident_date}")
            print(f"Location: {parsed.location.location_description}")
            print(f"Precision: {parsed.location.precision_rating}")
            print(f"Threat: {parsed.threat_level}")
            print(f"Violence: {parsed.violence_level}")
            print(f"Confidence: {parsed.parser_confidence}")
    except Exception as e:
        print(f"✗ Error: {e}")
        import traceback
        traceback.print_exc()
