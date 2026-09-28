from rag_sqlite_app.jobs.piracy_jobs import _fix_date
from data_processor.src.db_access import _coerce_timestamptz, DB_Access
from datetime import timezone
from unittest.mock import MagicMock
from src.core.mappings.convert_nga_to_schema import convert_nga_to_schema

def test_insert_weather_data_uses_normalized_timestamp():
    db = DB_Access()

    mock_conn = MagicMock()
    mock_cursor = MagicMock()

    mock_conn.cursor.return_value = mock_cursor
    db.get_db_connection = MagicMock(return_value=mock_conn)

    message_data = {
        "date": ["2026-09-22T14:00:00-04:00"],
        "temperature_2m": [70.0],
        "apparent_temperature": [69.0],
        "precipitation_probability": [10],
        "precipitation": [0.0],
        "pressure_msl": [1015.0],
        "surface_pressure": [1008.0],
        "visibility": [10000],
        "wind_speed_10m": [12.0],
        "wind_speed_80m": [14.0],
        "wind_speed_120m": [16.0],
        "wind_speed_180m": [18.0],
        "wind_direction_10m": [180],
        "wind_direction_80m": [185],
        "wind_direction_120m": [190],
        "wind_direction_180m": [195],
        "wind_gusts_10m": [20.0],
    }

    db.insert_weather_data(
        source_id=1,
        location_id=2,
        hash_id=3,
        message_data=message_data
    )

    args = mock_cursor.execute.call_args[0][1]

    reading_time = args[3]

    assert reading_time.isoformat() == "2026-09-22T18:00:00+00:00"

def test_fix_date_early():
    assert _fix_date("2026-09-Early") == "2026-09-01T00:00:00Z"

def test_fix_date_mid():
    assert _fix_date("2026-09-Mid") == "2026-09-15T00:00:00Z"

def test_fix_date_late():
    assert _fix_date("2026-09-Late") == "2026-09-28T00:00:00Z"

def test_fix_date_normal_iso_unchanged():
    value = "2026-09-20T14:30:00Z"
    assert _fix_date(value) == value

def test_fix_date_short_value_unchanged():
    value = "2026-09"
    assert _fix_date(value) == value

def test_coerce_z_timestamp_to_utc():
    result = _coerce_timestamptz("2026-09-20T14:30:00Z", "incident_date")

    assert result.year == 2026
    assert result.month == 9
    assert result.day == 20
    assert result.hour == 14
    assert result.minute == 30

def test_coerce_naive_timestamp_assumes_utc():
    result = _coerce_timestamptz(
        "2026-09-20T14:30:00",
        "incident_date"
    )

    assert result.tzinfo == timezone.utc


def test_coerce_timezone_converts_to_utc():
    result = _coerce_timestamptz(
        "2026-09-20T14:30:00-04:00",
        "incident_date"
    )

    assert result.hour == 18
    assert result.tzinfo == timezone.utc


def test_coerce_invalid_timestamp_raises_error():
    try:
        _coerce_timestamptz(
            "not-a-date",
            "incident_date"
        )
        assert False
    except ValueError:
        assert True


def test_coerce_optional_none():
    result = _coerce_timestamptz(
        None,
        "report_date",
        allow_none=True
    )

    assert result is None

def test_weather_timestamp_normalizes_to_utc():
    result = _coerce_timestamptz(
        "2026-09-22T14:00:00-04:00",
        "reading_time"
    )

    assert result.isoformat() == "2026-09-22T18:00:00+00:00"

def test_insert_weather_data_uses_normalized_timestamp():
    db = DB_Access()

    mock_conn = MagicMock()
    mock_cursor = MagicMock()

    mock_conn.cursor.return_value = mock_cursor
    db.get_db_connection = MagicMock(return_value=mock_conn)

    message_data = {
        "date": ["2026-09-22T14:00:00-04:00"],
        "temperature_2m": [70.0],
        "apparent_temperature": [69.0],
        "precipitation_probability": [10],
        "precipitation": [0.0],
        "pressure_msl": [1015.0],
        "surface_pressure": [1008.0],
        "visibility": [10000],
        "wind_speed_10m": [12.0],
        "wind_speed_80m": [14.0],
        "wind_speed_120m": [16.0],
        "wind_speed_180m": [18.0],
        "wind_direction_10m": [180],
        "wind_direction_80m": [185],
        "wind_direction_120m": [190],
        "wind_direction_180m": [195],
        "wind_gusts_10m": [20.0],
    }

    db.insert_weather_data(
        source_id=1,
        location_id=2,
        hash_id=3,
        message_data=message_data
    )

    args = mock_cursor.execute.call_args[0][1]

    reading_time = args[3]

    assert reading_time.isoformat() == "2026-09-22T18:00:00+00:00"

def test_insert_wave_data_uses_normalized_timestamp():
    db = DB_Access()

    mock_conn = MagicMock()
    mock_cursor = MagicMock()

    mock_conn.cursor.return_value = mock_cursor
    db.get_db_connection = MagicMock(return_value=mock_conn)

    message_data = {
        "date": "2026-09-22T14:00:00-04:00",
        "wave_height": 1.5,
        "wave_direction": 180.0,
        "wave_period": 8.0,
        "wind_wave_peak_period": 6.0,
        "wind_wave_height": 1.0,
        "wind_wave_direction": 170.0,
        "wind_wave_period": 5.0,
        "swell_wave_height": 0.8,
        "swell_wave_direction": 190.0,
        "swell_wave_period": 10.0,
        "swell_wave_peak_period": 11.0,
        "secondary_swell_wave_height": 0.2,
        "secondary_swell_wave_period": 7.0,
        "secondary_swell_wave_direction": 200.0,
        "tertiary_swell_wave_height": 0.1,
        "tertiary_swell_wave_period": 6.0,
        "tertiary_swell_wave_direction": 210.0,
        "sea_surface_temperature": 75.0,
        "ocean_current_velocity": 0.5,
        "ocean_current_direction": 160.0,
        "sea_level_height_msl": 0.3,
    }

    db.insert_wave_data(
        source_id=1,
        location_id=2,
        hash_id=3,
        message_data=message_data
    )

    args = mock_cursor.execute.call_args[0][1]

    reading_time = args[3]

    assert reading_time.isoformat() == "2026-09-22T18:00:00+00:00"

def test_nga_date_mapping():
    nga_data = {
        "properties": {
            "dateofocc": "2026-09-20T12:00:00",
            "entrydate": "2026-09-21T08:30:00",
            "navregion": "TEST",
            "hostilitytype_l": 1,
            "victim_l": 1,
            "victim_d": "Test Vessel",
            "description": "Test incident",
            "deaths": 0,
        },
        "geometry": {
            "coordinates": [-80.0, 30.0]
        }
    }

    result = convert_nga_to_schema(nga_data)

    assert result["incident_date"] == "2026-09-20T12:00:00"
    assert result["report_date"] == "2026-09-21T08:30:00"