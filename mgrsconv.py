import mgrs


def latlng_to_mgrs(latitude: float, longitude: float, precision: int = 4) -> str:
    """
    Convert latitude/longitude to MGRS grid reference.
    
    Args:
        latitude: Latitude in decimal degrees (-90 to 90)
        longitude: Longitude in decimal degrees (-180 to 180)
        precision: Number of digits for easting/northing (default 5 = 1m precision)
                  5 = 1m, 4 = 10m, 3 = 100m, 2 = 1km, 1 = 10km
    
    Returns:
        MGRS grid reference string (e.g., '18SUJ2348306479')
    
    Example:
        >>> latlon_to_mgrs(40.7128, -74.0060)
        '18TWL8308201412'
    """
    converter = mgrs.MGRS()
    mgrs_string = converter.toMGRS(latitude, longitude, MGRSPrecision=precision)
    print(f"latlon_to_mgrs is returning type: {type(mgrs_string)}")

    return mgrs_string
def grid_to_latlng( mgrs_string: str) -> tuple[float, float]:
    """
    Convert MGRS grid reference to latitude/longitude.
    Args:
        mgrs_string: MGRS coordinate string (e.g., '18SUJ2348306479')
    Returns:
        Tuple of (latitude, longitude) in decimal degrees
    Example:
        >>> mgrs_to_latlon('18TWL8308201412')
        (40.71282069749855, -74.00600192862945)
    """
    try:
        # Remove ALL whitespace (including non-breaking spaces, tabs, etc)
        mgrs_clean = ''.join(mgrs_string.split()).upper()
        print(f"MGRS cleaned: '{mgrs_string}' -> '{mgrs_clean}'")
        # Validate basic MGRS format (should be alphanumeric)
        if not mgrs_clean.isalnum():
            raise ValueError(f"Invalid MGRS format: contains non-alphanumeric characters")
        # MGRS should be at least 5 characters (grid zone + 2-letter grid square)
        if len(mgrs_clean) < 5:
            raise ValueError(f"Invalid MGRS format: too short (minimum 5 characters)")
        converter = mgrs.MGRS()
        lat, lon = converter.toLatLon(mgrs_clean.encode())
        print(f"Converted {mgrs_clean} to ({lat}, {lon})")
        return lat, lon
    except Exception as e:
        print(f"Failed to convert MGRS '{mgrs_string}' to lat/lon: {e}")
        raise ValueError(f"Invalid MGRS coordinate: {mgrs_string}") from e
        
def main():
    locations = [
    ("19QHA05684413"),
    ("17SMT06100423"),
    ("18TXL58003007"),
    ("39RXH00916531"),
    ("19RBH98156643"),
    ("53SNC00000581"),
    ("11LJJ71079309"),
    ("46JBM10597742"),
    ("30UXC99311016"),
    ("36RUU29892501"),
    ("04QGH60319649"),
    ("56HLH34365094"),
    ("34HBH61884318"),
    ("23KPQ87396563"),
    ("31UDQ52481171"),
    ("50SMK49341729"),
    ("48MYU04201335"),
    ("37UDB13227976"),
    ("48NUG68704947"),
    ("10UDV91225888"),
    ("06VUN44249053")
]


    for g in locations:
        print(grid_to_latlng(g))
if __name__ == "__main__":
    main()
