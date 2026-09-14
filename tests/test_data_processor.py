#MagicMock creates fake objects that record how they are used
#patch temporarily replaces real functions/classes during a test
from unittest.mock import MagicMock, patch
import sys


#Mock external dependencies before importing data_processor code
sys.modules["src.db_access"] = MagicMock()

#Prevent real RabbitMQ publisher/receiver startup during import
with patch("rmq_client.Rmq_Publisher"), \
     patch("rmq_client.Rmq_Receiver"):
    #Import real Data Processor logic after external services have been replaced with mocks
    from data_processor.src import data


#Tests that a grid with no stored readings is sent to the new-location scraper path
def test_handle_ui_jobs_new_location():
    #Replace database accecss with a fake DB object
    data.db_access = MagicMock()

    #Pretend this location was added/found with ID 123
    data.db_access.insert_location.return_value = 123
    #Pretend no previously scraped data exists for this grid
    data.db_access.check_for_scraped_data.return_value = 0

    #Replace the two possible routing functions so we can verify which one handle_ui_jobs() chooses
    with patch.object(data, "handle_new_location") as mock_new_location, \
         patch.object(data, "handle_existing_location") as mock_existing_location:

        message = {
            "request_id": "req-123",
            "payload": {
                "grid": "11SLT 85315 68940",
                "query": "What risks are near this location?"
            }
        }

        #Run UI-job routing function
        data.handle_ui_jobs(message)

        #Verify the new-location path was selected. Also verifies that spaces were removed from the MGRS grid
        mock_new_location.assert_called_once_with(
            "11SLT8531568940",
            "What risks are near this location?",
            "req-123"
        )

        #Existing-location processing should not be used
        mock_existing_location.assert_not_called()
        
          
#Tests that a UI request with no grid is safely rejected without processing it
def test_handle_ui_jobs_missing_grid():
    data.db_access = MagicMock()

    #Do not include a grid
    message = {
        "request_id": "req-789",
        "payload": {
            "query": "What risks are near this location?"
        }
    }

    #Run handler
    data.handle_ui_jobs(message)

    #A missing grid should stop processing before any DB work occurs
    data.db_access.insert_location.assert_not_called()
    data.db_access.check_for_scraped_data.assert_not_called()
    
        
#Tests that valid weather data is stored and the pending request is updated
def test_handle_weather_data_stores_weather():
    data.db_access = MagicMock()

    #Fake database IDs normally returned by PostgreSQL
    data.db_access.get_source_id.return_value = 10
    data.db_access.get_location_id.return_value = 20
    data.db_access.get_hash_by_url_grid.return_value = (30, "abc123", None)

    #Pretend wave data is not ready yet
    with patch.object(data, "both_data_ready", return_value=False), \
         patch.object(data, "check_pending_requests") as mock_check_pending:

        message = {
            "url": "https://example.com/weather",
            "grid": "11SLT8531568940",
            "request_id": "req-weather",
            "temperature_2m": [25.0]
        }

        #Run weather-data handler
        data.handle_weather_data(message)

        #Verify the weather record was sent to the DB layer
        data.db_access.insert_weather_data.assert_called_once_with(10, 20, 30, message)

        #Verify pending request was updated: weather complete = True and wave complete = False
        data.db_access.update_pending_request.assert_called_once_with(
            "req-weather",
            True,
            False
        )

        #Verify the processor checked whether the request could continue
        mock_check_pending.assert_called_once_with("req-weather")
        
         
#Tests that missing wave data does not mark the wave portion of a request as complete
def test_handle_wave_data_no_data_does_not_mark_complete():
    data.db_access = MagicMock()

    data.db_access.get_source_id.return_value = 10
    data.db_access.get_location_id.return_value = 20
    data.db_access.get_hash_by_url_grid.return_value = (30, "abc123", None)

    #Simulate insert_wave_data finding no valid wave data to store.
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

        #Run wave-data handler
        data.handle_wave_data(message)

        #Verify the handler still attempted the DB insert
        data.db_access.insert_wave_data.assert_called_once_with(10, 20, 30, message)

        #Because insert_wave_data returned False, the request should not have is wave portion marked completed
        data.db_access.update_pending_request.assert_not_called()
        #The pending-request completion logic should also not run
        mock_check_pending.assert_not_called()
        
        
#Tests that weather data is republished when its source/grid hash is not available yet
def test_handle_weather_data_missing_hash_republishes():
    data.db_access = MagicMock()
    data.publisher = MagicMock()

    data.db_access.get_source_id.return_value = 10
    data.db_access.get_location_id.return_value = 20
    #Simulate the hash not being available yet
    data.db_access.get_hash_by_url_grid.return_value = None

    #Remove real delay so the test runs immediately
    with patch.object(data.time, "sleep", return_value=None):
        message = {
            "url": "https://example.com/weather",
            "grid": "11SLT8531568940",
            "request_id": "req-weather-retry",
            "temperature_2m": [25.0]
        }
        
        #Run weather handler
        data.handle_weather_data(message)

        #Verify the publisher checked/created its connection
        data.publisher.ensure_connection.assert_called_once()

        #Verify the weather message was sent back to the retry route
        data.publisher.publish.assert_called_once_with(
            "newdata.weather",
            message
        )

        #Since the hash is missing, nothing should be stored
        data.db_access.insert_weather_data.assert_not_called()
        #Pending request should not be updated either
        data.db_access.update_pending_request.assert_not_called()
        
        
