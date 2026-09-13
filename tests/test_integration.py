from unittest.mock import MagicMock, patch
from fastapi.testclient import TestClient
from rmq_client.rmq_publisher import Rmq_Publisher

import sys
import importlib
from pathlib import Path


def load_data_processor_module():
    import types

    project_root = Path(__file__).resolve().parents[1]
    data_processor_src = project_root / "data_processor" / "src"

    # Remove any src package left behind by Data Collector or another test.
    for module_name in list(sys.modules):
        if module_name == "src" or module_name.startswith("src."):
            del sys.modules[module_name]

    # Explicitly create "src" and point it ONLY at data_processor/src.
    src_package = types.ModuleType("src")
    src_package.__path__ = [str(data_processor_src)]
    sys.modules["src"] = src_package

    # Prevent the real database from initializing during import.
    sys.modules["src.db_access"] = MagicMock()

    importlib.invalidate_caches()

    with patch("rmq_client.Rmq_Publisher"), \
         patch("rmq_client.Rmq_Receiver"):

        data = importlib.import_module("src.data")

    return data


# Integration test: FastAPI /analyze uses the real shared RabbitMQ publisher
# to serialize and publish a user request.
def test_fastapi_to_rabbitmq_publish_integration():
    mock_connection = MagicMock()
    mock_connection.is_closed = False

    mock_channel = MagicMock()
    mock_connection.channel.return_value = mock_channel

    with patch(
        "rmq_client.rmq_publisher.pika.BlockingConnection",
        return_value=mock_connection
    ), patch(
        "rmq_client.rmq_publisher.threading.Thread"
    ) as mock_thread, patch(
        "rmq_client.Rmq_Publisher"
    ), patch(
        "rmq_client.Rmq_Receiver"
    ):

        mock_thread.return_value.start.return_value = None

        # Import FastAPI without allowing its normal RabbitMQ startup
        # to connect to a real broker.
        from fastapi_server.src import main

        # Replace FastAPI's mocked startup publisher with a real
        # Rmq_Publisher whose network layer is mocked above.
        real_publisher = Rmq_Publisher(
            "localhost",
            "events"
        )

        main.publisher = real_publisher

        client = TestClient(main.app)

        response = client.post(
            "/analyze",
            json={
                "grid": "11SLT 85315 68940",
                "query": "What risks are near this location?"
            }
        )

        assert response.status_code == 200
        assert response.json()["status"] == "QUEUED"

        mock_channel.basic_publish.assert_called_once()

        call = mock_channel.basic_publish.call_args

        assert call.kwargs["exchange"] == "events"
        assert call.kwargs["routing_key"] == "user.input"
        
        
# Integration test: Data Processor sends new-location work to both
# weather and wave collector routes and records the pending request.
def test_data_processor_to_collector_integration():
    sys.modules["src.db_access"] = MagicMock()

    with patch("rmq_client.Rmq_Publisher"), \
         patch("rmq_client.Rmq_Receiver"):
             
        data = load_data_processor_module()

    data.publisher = MagicMock()
    data.db_access = MagicMock()

    with patch.object(data.time, "sleep", return_value=None):
        data.handle_new_location(
            "11SLT8531568940",
            "What risks are near this location?",
            "req-integration-2"
        )

    data.publisher.ensure_connection.assert_called_once()

    data.publisher.publish.assert_any_call(
        "scrape.weather",
        {
            "grid": "11SLT8531568940",
            "request_id": "req-integration-2"
        }
    )

    data.publisher.publish.assert_any_call(
        "scrape.wave",
        {
            "grid": "11SLT8531568940",
            "request_id": "req-integration-2"
        }
    )

    data.db_access.insert_pending_request.assert_called_once_with(
        "11SLT8531568940",
        "What risks are near this location?",
        "req-integration-2"
    )
    
    
# Integration test: Data Processor sends combined weather/wave data
# to the RAG indexing route when both data types are ready.
def test_data_processor_to_rag_index_integration():
    data = load_data_processor_module()

    data.publisher = MagicMock()
    data.db_access = MagicMock()

    data.db_access.get_source_id.return_value = 10
    data.db_access.get_location_id.return_value = 20
    data.db_access.get_hash_by_url_grid.return_value = (30, "abc123", None)

    rag_data = [
        {
            "grid": "11SLT8531568940",
            "temperature_2m": 25.0
        },
        {
            "grid": "11SLT8531568940",
            "wave_height": 1.5
        }
    ]

    with patch.object(data, "both_data_ready", return_value=True), \
         patch.object(data, "build_rag_dataset", return_value=rag_data), \
         patch.object(data, "check_pending_requests"):

        message = {
            "url": "https://example.com/weather",
            "grid": "11SLT8531568940",
            "request_id": "req-integration-3",
            "temperature_2m": [25.0]
        }

        data.handle_weather_data(message)

    data.publisher.publish.assert_any_call(
        "rag.index",
        rag_data
    )

    data.db_access.insert_weather_data.assert_called_once_with(
        10,
        20,
        30,
        message
    )
    
    
# Integration test: A RAG response is accepted by the Data Processor
# and stored through its database layer.
def test_rag_to_data_processor_response_integration():
    data = load_data_processor_module()

    data.db_access = MagicMock()

    rag_response = {
        "grid": "11SLT8531568940",
        "original_prompt": "What risks are near this location?",
        "summary": "Moderate weather risk with low piracy activity.",
        "request_id": "req-integration-4"
    }

    data.handle_rag_response(rag_response)

    data.db_access.insert_llm_response.assert_called_once_with(
        "11SLT8531568940",
        "What risks are near this location?",
        "Moderate weather risk with low piracy activity.",
        "req-integration-4"
    )
    
    
# Integration test: RAG generates a response, publishes it through the
# rag.response route, and the Data Processor stores the returned result.
def test_rag_to_data_processor_full_response_integration():
    data = load_data_processor_module()

    # Allow rag_jobs.py to resolve its internal vector_store import.
    rag_path = Path(__file__).resolve().parents[1] / "rag_sqlite_app"

    if str(rag_path) not in sys.path:
        sys.path.insert(0, str(rag_path))

    from rag_sqlite_app.jobs import rag_jobs

    data.db_access = MagicMock()

    # Mock the vector database while keeping the real RAG processing logic.
    mock_vector_store = MagicMock()
    mock_retriever = MagicMock()
    mock_retriever.invoke.return_value = []
    mock_vector_store.as_retriever.return_value = mock_retriever

    llm = MagicMock()
    llm.invoke.return_value = (
        "11SLT8531568940\n"
        "No significant maritime risks were found.\n\n"
        "Sources"
    )

    # Acts like the RabbitMQ handoff between RAG and Data Processor.
    class IntegrationPublisher:
        def publish(self, routing_key, message, **kwargs):
            if routing_key == "rag.response":
                data.handle_rag_response(message)
            return True

    publisher = IntegrationPublisher()

    message = {
        "grid": "11SLT8531568940",
        "prompt": "What risks are near this location?",
        "request_id": "req-integration-5"
    }

    with patch.object(
        rag_jobs,
        "get_vector_store",
        return_value=mock_vector_store
    ):
        rag_jobs.process_rag_query(
            message,
            llm,
            publisher
        )

    data.db_access.insert_llm_response.assert_called_once()

    stored_call = data.db_access.insert_llm_response.call_args.args

    assert stored_call[0] == "11SLT8531568940"
    assert stored_call[1] == "What risks are near this location?"
    assert "No significant maritime risks" in stored_call[2]
    assert stored_call[3] == "req-integration-5"