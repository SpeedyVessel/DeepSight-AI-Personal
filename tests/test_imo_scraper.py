# Tests the IMO scraper against 10 saved PDF reports.
# Uses real PDF parsing, but a fake publisher so RabbitMQ and Docker do not need to be running.
from unittest.mock import MagicMock
import sys
import json
import pytest
from pathlib import Path

# Add the Data Collector folder so internal imports work.
sys.path.insert(0,str(Path(__file__).resolve().parents[1] / "data_collector"))

from data_collector.src.core.imo.imo_scraper import IMOScraper

# Define test directories.
TEST_DIR = Path(__file__).resolve().parent / "fixtures"
PDF_DIR = TEST_DIR / "imo_pdfs"
EXPECTED_DIR = TEST_DIR / "output_test_results"
# Get all PDF files.
PDF_FILES = sorted(PDF_DIR.glob("*.pdf"))

# Create the scraper with a fake RabbitMQ publisher.
@pytest.fixture
def scraper():
    publisher = MagicMock()
    return IMOScraper(publisher)


# Load the expected JSON output for a PDF.
def load_expected_output(pdf_name):
    expected_file = EXPECTED_DIR / f"{pdf_name}.json"

    assert expected_file.exists(), (
        f"Expected output file not found: {expected_file}"
    )

    with expected_file.open("r", encoding="utf-8") as file:
        return json.load(file)


# Compare actual and expected results.
def test_expected_number_of_pdfs():

    assert len(PDF_FILES) == 10, (
        f"Expected 10 IMO PDFs, found {len(PDF_FILES)}"
    )

@pytest.mark.parametrize("pdf_file", PDF_FILES, ids=lambda pdf_file: pdf_file.stem)

def test_imo_report(scraper, pdf_file):
    report_name = pdf_file.stem
    
    actual_output = scraper.parse_incidents(pdf_file)
    assert isinstance(actual_output, list), (
        f"{report_name} did not return a list"
    )

    for index, incident in enumerate(actual_output):
        assert incident.get("incident_number"), (
            f"{report_name} incident {index} is missing incident_number"
        )
        assert incident.get("date"), (
            f"{report_name} incident {index} is missing incident date"
        )
        assert incident.get("ship_name"), (
            f"{report_name} incident {index} is missing ship name"
        )

    expected_output = load_expected_output(report_name)
    assert normalise_text(actual_output) == normalise_text(expected_output), (
        f"{report_name}: Parsed output does not match expected output"
    )
def normalise_text(value):

    if isinstance(value, str):
        return value.replace("\u2019", "'").replace("\u2018", "'")

    if isinstance(value, list):
        return [normalise_text(item) for item in value]

    if isinstance(value, dict):
        return {
            key: normalise_text(item)
            for key, item in value.items()
        }

    return value

