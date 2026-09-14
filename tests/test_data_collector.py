#MagicMock creates fake objects that record how they are used
#Here it is used as a fake RabbitMQ publisher so Docker/RabbitMQ does not need to be running during these tests
from unittest.mock import MagicMock
import sys
import pytest
from pathlib import Path

#Add the Data Collector folder so its internal "src" imports work when running pytest.
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "data_collector"))

#Import the real BaseScraper class being tested
from src.core.base_scraper import BaseScraper

#BaseScraper requires these methods to exist, the tests focus on BaseScraper behavior, not real webiste scraping
class DummyScraper(BaseScraper):
    def scrape_website(self):
        return {}

    def parse_content(self, data):
        return data


#Tests that a valid MGRS grid is converted into latitude and longitude.
def test_grid_to_latlng_valid_mgrs():
    #Fake RabbitMQ publisher
    publisher = MagicMock()

    #Create a test scraper using a dummy URL and fake publisher
    scraper = DummyScraper(
        "https://example.com",
        publisher
    )

    #Run real MGRS-to-latitude/longitude conversion
    lat, lon = scraper.grid_to_latlng("11SLT8531568940")

    #Verify both reurned valeus are floats
    assert isinstance(lat, float)
    assert isinstance(lon, float)

    #Verify the results are inside valid geographic coordinate ranges
    assert -90 <= lat <= 90
    assert -180 <= lon <= 180
    
    
#Verify invalid MGRS input is rejected
def test_grid_to_latlng_invalid_mgrs():
    publisher = MagicMock()

    scraper = DummyScraper(
        "https://example.com",
        publisher
    )

    #Verify invalid MGRS input raises a ValueError.
    with pytest.raises(ValueError):
        scraper.grid_to_latlng("!!!")
    
    
#Tests that a valid Blake2B hash is accepted.
def test_validate_hash_accepts_valid_hash():
    publisher = MagicMock()

    scraper = DummyScraper(
        "https://example.com",
        publisher
    )

    #A Blake2B hex hash should contain 128 characters
    valid_hash = "a" * 128

    #Run real validation function
    result = scraper.validate_hash(valid_hash)

    #Verify the valid hash is returned unchanged
    assert result == valid_hash
    
    
#Tests that a Blake2B hash with the wrong length is rejected.
def test_validate_hash_rejects_wrong_length():
    publisher = MagicMock()

    scraper = DummyScraper(
        "https://example.com",
        publisher
    )

    invalid_hash = "a" * 64

    try:
        scraper.validate_hash(invalid_hash)
        #If validation accepts the bad hash, the test fails
        assert False, "Expected ValueError for invalid hash length"
    except ValueError:
        pass
    
    
#Tests that scraped text is hashed and stored as a valid Blake2B hash.
def test_hash_scraped_data_stores_hash():
    publisher = MagicMock()

    scraper = DummyScraper(
        "https://example.com",
        publisher
    )

    #Run hashing logic on sample scraped content
    scraper.hash_scraped_data("sample scraped content")

    #Retrieve the generated hash
    result = scraper.get_new_hash()

    #Verify the hash is a string
    assert isinstance(result, str)
    #Verify the expected Blake2B is 128 characters long
    assert len(result) == 128
    #Verify every character is a valid hexadecimal
    int(result, 16)
    
    
#Tests that a different newly generated hash is recognized as new.
def test_is_new_hash_returns_true_for_different_hash():
    publisher = MagicMock()

    scraper = DummyScraper(
        "https://example.com",
        publisher
    )

    #Simulate an old stored hash
    scraper.set_stored_hashes("a" * 128)
    #Simulate a different hash from the newest scrape
    scraper.set_new_hash("b" * 128)

    #Difference hashes should be treated as new/changed data
    assert scraper.is_new_hash() is True
    
    
#Tests that an unchanged hash is recognized as not new.
def test_is_new_hash_returns_false_for_same_hash():
    publisher = MagicMock()

    scraper = DummyScraper(
        "https://example.com",
        publisher
    )

    same_hash = "c" * 128

    #Set old and new hashes to the same value
    scraper.set_stored_hashes(same_hash)
    scraper.set_new_hash(same_hash)

    #Matching hashes mean the scraper content has not changed
    assert scraper.is_new_hash() is False
    
    
#Tests that a hash lookup request is published with the expected message fields.
def test_publish_hash_request_sends_expected_message():
    publisher = MagicMock()

    scraper = DummyScraper(
        "https://example.com/weather",
        publisher
    )

    #Set MGRS grid associated with the scrape
    scraper.set_grid("11SLT8531568940")

    #Run hash-request publishing logic
    scraper.publish_hash_request()

    #Verify exactly one message was sent with the expected routing key and message fields
    publisher.publish.assert_called_once_with(
        "hash.request",
        {
            "url": "https://example.com/weather",
            "grid": "11SLT8531568940",
            "reply_to": scraper.response_key
        }
    )
    
    
#Tests that an updated hash is published with the current request ID
def test_publish_updated_hash_includes_request_id():
    publisher = MagicMock()

    scraper = DummyScraper(
        "https://example.com/weather",
        publisher
    )

    #Set values needed to build the hash.store message
    scraper.set_grid("11SLT8531568940")
    scraper.set_new_hash("e" * 128)
    #Simulate the scraper currently processing this request
    scraper.curr_request = "req-123"

    #Run updated-hash publishing logic
    scraper.publish_updated_hash()

    #Verify the scraper attempts to send the correct hash.store message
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
    
    
#Verify parsed site data is sent to the RAG parsing route
def test_publish_site_data_sends_to_rag_parse():
    publisher = MagicMock()

    scraper = DummyScraper(
        "https://example.com/weather",
        publisher
    )

    #Example data that would normally come from a scraper
    site_data = {
        "grid": "11SLT8531568940",
        "temperature": 25.0
    }

    #Run publishing function
    scraper.publish_site_data(site_data)

    #Verify the collector attempts to send the data to rag.parse using priority 1
    publisher.publish.assert_called_once_with("rag.parse", site_data, priority=1)