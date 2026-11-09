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
def test_imo_reports_against_expected_output(scraper):

    pdf_files = sorted(PDF_DIR.glob("*.pdf"))

    # Ensure all 10 reports are available.
    assert len(pdf_files) == 10, (
        f"Expected 10 IMO PDFs, found {len(pdf_files)}"
    )

    failures = []

    for pdf_file in pdf_files:

        report_name = pdf_file.stem

        try:
            # Run the real PDF extraction and parsing.
            actual_output = scraper.parse_incidents(pdf_file)

            # Load the manually verified expected output.
            expected_output = load_expected_output(report_name)

            # Compare the actual output with expected output.
            if actual_output != expected_output:

                failures.append({
                    "report": report_name,
                    "expected": expected_output,
                    "actual": actual_output
                })

        except Exception as error:

            failures.append({
                "report": report_name,
                "error": str(error)
            })

    # Report all failures together instead of stopping at
    # the first PDF that fails.
    if failures:
        pytest.fail(
            json.dumps(
                failures,
                indent=4,
                ensure_ascii=False,
                default=str
            )
        )


# Ensure every PDF has a matching expected JSON file.
def test_all_pdfs_have_expected_files():

    pdf_files = list(PDF_DIR.glob("*.pdf"))

    for pdf_file in pdf_files:

        expected_file = EXPECTED_DIR / f"{pdf_file.stem}.json"

        assert expected_file.exists(), (
            f"Missing expected JSON for {pdf_file.name}"
        )


# Ensure the scraper returns a list of incidents.
def test_imo_parser_returns_incident_list(scraper):

    pdf_files = sorted(PDF_DIR.glob("*.pdf"))

    for pdf_file in pdf_files:

        result = scraper.parse_incidents(pdf_file)

        assert isinstance(result, list), (
            f"{pdf_file.name} did not return a list"
        )


# Ensure no incident is missing its basic identifying fields.
def test_imo_incidents_have_required_fields(scraper):

    pdf_files = sorted(PDF_DIR.glob("*.pdf"))

    for pdf_file in pdf_files:

        incidents = scraper.parse_incidents(pdf_file)

        for incident in incidents:

            assert incident.get("incident_number"), (
                f"Missing incident number in {pdf_file.name}"
            )

            assert incident.get("date"), (
                f"Missing incident date in {pdf_file.name}"
            )

            assert incident.get("ship_name"), (
                f"Missing ship name in {pdf_file.name}"
            )