#Tests that a completed pending request continues processing and is then deleted
def test_check_pending_requests_when_complete():
    data.db_access = MagicMock()

    #Simulate a pending request where b oth weather and wave are True
    data.db_access.get_pending_request.return_value = (
        "11SLT8531568940",
        "What risks are near this location?",
        True,
        True
    )

    #Replace the next processing step so we can verify it was called
    with patch.object(data, "handle_existing_location") as mock_existing_location:

        #Run pending_request checker
        data.check_pending_requests("req-complete")

        #Verify processing continued using the completed data
        mock_existing_location.assert_called_once_with(
            "11SLT8531568940",
            "What risks are near this location?",
            "req-complete"
        )

        #Verify the comopleted pending request was removed
        data.db_access.delete_pending_request.assert_called_once_with(
            "req-complete"
        )
        
          
#Tests that an existing location with no usable stored data falls back to the scraper path
def test_handle_existing_location_without_data():
    #Simulate build_rag_dataset() returning no usable records
    with patch.object(data, "build_rag_dataset", return_value=[]), \
         patch.object(data, "publish_ui_sidebar") as mock_sidebar, \
         patch.object(data, "publish_rag_request") as mock_rag_request, \
         patch.object(data, "handle_new_location") as mock_new_location:

        #Run existing-location handler
        data.handle_existing_location(
            "11SLT8531568940",
            "What risks are near this location?",
            "req-no-data"
        )

        #Verify the processor falls back to fresh data collection
        mock_new_location.assert_called_once_with(
            "11SLT8531568940",
            "What risks are near this location?",
            "req-no-data"
        )

        #Since there is no usable stored data, neither sidebar data or a RAG request should be published
        mock_sidebar.assert_not_called()
        mock_rag_request.assert_not_called()
        
        
#Tests that a RAG response is stored in the database with the correct fields
def test_handle_rag_response_stores_llm_response():
    data.db_access = MagicMock()

    #Simulate the response returned from the RAG service
    response = {
        "grid": "11SLT8531568940",
        "original_prompt": "What risks are near this location?",
        "summary": "Moderate weather risk with low piracy activity.",
        "request_id": "req-rag-response"
    }

    #Run RAG response handler
    data.handle_rag_response(response)

    #Verify the processor passes the correct values to the DB layer
    data.db_access.insert_llm_response.assert_called_once_with(
        "11SLT8531568940",
        "What risks are near this location?",
        "Moderate weather risk with low piracy activity.",
        "req-rag-response"
    )
    
    
#Tests that a received hash is stored for the correct source and grid
def test_handle_store_hash_saves_hash():
    data.db_access = MagicMock()

    #Pretend source does not exist yet
    data.db_access.get_source_id.return_value = None
    #Pretend creating it gives source ID 10
    data.db_access.insert_data_source.return_value = 10
    #Pretend location does not exist yet
    data.db_access.get_location_id.return_value = None
    #Gives location ID 20
    data.db_access.insert_location.return_value = 20

    #Pretend storing/updating the hash returns hash ID 30
    data.db_access.insert_or_updated_hash.return_value = 30

    message = {
        "url": "https://example.com/weather",
        "grid": "11SLT8531568940",
        "hash": "abcdef1234567890"
    }

    #Run hash-storage handler
    result = data.handle_store_hash(message)

    #Verify missing source was created
    data.db_access.insert_data_source.assert_called_once_with(
        "https://example.com/weather"
    )

    #Verify missing location was created
    data.db_access.insert_location.assert_called_once_with(
        "11SLT8531568940"
    )

    #Verify the received hash was stored using the correct IDs
    data.db_access.insert_or_updated_hash.assert_called_once_with(
        10,
        20,
        "abcdef1234567890"
    )

    #Verify the handler returns the hash ID from the database layer
    assert result == 30
    
    
#Tests that ISO timestamps with a trailing Z are converted to UTC datetimes
def test_coerce_timestamptz_converts_z_to_utc():
    #Import the real timestamp helper from the DB module
    from data_processor.src.db_access import _coerce_timestamptz

    #Convert a UTC ISO timestamp
    result = _coerce_timestamptz(
        "2026-09-11T12:30:00Z",
        "incident_date"
    )

    #Verify "Z" was converted to an explicit UTC offset
    assert result.isoformat() == "2026-09-11T12:30:00+00:00"