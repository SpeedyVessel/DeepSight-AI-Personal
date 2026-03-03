import json
from datetime import datetime, timezone
from ..base_scraper import BaseScraper
import pypdf
from io import BytesIO


#TODO testing: use grid 39PUQ5845554639 as an example possible grid to see if we can pull our fake report

# Deeply AI generated:
class Scraper_piracy(BaseScraper):
    def __init__(self, publisher):
        # TODO: Replace with actual piracy data source URL
        super().__init__("https://example.com/piracy-placeholder", publisher)

    def _extract_text_from_pdf(self, pdf_content: bytes) -> str:
        """
        Extracts text from PDF content.
        
        Args:
            pdf_content: The byte content of the PDF file.
            
        Returns:
            The extracted text from the PDF.
        """
        text = ""
        try:
            pdf_file = BytesIO(pdf_content)
            pdf_reader = pypdf.PdfReader(pdf_file)
            for page in pdf_reader.pages:
                page_text = page.extract_text()
                if page_text:
                    text += page_text
        except Exception as e:
            print(f"Could not read PDF content: {e}")
        return text

    def scrape_website(self) -> dict:
        """Retrieves raw piracy report text from the source.
        TODO: Scraper team — replace this with actual scraping logic.
        This method should return a dict containing at minimum:
            - 'raw_text': the full text of the piracy report
            - any other metadata available from the source (date, region, etc.)
        
        If the scraped content is a PDF, you can use the `_extract_text_from_pdf`
        method to get the text from it. For example:
        
        import requests
        response = requests.get(pdf_url)
        if response.status_code == 200:
            pdf_text = self._extract_text_from_pdf(response.content)
            # ... then use pdf_text as raw_text
        """

        #fake data
        fake_report = {
            "raw_text": (
                "On 14 Feb 2026, a bulk carrier was approached by two skiffs "
                "approximately 150 NM SE of Mogadishu. Armed individuals attempted "
                "to board. Ship increased speed and crew activated fire hoses. "
                "Skiffs aborted after 20 minutes. No injuries reported."
            ),
            "source_url": self.url,
            "report_date": "2026-02-14",
        }
        return fake_report

    def parse_content(self, data: dict) -> str:
        """Processes scraped piracy data: hashes, checks for changes, publishes.

        TODO: Scraper team — add any pre-processing of raw scraped data here.
        The raw_text field is what Mistral will later parse into structured fields.
        Keep raw_text intact, adding metadata as needed.
        """

        # Hash the raw content for change detection (same as weather/wave)
        json_data = json.dumps(data)
        self.hash_scraped_data(json_data)

        self.publish_updated_hash()

        if self.is_new_hash():
            data['grid'] = self.grid
            data['url'] = self.url
            data['timestamp'] = datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')

            request_id = self.curr_request
            if request_id:
                data['request_id'] = request_id

            # Publish raw piracy data to data_processor
            self.publisher.publish("newdata.piracy", data)
            self.save_scraped_data(data, "piracy_report")

        return json_data
