#Mocking utilities used to replace external systems like RabbitMQ, DB, vector store, etc.
from unittest.mock import MagicMock, patch
#Lets tests send HTTP requests directly to FastAPI application without manually starting web server
from fastapi.testclient import TestClient
#Import the real shared RabbitMQ publisher class. First integration test uses the real publisher logic, while mocking only its network connection
from rmq_client.rmq_publisher import Rmq_Publisher

import sys
import importlib
from pathlib import Path


#Helper function used by integration tests to safely import Data Processor module
#Both data_collector and data_processor contain a package named "src". When entire test suite runs, Python can accidently keep the wrong "src" package loaded.
#This helper forces it to point specifically to data_processor/src.
def load_data_processor_module():
    import types

    #Find root DeepSight project direcory.
    #__file__ = this test_integration.py file
    #parents[1] moves from tests/ back to the repository root.
    project_root = Path(__file__).resolve().parents[1]
    
    #Build exact path to: data_processor/src
    data_processor_src = project_root / "data_processor" / "src"

    #Remove any src package left behind by Data Collector or another test.
    for module_name in list(sys.modules):
        if module_name == "src" or module_name.startswith("src."):
            del sys.modules[module_name]

    #Explicitly create "src" and point it only at data_processor/src.
    src_package = types.ModuleType("src")
    src_package.__path__ = [str(data_processor_src)]
    
    #Register controlled src package with Python's module system
    sys.modules["src"] = src_package

    #Prevent the real database from initializing during import.
    sys.modules["src.db_access"] = MagicMock()

    #Clear Python's cached import location imformation after modifying the module setup
    importlib.invalidate_caches()

    #Prevent Data Processor startup code from connecting to a real RabbitMQ broker during import
    with patch("rmq_client.Rmq_Publisher"), \
         patch("rmq_client.Rmq_Receiver"):

        #Import data_processor/src/data.py through the controlled "src" package created above
        data = importlib.import_module("src.data")

    #Return the imported Data Processor module
    return data


#Integration Test 1: Fast -> RabbitMQ Publisher
#Tests that POST /analyze reaches the real Rmq_Publisher logic and attempts to publish the user request using the correct RabbitMQ exchange and routing key.
#The publisher code is real, but the network connection is mocked as docker is not running
def test_fastapi_to_rabbitmq_publish_integration():
    #Fake RabbitMQ connection
    mock_connection = MagicMock()
    #Make fake connection appear open/usable
    mock_connection.is_closed = False

    #Fake RabbitMQ channel used by the publisher
    mock_channel = MagicMock()
    #When publisher code requests connection.channel(), return the fake channel
    mock_connection.channel.return_value = mock_channel

    #Replace pika's real RabbitMQ network connection with the fake one
    with patch(
        "rmq_client.rmq_publisher.pika.BlockingConnection",
        return_value=mock_connection
    ), patch(
        #Prevent the publisher from starting a real background thread
        "rmq_client.rmq_publisher.threading.Thread"
    ) as mock_thread, patch(
        #Prevent FastAPI startup from making its normal real publisher
        "rmq_client.Rmq_Publisher"
    ), patch(
        #Prevent a real RabbitMQ receiver from starting
        "rmq_client.Rmq_Receiver"
    ):

        #Make the mocked thread's start function do nothing
        mock_thread.return_value.start.return_value = None

        #Import FastAPI without allowing its normal RabbitMQ startup to connect to a real broker.
        from fastapi_server.src import main

        #Replace FastAPI's mocked startup publisher with a real Rmq_Publisher whose network layer is mocked above.
        real_publisher = Rmq_Publisher(
            "localhost",
            "events"
        )

        #Replace FastAPI's startup publisher with the real publisher
        main.publisher = real_publisher

        #Create a test HTTP client for the FastAPI application
        client = TestClient(main.app)

        #Send a real POST request through FastAPI's /analyze endpoint.
        response = client.post(
            "/analyze",
            json={
                "grid": "11SLT 85315 68940",
                "query": "What risks are near this location?"
            }
        )

        #Verify FastAPI accepted the request
        assert response.status_code == 200
        #Veify the API reports the request as succcessfully queued
        assert response.json()["status"] == "QUEUED"

        #Verify the RabbitMQ publisher actually attempted to publish
        mock_channel.basic_publish.assert_called_once()

        #Retrieve the arguments used in basic_publish()
        call = mock_channel.basic_publish.call_args

        #Verify the correct RabbitMQ exchange was used
        assert call.kwargs["exchange"] == "events"
        #Verify FastAPI published to the use.input route
        assert call.kwargs["routing_key"] == "user.input"
        
        
