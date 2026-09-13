from unittest.mock import MagicMock
import sys
from pathlib import Path

# Add the Data Collector folder so its internal "src" imports work.
sys.path.insert(
    0,
    str(Path(__file__).resolve().parents[1] / "data_collector")
)

from src.core.base_scraper import BaseScraper

class DummyScraper(BaseScraper):
    def scrape_website(self):
        return {}

    def parse_content(self, data):
        return data


# Tests that a valid MGRS grid is converted into latitude and longitude.
def test_grid_to_latlng_valid_mgrs():
    publisher = MagicMock()

    scraper = DummyScraper(
        "https://example.com",
        publisher
    )

    lat, lon = scraper.grid_to_latlng("11SLT8531568940")

    assert isinstance(lat, float)
    assert isinstance(lon, float)

    assert -90 <= lat <= 90
    assert -180 <= lon <= 180
    
    
# Tests that an invalid MGRS grid raises a ValueError.
def test_grid_to_latlng_invalid_mgrs():
    publisher = MagicMock()

    scraper = DummyScraper(
        "https://example.com",
        publisher
    )

    try:
        scraper.grid_to_latlng("!!!")
        assert False, "Expected ValueError for invalid MGRS input"
    except ValueError:
        pass
    
    
# Tests that a valid Blake2B hash is accepted.
def test_validate_hash_accepts_valid_hash():
    publisher = MagicMock()

    scraper = DummyScraper(
        "https://example.com",
        publisher
    )

    valid_hash = "a" * 128

    result = scraper.validate_hash(valid_hash)

    assert result == valid_hash
    
    
# Tests that a Blake2B hash with the wrong length is rejected.
def test_validate_hash_rejects_wrong_length():
    publisher = MagicMock()

    scraper = DummyScraper(
        "https://example.com",
        publisher
    )

    invalid_hash = "a" * 64

    try:
        scraper.validate_hash(invalid_hash)
        assert False, "Expected ValueError for invalid hash length"
    except ValueError:
        pass
    
    
# Tests that a 128-character hash containing non-hex characters is rejected.
def test_validate_hash_rejects_non_hex():
    publisher = MagicMock()

    scraper = DummyScraper(
        "https://example.com",
        publisher
    )

    invalid_hash = "g" * 128

    try:
        scraper.validate_hash(invalid_hash)
        assert False, "Expected ValueError for non-hex hash"
    except ValueError:
        pass
    
    
# Tests that scraped text is hashed and stored as a valid Blake2B hash.
def test_hash_scraped_data_stores_hash():
    publisher = MagicMock()

    scraper = DummyScraper(
        "https://example.com",
        publisher
    )

    scraper.hash_scraped_data("sample scraped content")

    result = scraper.get_new_hash()

    assert isinstance(result, str)
    assert len(result) == 128
    int(result, 16)
    
    
# Tests that a different newly generated hash is recognized as new.
def test_is_new_hash_returns_true_for_different_hash():
    publisher = MagicMock()

    scraper = DummyScraper(
        "https://example.com",
        publisher
    )

    scraper.set_stored_hashes("a" * 128)
    scraper.set_new_hash("b" * 128)

    assert scraper.is_new_hash() is True
    
    
# Tests that an unchanged hash is recognized as not new.
def test_is_new_hash_returns_false_for_same_hash():
    publisher = MagicMock()

    scraper = DummyScraper(
        "https://example.com",
        publisher
    )

    same_hash = "c" * 128

    scraper.set_stored_hashes(same_hash)
    scraper.set_new_hash(same_hash)

    assert scraper.is_new_hash() is False
    
    
# Tests that a scrape with no stored hash is treated as new.
def test_is_new_hash_returns_true_when_no_stored_hash():
    publisher = MagicMock()

    scraper = DummyScraper(
        "https://example.com",
        publisher
    )

    scraper.set_new_hash("d" * 128)

    assert scraper.is_new_hash() is True
    
    
# Tests that a hash lookup request is published with the expected message fields.
def test_publish_hash_request_sends_expected_message():
    publisher = MagicMock()

    scraper = DummyScraper(
        "https://example.com/weather",
        publisher
    )

    scraper.set_grid("11SLT8531568940")

    scraper.publish_hash_request()

    publisher.publish.assert_called_once_with(
        "hash.request",
        {
            "url": "https://example.com/weather",
            "grid": "11SLT8531568940",
            "reply_to": scraper.response_key
        }
    )
    
    
# Tests that an updated hash is published with the request ID when one exists.
def test_publish_updated_hash_includes_request_id():
    publisher = MagicMock()

    scraper = DummyScraper(
        "https://example.com/weather",
        publisher
    )

    scraper.set_grid("11SLT8531568940")
    scraper.set_new_hash("e" * 128)
    scraper.curr_request = "req-123"

    scraper.publish_updated_hash()

    publisher.publish.assert_called_once_with(
        "hash.store",
        {
            "url": "https://example.com/weather",
            "hash": "e" * 128,
            "grid": "11SLT8531568940",
            "reply_to": scraper.response_key,
            "request_id": "req-123"
        }
    )
    
    
# Tests that a valid stored hash from the Data Processor is saved.
def test_handle_hash_response_stores_valid_hash():
    publisher = MagicMock()

    scraper = DummyScraper(
        "https://example.com/weather",
        publisher
    )

    stored_hash = "f" * 128

    scraper.handle_hash_response({
        "hash": stored_hash
    })

    assert scraper.get_stored_hash() == stored_hash
    
    
# Tests that a missing stored hash is treated as a first-time scrape.
def test_handle_hash_response_with_no_hash_sets_none():
    publisher = MagicMock()

    scraper = DummyScraper(
        "https://example.com/weather",
        publisher
    )

    scraper.stored_hash = "a" * 128

    scraper.handle_hash_response({
        "hash": None
    })

    assert scraper.get_stored_hash() is None
    
    
# Tests that an incoming scrape request is placed into the scraper queue.
def test_handle_message_adds_request_to_queue():
    publisher = MagicMock()

    scraper = DummyScraper(
        "https://example.com/weather",
        publisher
    )

    message = {
        "grid": "11SLT8531568940",
        "request_id": "req-queue"
    }

    scraper.handle_message(message)

    queued_message = scraper.request_queue.get_nowait()

    assert queued_message == message
    
    
# Tests that parsed site data is published to the RAG parsing queue.
def test_publish_site_data_sends_to_rag_parse():
    publisher = MagicMock()

    scraper = DummyScraper(
        "https://example.com/weather",
        publisher
    )

    site_data = {
        "grid": "11SLT8531568940",
        "temperature": 25.0
    }

    scraper.publish_site_data(site_data)

    publisher.publish.assert_called_once_with(
        "rag.parse",
        site_data,
        priority=1
    )