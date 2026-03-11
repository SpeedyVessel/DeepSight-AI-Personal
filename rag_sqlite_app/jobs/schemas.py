from pydantic import BaseModel, Field
from datetime import datetime, timezone
from typing import Optional, Literal
from uuid import UUID, uuid4

class IncidentLocation(BaseModel):
    latitude: float
    longitude: float
    precision_rating: Literal["exact", "approximate", "region", "unknown"]
    location_description: str

class ParsedIncident(BaseModel):
    #Ids
    incident_id: UUID = Field(default_factory=uuid4)
    source_id: str
    url_hash: Optional[str] = None
    # dates
    incident_date: datetime
    report_date: datetime
    # Location
    location: IncidentLocation
    # Details
    attack_type: Literal["Pirate Assault", "Other / Unknown", "Attempted Boarding / Suspicious Approach", "Hijacking / Kidnapping", "Other / Unknown", "Other / Unknown", "Hijacking / Kidnapping", "Attempted Boarding", "Mothership Activity", "Other / Unknown"]
    vessel_name: Optional[str] = None
    vessel_type: Optional[str] = None
    # Threat assessment
    threat_level: Literal["low", "moderate", "high", "critical"]
    violence_level: Literal["none", "threatened", "minor", "serious"]
    # Raw data
    description: str
    source: str
    source_url: Optional[str] = None
    # LLM Meta
    parser_confidence: float = Field(ge=0.0, le=1.0)
    parsed_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))