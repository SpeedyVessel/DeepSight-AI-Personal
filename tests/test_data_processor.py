from unittest.mock import MagicMock, patch
import sys


# Mock external dependencies before importing data_processor code.
sys.modules["src.db_access"] = MagicMock()

with patch("rmq_client.Rmq_Publisher"), \
     patch("rmq_client.Rmq_Receiver"):
    from data_processor.src import data


# Tests that a grid with no stored readings is sent to the scraper path.
def test_handle_ui_jobs_new_location():
    data.db_access = MagicMock()

    data.db_access.insert_location.return_value = 123
    data.db_access.check_for_scraped_data.return_value = 0

    with patch.object(data, "handle_new_location") as mock_new_location, \
         patch.object(data, "handle_existing_location") as mock_existing_location:

        message = {
            "request_id": "req-123",
            "payload": {
                "grid": "11SLT 85315 68940",
                "query": "What risks are near this location?"
            }
        }

        data.handle_ui_jobs(message)

        mock_new_location.assert_called_once_with(
            "11SLT8531568940",
            "What risks are near this location?",
            "req-123"
        )

        mock_existing_location.assert_not_called()
        
        
# Tests that a grid with existing stored data uses the existing-location path.
def test_handle_ui_jobs_existing_location():
    data.db_access = MagicMock()

    data.db_access.insert_location.return_value = 123
    data.db_access.check_for_scraped_data.return_value = 5

    with patch.object(data, "handle_new_location") as mock_new_location, \
         patch.object(data, "handle_existing_location") as mock_existing_location:

        message = {
            "request_id": "req-456",
            "payload": {
                "grid": "11SLT 85315 68940",
                "query": "What risks are near this location?"
            }
        }

        data.handle_ui_jobs(message)

        mock_existing_location.assert_called_once_with(
            "11SLT8531568940",
            "What risks are near this location?",
            "req-456"
        )

        mock_new_location.assert_not_called()
        
        
# Tests that a UI request with no grid is safely rejected without processing it.
def test_handle_ui_jobs_missing_grid():
    data.db_access = MagicMock()

    message = {
        "request_id": "req-789",
        "payload": {
            "query": "What risks are near this location?"
        }
    }

    data.handle_ui_jobs(message)

    data.db_access.insert_location.assert_not_called()
    data.db_access.check_for_scraped_data.assert_not_called()
    
    
# Tests that a database failure sends an error response and stops further processing.
def test_handle_ui_jobs_database_error():
    data.db_access = MagicMock()
    data.db_access.insert_location.side_effect = Exception("Database unavailable")

    with patch.object(data, "send_error_response") as mock_error_response, \
         patch.object(data, "handle_new_location") as mock_new_location, \
         patch.object(data, "handle_existing_location") as mock_existing_location:

        message = {
            "request_id": "req-db-error",
            "payload": {
                "grid": "11SLT8531568940",
                "query": "What risks are near this location?"
            }
        }

        data.handle_ui_jobs(message)

        mock_error_response.assert_called_once_with(
            "Database error",
            "req-db-error"
        )

        mock_new_location.assert_not_called()
        mock_existing_location.assert_not_called()
        
        
# Tests that valid weather data is stored and the pending request is updated.
def test_handle_weather_data_stores_weather():
    data.db_access = MagicMock()

    data.db_access.get_source_id.return_value = 10
    data.db_access.get_location_id.return_value = 20
    data.db_access.get_hash_by_url_grid.return_value = (30, "abc123", None)

    with patch.object(data, "both_data_ready", return_value=False), \
         patch.object(data, "check_pending_requests") as mock_check_pending:

        message = {
            "url": "https://example.com/weather",
            "grid": "11SLT8531568940",
            "request_id": "req-weather",
            "temperature_2m": [25.0]
        }

        data.handle_weather_data(message)

        data.db_access.insert_weather_data.assert_called_once_with(
            10,
            20,
            30,
            message
        )

        data.db_access.update_pending_request.assert_called_once_with(
            "req-weather",
            True,
            False
        )

        mock_check_pending.assert_called_once_with("req-weather")
        
        
