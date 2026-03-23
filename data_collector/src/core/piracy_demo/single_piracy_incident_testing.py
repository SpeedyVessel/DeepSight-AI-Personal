import json
from datetime import datetime, timezone
from ..base_scraper import BaseScraper


class ScraperPiracyDemo(BaseScraper):
    def __init__(self, publisher):
        super().__init__("https://fake-piracy-demo.local/incident", publisher)
        self.grid = "38NNG2002445900"

    def scrape_website(self) -> dict:
        return {
        "raw_text": ("INCIDENT REPORT - NGA ANTI-SHIPPING ACTIVITY MESSAGE (ASAM)\n\n"
             "Incident Date: 2026-03-05T03:20:00Z\n"
             "Report Date: 2026-03-06T09:00:00Z\n\n"
             "Vessel Name: MV ATLANTIC PIONEER\n"
             "Vessel Type: Bulk Carrier\n"
             "Flag: Panama\n\n"
             "Location: 01°32'N 045°18'E (approximately 120 NM east of Mogadishu, Somalia)\n\n"
             "Incident Summary:\n"
             "At approximately 0320 UTC, MV ATLANTIC PIONEER reported being approached by two "
             "skiffs each carrying 4-6 armed men while transiting the Indian Ocean. The skiffs "
             "closed to within 200 meters and occupants fired automatic weapons at the bridge "
             "and superstructure. Master initiated evasive maneuvers, increased speed to maximum, "
             "and activated fire hoses and SSAS alert. After 35 minutes the skiffs broke off "
             "pursuit. No crew casualties. Minor hull damage to port side from small arms fire. "
             "Vessel and crew safe, proceeding to next port of call.\n\n"
             "Attack Type: Firing / Armed Attack\n"
             "Threat Level: Critical\n"
             "Casualties: None\n"
             "Damage: Minor hull damage (small arms fire)"
             ),
            "source_name": "Piracy_DEMO",
            "report_date": "2026-03-12",
        }

    def parse_content(self, data: dict) -> str:
        json_data = json.dumps(data)
        self.hash_scraped_data(json_data)
        self.publish_updated_hash()

        if self.is_new_hash():
            data['grid'] = self.grid
            data['url'] = self.url
            data['timestamp'] = datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')
            data['source_id'] = self.url

            self.publish_site_data(data)
            self.save_scraped_data(data, "piracy_report")

        return json_data
