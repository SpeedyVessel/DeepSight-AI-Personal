from rag_sqlite_app.vector_store import safe_str_cast
from rag_sqlite_app.vector_store import safe_str_cast, preprocess_timeseries_data
from rag_sqlite_app.jobs.piracy_jobs import handle_threat_classify_request
from unittest.mock import MagicMock


# Tests that safe_str_cast normalizes normal string values.
def test_safe_str_cast_normalizes_string():
    result = safe_str_cast("  11SLT 85315 68940  ")

    assert result == "11SLT8531568940"
    
    
# Tests that safe_str_cast converts None into the fallback string "UNKNOWN".
def test_safe_str_cast_none_returns_unknown():
    result = safe_str_cast(None)

    assert result == "UNKNOWN"
    
    
# Tests that time-series array strings are expanded into individual records.
def test_preprocess_timeseries_data_expands_arrays():
    report = {
        "grid": "11SLT8531568940",
        "date": '["2026-09-11T10:00:00Z", "2026-09-11T11:00:00Z"]',
        "temperature": "[25.0, 26.0]"
    }

    result = preprocess_timeseries_data(report)

    assert len(result) == 2

    assert result[0]["grid"] == "11SLT8531568940"
    assert result[0]["date"] == "2026-09-11T10:00:00Z"
    assert result[0]["temperature"] == 25.0

    assert result[1]["date"] == "2026-09-11T11:00:00Z"
    assert result[1]["temperature"] == 26.0
    
    
# Tests that scalar values are copied into every expanded time-series record.
def test_preprocess_timeseries_data_preserves_scalar_fields():
    report = {
        "grid": "11SLT8531568940",
        "source": "weather_api",
        "date": '["2026-09-11T10:00:00Z", "2026-09-11T11:00:00Z"]'
    }

    result = preprocess_timeseries_data(report)

    assert len(result) == 2

    assert result[0]["source"] == "weather_api"
    assert result[1]["source"] == "weather_api"
    
    
# Tests that invalid JSON array data is handled safely.
def test_preprocess_timeseries_data_invalid_json_returns_empty_list():
    report = {
        "grid": "11SLT8531568940",
        "date": '["2026-09-11T10:00:00Z", invalid]',
        "temperature": "[25.0, 26.0]"
    }

    result = preprocess_timeseries_data(report)

    assert result == []
    
    
# Tests that reports without a date array are returned unchanged.
def test_preprocess_timeseries_data_without_date_array_returns_original():
    report = {
        "grid": "11SLT8531568940",
        "temperature": 25.0,
        "source": "weather_api"
    }

    result = preprocess_timeseries_data(report)

    assert result == [report]
    
    
# Tests that threat classification skips processing when mapped_data is empty.
def test_threat_classify_skips_empty_mapped_data():
    llm = MagicMock()
    publisher = MagicMock()

    message = {
        "grid": "11SLT8531568940",
        "mapped_data": {},
        "description": "Suspicious vessel activity reported nearby.",
        "source_id": "source-1"
    }

    handle_threat_classify_request(
        message,
        llm,
        publisher
    )

    llm.invoke.assert_not_called()
    publisher.publish.assert_not_called()
    
    
# Tests that threat classification calls the LLM and publishes the result.
def test_threat_classify_calls_llm_and_publishes():
    llm = MagicMock()
    publisher = MagicMock()

    llm.invoke.return_value.content = '{"threat_level": "high"}'

    message = {
        "grid": "11SLT8531568940",
        "mapped_data": {
            "incident": "Suspicious vessel activity"
        },
        "description": "Suspicious vessel activity reported nearby.",
        "source_id": "source-1"
    }

    handle_threat_classify_request(
        message,
        llm,
        publisher
    )

    llm.invoke.assert_called_once()
    publisher.publish.assert_called_once()
    
    
# Tests that invalid threat-classification JSON falls back to safe defaults and still publishes.
def test_threat_classify_invalid_json_uses_defaults_and_publishes():
    llm = MagicMock()
    publisher = MagicMock()

    # The handler passes the LLM response directly into json.loads(),
    # so return a plain invalid string here.
    llm.invoke.return_value = "not valid json"

    message = {
        "grid": "11SLT8531568940",
        "mapped_data": {
            "incident": "Suspicious vessel activity"
        },
        "description": "Suspicious vessel activity reported nearby.",
        "source_id": "source-1"
    }

    handle_threat_classify_request(
        message,
        llm,
        publisher
    )

    llm.invoke.assert_called_once()

    assert message["mapped_data"]["threat_level"] == "low"
    assert message["mapped_data"]["violence_level"] == "none"
    assert message["parsed_data"]["threat_level"] == "low"
    assert message["parsed_data"]["violence_level"] == "none"

    publisher.publish.assert_called_once_with(
        "piracy.parsed",
        message
    )
    
    
# Tests that valid threat-classification JSON is added to the message before publishing.
def test_threat_classify_valid_json_adds_classification():
    llm = MagicMock()
    publisher = MagicMock()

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

    handle_threat_classify_request(
        message,
        llm,
        publisher
    )

    assert message["mapped_data"]["threat_level"] == "high"
    assert message["mapped_data"]["violence_level"] == "serious"

    publisher.publish.assert_called_once_with(
        "piracy.parsed",
        message
    )
    
    
# Tests that an invalid threat level falls back to "low".
def test_threat_classify_invalid_threat_level_uses_default():
    llm = MagicMock()
    publisher = MagicMock()

    llm.invoke.return_value = """
    {
        "threat_level": "extreme",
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

    handle_threat_classify_request(
        message,
        llm,
        publisher
    )

    assert message["mapped_data"]["threat_level"] == "low"
    assert message["mapped_data"]["violence_level"] == "serious"

    publisher.publish.assert_called_once_with(
        "piracy.parsed",
        message
    )
    
    
# Tests that JSON wrapped in Markdown code fences is parsed correctly.
def test_threat_classify_strips_markdown_fences():
    llm = MagicMock()
    publisher = MagicMock()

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

    handle_threat_classify_request(
        message,
        llm,
        publisher
    )

    assert message["mapped_data"]["threat_level"] == "moderate"
    assert message["mapped_data"]["violence_level"] == "minor"

    publisher.publish.assert_called_once_with(
        "piracy.parsed",
        message
    )