# Tests that weather data triggers RAG indexing when both weather and wave data are ready.
def test_handle_weather_data_publishes_to_rag_when_ready():
    data.db_access = MagicMock()

    data.db_access.get_source_id.return_value = 10
    data.db_access.get_location_id.return_value = 20
    data.db_access.get_hash_by_url_grid.return_value = (30, "abc123", None)

    data.publisher = MagicMock()

    rag_data = [
        {"grid": "11SLT8531568940", "temperature_2m": 25.0},
        {"grid": "11SLT8531568940", "wave_height": 1.2}
    ]

    with patch.object(data, "both_data_ready", return_value=True), \
         patch.object(data, "build_rag_dataset", return_value=rag_data), \
         patch.object(data, "check_pending_requests"):

        message = {
            "url": "https://example.com/weather",
            "grid": "11SLT8531568940",
            "request_id": "req-weather-rag",
            "temperature_2m": [25.0]
        }

        data.handle_weather_data(message)

        data.publisher.publish.assert_called_once_with(
            "rag.index",
            rag_data
        )
        
        
# Tests that valid wave data is stored and the pending request is updated.
def test_handle_wave_data_stores_wave():
    data.db_access = MagicMock()

    data.db_access.get_source_id.return_value = 10
    data.db_access.get_location_id.return_value = 20
    data.db_access.get_hash_by_url_grid.return_value = (30, "abc123", None)

    with patch.object(data, "both_data_ready", return_value=False), \
         patch.object(data, "check_pending_requests") as mock_check_pending:

        message = {
            "url": "https://example.com/wave",
            "grid": "11SLT8531568940",
            "request_id": "req-wave",
            "wave_height": 1.5
        }

        data.handle_wave_data(message)

        data.db_access.insert_wave_data.assert_called_once_with(
            10,
            20,
            30,
            message
        )

        data.db_access.update_pending_request.assert_called_once_with(
            "req-wave",
            False,
            True
        )

        mock_check_pending.assert_called_once_with("req-wave")
        
        
# Tests that missing wave data does not mark the wave portion of a request as complete.
def test_handle_wave_data_no_data_does_not_mark_complete():
    data.db_access = MagicMock()

    data.db_access.get_source_id.return_value = 10
    data.db_access.get_location_id.return_value = 20
    data.db_access.get_hash_by_url_grid.return_value = (30, "abc123", None)

    # Simulate insert_wave_data finding no valid wave data to store.
    data.db_access.insert_wave_data.return_value = False

    with patch.object(data, "both_data_ready", return_value=False), \
         patch.object(data, "check_pending_requests") as mock_check_pending:

        message = {
            "url": "https://example.com/wave",
            "grid": "11SLT8531568940",
            "request_id": "req-wave-no-data",
            "wave_height": "No Data",
            "wave_direction": "No Data",
            "wave_period": "No Data"
        }

        data.handle_wave_data(message)

        data.db_access.insert_wave_data.assert_called_once_with(
            10,
            20,
            30,
            message
        )

        data.db_access.update_pending_request.assert_not_called()
        mock_check_pending.assert_not_called()
        
        
# Tests that weather data is republished when its source/grid hash is not available yet.
def test_handle_weather_data_missing_hash_republishes():
    data.db_access = MagicMock()
    data.publisher = MagicMock()

    data.db_access.get_source_id.return_value = 10
    data.db_access.get_location_id.return_value = 20
    data.db_access.get_hash_by_url_grid.return_value = None

    with patch.object(data.time, "sleep", return_value=None):
        message = {
            "url": "https://example.com/weather",
            "grid": "11SLT8531568940",
            "request_id": "req-weather-retry",
            "temperature_2m": [25.0]
        }

        data.handle_weather_data(message)

        data.publisher.ensure_connection.assert_called_once()

        data.publisher.publish.assert_called_once_with(
            "newdata.weather",
            message
        )

        data.db_access.insert_weather_data.assert_not_called()
        data.db_access.update_pending_request.assert_not_called()
        
        
# Tests that wave data is republished when its source/grid hash is not available yet.
def test_handle_wave_data_missing_hash_republishes():
    data.db_access = MagicMock()
    data.publisher = MagicMock()

    data.db_access.get_source_id.return_value = 10
    data.db_access.get_location_id.return_value = 20
    data.db_access.get_hash_by_url_grid.return_value = None

    with patch.object(data.time, "sleep", return_value=None):
        message = {
            "url": "https://example.com/wave",
            "grid": "11SLT8531568940",
            "request_id": "req-wave-retry",
            "wave_height": 1.5
        }

        data.handle_wave_data(message)

        data.publisher.ensure_connection.assert_called_once()

        data.publisher.publish.assert_called_once_with(
            "newdata.wave",
            message
        )

        data.db_access.insert_wave_data.assert_not_called()
        data.db_access.update_pending_request.assert_not_called()
        
        