#Integration Test 2: Data Processor -> Data Collector
#Tests that a newly request location causes the Data processor to Request weather collection, wave collection, and store the request as pending in the database
def test_data_processor_to_collector_integration():
    #Ensure DB initialization stays mocked
    sys.modules["src.db_access"] = MagicMock()

    #Prevent RabbitMQ connections while loading the Data Processor
    with patch("rmq_client.Rmq_Publisher"), \
         patch("rmq_client.Rmq_Receiver"):
             
        data = load_data_processor_module()

    #Replace Data Processor publisher with a mock so we can inspect which RabbitMQ messages it tries to publish
    data.publisher = MagicMock()
    #Replace database access with a mock so no real PostgreSQL database is needed
    data.db_access = MagicMock()

    #Remove sleep delay from handler so test runs immediately
    with patch.object(data.time, "sleep", return_value=None):
        #Simulate Data Processor receiving a new location request
        data.handle_new_location(
            "11SLT8531568940",
            "What risks are near this location?",
            "req-integration-2"
        )

    #Verify processor checked/created its RabbitMQ connection
    data.publisher.ensure_connection.assert_called_once()

    #Verify weather scraping work was sent to collector
    data.publisher.publish.assert_any_call(
        "scrape.weather",
        {
            "grid": "11SLT8531568940",
            "request_id": "req-integration-2"
        }
    )

    #Verify wave scraping work was sent to collector
    data.publisher.publish.assert_any_call(
        "scrape.wave",
        {
            "grid": "11SLT8531568940",
            "request_id": "req-integration-2"
        }
    )

    #Verify original request was recorded as pending so the processor can track when all required data becomes available
    data.db_access.insert_pending_request.assert_called_once_with(
        "11SLT8531568940",
        "What risks are near this location?",
        "req-integration-2"
    )
    
    
#Integration Test 3: Data Processing -> RAG Indexing
#Tests that when weather/wave information is ready, the Data Processor stores weather data, builds combined RAG dataset, and publishes that dataset to the rag.index route
def test_data_processor_to_rag_index_integration():
    data = load_data_processor_module()

    #Mock RabbitMQ and database access
    data.publisher = MagicMock()
    data.db_access = MagicMock()

    #Fake IDs that would normally be returned by PostgreSQL
    data.db_access.get_source_id.return_value = 10
    data.db_access.get_location_id.return_value = 20
    #Hash for the source/grid
    data.db_access.get_hash_by_url_grid.return_value = (30, "abc123", None)


    #Fake combined dataset that would be indexed by RAG
    rag_data = [{
            "grid": "11SLT8531568940",
            "temperature_2m": 25.0
        },
        {
            "grid": "11SLT8531568940",
            "wave_height": 1.5
        }]

    #Force processor to behave as if both weather and wave information are now available
    with patch.object(data, "both_data_ready", return_value=True), \
         patch.object(data, "build_rag_dataset", return_value=rag_data), \
         patch.object(data, "check_pending_requests"):

        #Fake weather message coming from Data Collector
        message = {
            "url": "https://example.com/weather",
            "grid": "11SLT8531568940",
            "request_id": "req-integration-3",
            "temperature_2m": [25.0]
        }

        #Run real Data Processor weather handler
        data.handle_weather_data(message)

    #Verify the completed dataset was sent to the RAG indexing route
    data.publisher.publish.assert_any_call("rag.index", rag_data)

    #Verify weather information was stored in DB layer
    data.db_access.insert_weather_data.assert_called_once_with(
        10, #source_id
        20, #location_id
        30, #hash_id
        message
    )
    
    
#Integration Test 4: RAG Response -> Data Processor -> Database
def test_rag_to_data_processor_response_integration():
    data = load_data_processor_module()

    #Mock database access so test checks the DB call without needing a live PostgreSQL instance
    data.db_access = MagicMock()

    #Simulate the response that RAG service would send back
    rag_response = {
        "grid": "11SLT8531568940",
        "original_prompt": "What risks are near this location?",
        "summary": "Moderate weather risk with low piracy activity.",
        "request_id": "req-integration-4"
    }

    #Give response to the real Data Processor response handler
    data.handle_rag_response(rag_response)

    #Verify the processor attempted to store all the correct values
    data.db_access.insert_llm_response.assert_called_once_with(
        "11SLT8531568940",
        "What risks are near this location?",
        "Moderate weather risk with low piracy activity.",
        "req-integration-4"
    )