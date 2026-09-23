#Import RAG helper functions being tested
from rag_sqlite_app.vector_store import safe_str_cast, preprocess_timeseries_data
#Import threat-classification handler
from rag_sqlite_app.jobs.piracy_jobs import handle_threat_classify_request
#MagicMock creates fake LLM and publisher objects that record how they are used
from unittest.mock import MagicMock
from langchain_milvus import Milvus

#Tests that safe_str_cast normalizes normal string values
def test_safe_str_cast_normalizes_string():
    #Run helper using a spaced MGS value
    result = safe_str_cast("  11SLT 85315 68940  ")

    #Verify the returned string was normalized
    assert result == "11SLT8531568940"
    
        
#Tests that time-series array strings are expanded into individual records
def test_preprocess_timeseries_data_expands_arrays():
    #Simulate one report containing two timestampds and two corresponding temperature values
    report = {
        "grid": "11SLT8531568940",
        "date": '["2026-09-11T10:00:00Z", "2026-09-11T11:00:00Z"]',
        "temperature": "[25.0, 26.0]"
    }

    #Run preprocessing function
    result = preprocess_timeseries_data(report)

    #Two timestamps should produce two individual records
    assert len(result) == 2

    #Verify the first expanded record contains the correct values
    assert result[0]["grid"] == "11SLT8531568940"
    assert result[0]["date"] == "2026-09-11T10:00:00Z"
    assert result[0]["temperature"] == 25.0

    #Verify the second record contains the second timestamp/value
    assert result[1]["date"] == "2026-09-11T11:00:00Z"
    assert result[1]["temperature"] == 26.0
    
    
#Tests that invalid JSON array data is handled safely
def test_preprocess_timeseries_data_invalid_json_returns_empty_list():
    report = {
        "grid": "11SLT8531568940",
        "date": '["2026-09-11T10:00:00Z", invalid]',
        "temperature": "[25.0, 26.0]"
    }

    #Run preprocessing function
    result = preprocess_timeseries_data(report)

    #Invalid array data should return no processed records
    assert result == []
    
    
#Tests that reports without a date array are returned unchanged
def test_preprocess_timeseries_data_without_date_array_returns_original():
    report = {
        "grid": "11SLT8531568940",
        "temperature": 25.0,
        "source": "weather_api"
    }

    #Run preprocessing function
    result = preprocess_timeseries_data(report)

    #A normal non-timeseries report should be returned as one record
    assert result == [report]
    
    
#Tests that threat classification skips processing when mapped_data is empty
def test_threat_classify_skips_empty_mapped_data():
    #Fake LLM so Ollama/Mistral model does not need to be running
    llm = MagicMock()
    #Fake RabbitMQ publisher so Docker/RabbitMQ is not required
    publisher = MagicMock()

    message = {
        "grid": "11SLT8531568940",
        #Left empty to test early-exit condition
        "mapped_data": {},
        "description": "Suspicious vessel activity reported nearby.",
        "source_id": "source-1"
    }

    #Run threat-classification handler
    handle_threat_classify_request(
        message,
        llm,
        publisher
    )

    #Empty mapped_data should prevent the LLM from being called
    llm.invoke.assert_not_called()
    #Nothing should be published either
    publisher.publish.assert_not_called()
    
    
#Tests that invalid threat-classification JSON falls back to safe defaults and still publishes
def test_threat_classify_invalid_json_uses_defaults_and_publishes():
    llm = MagicMock()
    publisher = MagicMock()

    #Simulate the LLM returning text that cannet be parsed as JSON
    llm.invoke.return_value = "not valid json"

    message = {
        "grid": "11SLT8531568940",
        "mapped_data": {
            "incident": "Suspicious vessel activity"
        },
        "description": "Suspicious vessel activity reported nearby.",
        "source_id": "source-1"
    }

    #Run threat-classification handler
    handle_threat_classify_request(
        message,
        llm,
        publisher
    )

    #Verify the hhandler attempted to classify the incident once
    llm.invoke.assert_called_once()

    #Invalid JSON should fall back to safe default values
    assert message["mapped_data"]["threat_level"] == "low"
    assert message["mapped_data"]["violence_level"] == "none"
    #Verify the parsed_data copy also contains those defaults
    assert message["parsed_data"]["threat_level"] == "low"
    assert message["parsed_data"]["violence_level"] == "none"

    #Verify the completed message is still sent to the piracy.parsed route
    publisher.publish.assert_called_once_with(
        "piracy.parsed",
        message
    )
    
    
#Tests that valid threat-classification JSON is added to the message before publishing
def test_threat_classify_valid_json_adds_classification():
    llm = MagicMock()
    publisher = MagicMock()

    #Simulate a valid JSON response from the LLM
    llm.invoke.return_value = """
    {
        "threat_level": "high",
        "violence_level": "serious"
    }
    """

    message = {
        "grid": "11SLT8531568940",
        "mapped_data": {
            "incident": "Suspicious vessel activity"
        },
        "description": "Suspicious vessel activity reported nearby.",
        "source_id": "source-1"
    }

    #Run threat-classification handler
    handle_threat_classify_request(
        message,
        llm,
        publisher
    )

    #Verify the classification returned by the LLM was added to the message
    assert message["mapped_data"]["threat_level"] == "high"
    assert message["mapped_data"]["violence_level"] == "serious"

    #Verify the updated message was published
    publisher.publish.assert_called_once_with(
        "piracy.parsed",
        message
    )
    
    
#Tests that JSON wrapped in Markdown code fences is parsed correctly
def test_threat_classify_strips_markdown_fences():
    llm = MagicMock()
    publisher = MagicMock()

    #Simulate a common LLM response format where JSON is wrapped inside '''json ''' Markdown code fences
    llm.invoke.return_value = (
        "```json\n"
        "{\n"
        '    "threat_level": "moderate",\n'
        '    "violence_level": "minor"\n'
        "}\n"
        "```"
    )

    message = {
        "grid": "11SLT8531568940",
        "mapped_data": {
            "incident": "Suspicious vessel activity"
        },
        "description": "Suspicious vessel activity reported nearby.",
        "source_id": "source-1"
    }

    #Run threat-classification handler
    handle_threat_classify_request(
        message,
        llm,
        publisher
    )

    #Verify the handler removed the Markdown formatting and parsed the JSON values correctly
    assert message["mapped_data"]["threat_level"] == "moderate"
    assert message["mapped_data"]["violence_level"] == "minor"

    #Verify the correctly parsed message was published
    publisher.publish.assert_called_once_with(
        "piracy.parsed",
        message
    )