# Tests that a completed pending request continues processing and is then deleted.
def test_check_pending_requests_when_complete():
    data.db_access = MagicMock()

    data.db_access.get_pending_request.return_value = (
        "11SLT8531568940",
        "What risks are near this location?",
        True,
        True
    )

    with patch.object(data, "handle_existing_location") as mock_existing_location:

        data.check_pending_requests("req-complete")

        mock_existing_location.assert_called_once_with(
            "11SLT8531568940",
            "What risks are near this location?",
            "req-complete"
        )

        data.db_access.delete_pending_request.assert_called_once_with(
            "req-complete"
        )
        
        
# Tests that an incomplete pending request is left alone until both data types are ready.
def test_check_pending_requests_when_incomplete():
    data.db_access = MagicMock()

    data.db_access.get_pending_request.return_value = (
        "11SLT8531568940",
        "What risks are near this location?",
        True,
        False
    )

    with patch.object(data, "handle_existing_location") as mock_existing_location:

        data.check_pending_requests("req-incomplete")

        mock_existing_location.assert_not_called()
        data.db_access.delete_pending_request.assert_not_called()
        
        
# Tests that an existing location with stored data publishes sidebar data and a RAG request.
def test_handle_existing_location_with_data():
    rag_data = [
        {"grid": "11SLT8531568940", "temperature_2m": 25.0}
    ]

    with patch.object(data, "build_rag_dataset", return_value=rag_data), \
         patch.object(data, "publish_ui_sidebar") as mock_sidebar, \
         patch.object(data, "publish_rag_request") as mock_rag_request, \
         patch.object(data, "handle_new_location") as mock_new_location:

        data.handle_existing_location(
            "11SLT8531568940",
            "What risks are near this location?",
            "req-existing"
        )

        mock_sidebar.assert_called_once_with(
            "11SLT8531568940",
            "req-existing"
        )

        mock_rag_request.assert_called_once_with(
            "11SLT8531568940",
            "What risks are near this location?",
            "req-existing"
        )

        mock_new_location.assert_not_called()
        
        
# Tests that an existing location with no usable stored data falls back to the scraper path.
def test_handle_existing_location_without_data():
    with patch.object(data, "build_rag_dataset", return_value=[]), \
         patch.object(data, "publish_ui_sidebar") as mock_sidebar, \
         patch.object(data, "publish_rag_request") as mock_rag_request, \
         patch.object(data, "handle_new_location") as mock_new_location:

        data.handle_existing_location(
            "11SLT8531568940",
            "What risks are near this location?",
            "req-no-data"
        )

        mock_new_location.assert_called_once_with(
            "11SLT8531568940",
            "What risks are near this location?",
            "req-no-data"
        )

        mock_sidebar.assert_not_called()
        mock_rag_request.assert_not_called()
        
        
# Tests that a RAG response is stored in the database with the correct fields.
def test_handle_rag_response_stores_llm_response():
    data.db_access = MagicMock()

    response = {
        "grid": "11SLT8531568940",
        "original_prompt": "What risks are near this location?",
        "summary": "Moderate weather risk with low piracy activity.",
        "request_id": "req-rag-response"
    }

    data.handle_rag_response(response)

    data.db_access.insert_llm_response.assert_called_once_with(
        "11SLT8531568940",
        "What risks are near this location?",
        "Moderate weather risk with low piracy activity.",
        "req-rag-response"
    )
    
    
# Tests that a received hash is stored for the correct source and grid.
def test_handle_store_hash_saves_hash():
    data.db_access = MagicMock()

    data.db_access.get_source_id.return_value = None
    data.db_access.insert_data_source.return_value = 10

    data.db_access.get_location_id.return_value = None
    data.db_access.insert_location.return_value = 20

    data.db_access.insert_or_updated_hash.return_value = 30

    message = {
        "url": "https://example.com/weather",
        "grid": "11SLT8531568940",
        "hash": "abcdef1234567890"
    }

    result = data.handle_store_hash(message)

    data.db_access.insert_data_source.assert_called_once_with(
        "https://example.com/weather"
    )

    data.db_access.insert_location.assert_called_once_with(
        "11SLT8531568940"
    )

    data.db_access.insert_or_updated_hash.assert_called_once_with(
        10,
        20,
        "abcdef1234567890"
    )

    assert result == 30
    
    
# Tests that ISO timestamps with a trailing Z are converted to UTC datetimes.
def test_coerce_timestamptz_converts_z_to_utc():
    from data_processor.src.db_access import _coerce_timestamptz

    result = _coerce_timestamptz(
        "2026-09-11T12:30:00Z",
        "incident_date"
    )

    assert result.isoformat() == "2026-09-11T12:30:00+00:00"