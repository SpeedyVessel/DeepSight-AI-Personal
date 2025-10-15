from ..base_scraper import BaseScraper
from src.config import Config
from playwright.sync_api import sync_playwright
from datetime import datetime, timezone
import json
import re


class Scraper_ONI_WTS(BaseScraper):
    """
    Scrapes ONI's Worldwide Threat to Shipping page, extracts PDF links,
    emits one record per PDF (hash key = PDF href), publishes new items.
    """
    def __init__(self):
        super().__init__("https://www.oni.navy.mil/ONI-Reports/Shipping-Threat-Reports/Worldwide-Threat-to-Shipping/")
        self.base = "https://www.oni.navy.mil"

    def normalize(self, text: str) -> str:
        return text.replace("\r\n", "\n").replace("\r", "\n").strip()

    def scrape_website(self) -> dict[str, str]:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            context = browser.new_context(
                user_agent=(
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                    "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
                )
            )
            context.set_extra_http_headers({
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
                "Accept-Language": "en-US,en;q=0.9",
                "Referer": self.base,
                "Cache-Control": "no-cache",
                "Pragma": "no-cache",
            })
            page = context.new_page()
            try:
                # Load page; ONI sometimes 404s on partial/blocked loads, so retry once
                page.goto(self.url, wait_until="domcontentloaded", timeout=30000)
                page.wait_for_selector("a[href]", timeout=15000)

                # Collect likely PDF anchors; ONI uses both absolute & relative
                pdfs = page.locator("a[href$='.pdf'], a[href*='.pdf?']")
                count = pdfs.count()
                hrefs: list[tuple[str, str]] = []

                for i in range(count):
                    a = pdfs.nth(i)
                    href = (a.get_attribute("href") or "").strip()
                    text = (a.inner_text() or "").strip()
                    if not href:
                        continue
                    if not href.lower().endswith(".pdf") and ".pdf" not in href.lower():
                        continue
                    # normalize to absolute URL
                    if not href.startswith("http"):
                        href = f"{self.base.rstrip('/')}/{href.lstrip('/')}"
                    hrefs.append((text, href))

                # De-dup and process
                seen = set()
                emitted = 0
                for text, href in hrefs:
                    if href in seen:
                        continue
                    seen.add(href)

                    data_dict = self.parse_content(href, text)
                    site_json = json.dumps(
                        data_dict, sort_keys=True, separators=(",", ":"), ensure_ascii=False
                    )
                    self.new_hashes[href] = (
                        self.hash_scraped_data(site_json),
                        datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S"),
                    )

                    if self.is_new_hash(href):
                        slug = href.split("/")[-1].replace(".pdf", "")
                        self.save_scraped_data(data_dict, slug)
                        self.logger.info("Publishing site data to rmq")
                        self.publish_site_data(data_dict)
                        emitted += 1

            finally:
                context.close()
                browser.close()

        # persist hashes + publish hash index 
        self.save_hash_data()
        self.logger.info("Publishing new hash to rmq")
        self.publish_updated_hash()

        return {"count_emitted": emitted}

    def parse_content(self, href: str, link_text: str) -> dict[str, str]:
        """
        One record per PDF link with basic metadata.
        If you later want to parse the PDF itself, fetch bytes here and extend.
        """
        date_iso = None
        # Try to pull yyyymmdd from filename 
        m = re.search(r"(\d{4})(\d{2})(\d{2})", href)
        if m:
            y, mo, d = m.groups()
            date_iso = f"{y}-{mo}-{d}"

        return {
            "href": href,
            "title": link_text or href.split("/")[-1],
            "source": "ONI_WTS",
            "timestamp": datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S"),
            "published_date": date_iso,
            "url": self.url,
            "scraped_at": datetime.now(timezone.utc).isoformat(),
        }
