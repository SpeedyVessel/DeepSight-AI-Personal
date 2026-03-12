from enum import Enum

#This is not a perfect 1 to 1, but a best matchup. We could also 
# redefine our schema potentially.
class HostilityType(Enum):
    PirateAssault = (1, "firing")
    Other = (2, "unknown")
    AttemptedBoarding = (3, "suspicious_approach")
    Hijacking = (4, "hijacking")
    Other2 = (5, "unknown")
    Other3 = (6, "unknown")
    Hijacking2 = (7, "hijacking")
    AttemptedBoarding2 = (8, "attempted_boarding")
    Other4 = (9, "unknown")

    def __new__(cls, id: int, label: str):
        obj = object.__new__(cls)
        obj._value_ = id
        obj.label = label
        return obj

    @classmethod
    def get_name(cls, id: int) -> str:
        try:
            return cls(id).name
        except ValueError:
            return "Unknown"
    
class VesselType(Enum):
    Cargo = (1, "cargo")
    Tanker = (2, "tanker")
    Fishing = (3, "fishing")
    Tugboat = (4, "tugboat")
    Passenger = (5, "passenger")
    Yacht = (6, "yacht")
    Government = (7, "government")
    OffshoreSupport = (8, "offshore_support")
    Barge = (9, "barge")
    Unknown = (10, "unknown")
    Other = (11, "other")

    def __new__(cls, id: int, label: str):
        obj = object.__new__(cls)
        obj._value_ = id
        obj.label = label
        return obj

    @classmethod
    def get_name(cls, id: int) -> str:
        try:
            return cls(id).name
        except ValueError:
            return "Unknown"


def convert_nga_to_schema(nga_dict: dict):

    normalized_dict = {}

    normalized_dict["incident_date"] = nga_dict["properties"]["dateofocc"]
    normalized_dict["report_date"] = nga_dict["properties"]["entrydate"]
    normalized_dict["longitude"] = nga_dict["geometry"]["coordinates"][0]
    normalized_dict["latitude"] = nga_dict["geometry"]["coordinates"][1]
    normalized_dict["nav_area"] = nga_dict["properties"]["navregion"]
    normalized_dict["attack_type"] = HostilityType.get_name(nga_dict["properties"]["hostilitytype_l"])
    normalized_dict["vessel_type"] = VesselType.get_name(nga_dict["properties"]["victim_l"])
    normalized_dict["vessel_name"] = nga_dict["properties"]["victim_d"]
    normalized_dict["description"] = nga_dict["properties"]["description"]

    # Not sure how many sources will have this
    normalized_dict["deaths"] = nga_dict["properties"]["deaths"]
    
    # This source does not have this entry:
    # injuries INT DEFAULT 0,

    return normalized_dict