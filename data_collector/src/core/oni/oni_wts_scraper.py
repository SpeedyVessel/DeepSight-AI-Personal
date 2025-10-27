from ..base_scraper import BaseScraper
from src.config import Config
from playwright.sync_api import sync_playwright
from datetime import datetime, timezone
from urllib.parse import urlparse, unquote
from pathlib import Path
import json, re, os
from io import BytesIO
from pypdf import PdfReader
import tempfile
from io import BytesIO
from pypdf import PdfReader
import ocrmypdf

def extract_pdf_text(pdf_bytes: bytes) -> str:
    """Extract text from PDF, using OCR if needed."""
    with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as temp_in:
        temp_in.write(pdf_bytes)
        temp_in.flush()

        temp_out = tempfile.NamedTemporaryFile(suffix="_ocr.pdf", delete=False)
        temp_out.close()

        try:
            ocrmypdf.ocr(temp_in.name, temp_out.name, force_ocr=True, skip_text=True, quiet=True)
            reader = PdfReader(temp_out.name)
            chunks = []
            for page in reader.pages:
                text = page.extract_text() or ""
                chunks.append(text)
            return "\n".join(chunks).strip()
        except Exception as e:
            print("OCR failed:", e)
            return ""

def extract_pdf_text(pdf_bytes: bytes) -> str:
    """Extract text using pypdf (fast, simple)."""
    reader = PdfReader(BytesIO(pdf_bytes))
    chunks = []
    for page in reader.pages:
        try:
            chunks.append(page.extract_text() or "")
        except Exception:
            pass
    return "\n".join(chunks).strip()

def make_safe_slug(href: str) -> str:
    p = urlparse(href)
    fname = os.path.basename(p.path)               # e.g., "WTS_20250917.pdf"
    stem = os.path.splitext(unquote(fname))[0]     # -> "WTS_20250917"
    slug = re.sub(r'[^A-Za-z0-9._-]+', '_', stem).strip('_')
    return slug[:120] or "item"

def parse_date_from_text_or_href(text: str, href: str):
    m = re.search(r'(\d{4})(\d{2})(\d{2})', href) or re.search(r'(\d{4})(\d{2})(\d{2})', text)
    if m:
        y, mo, d = m.groups()
        try:
            dt_obj = datetime(int(y), int(mo), int(d)).date()
            return dt_obj, dt_obj.isoformat()
        except ValueError:
            pass
    m2 = re.search(r'([A-Za-z]+)\s+(\d{1,2}),\s*(\d{4})', text)
    if m2:
        try:
            dt_obj = datetime.strptime(m2.group(0), "%B %d, %Y").date()
            return dt_obj, dt_obj.isoformat()
        except ValueError:
            pass
    return None, None

def choose_current_issue(candidates):
    for c in candidates:
        if "current issue" in c["text"].lower():
            return c
    dated = [c for c in candidates if c["date_obj"] is not None]
    if dated:
        dated.sort(key=lambda c: c["date_obj"], reverse=True)
        return dated[0]
    return candidates[0] if candidates else None


class Scraper_ONI_WTS(BaseScraper):
    """
    Scrapes ONI's WTS page, finds the Current Issue (or newest) PDF,
    extracts TEXT (no PDF saved), and writes JSON + TXT.
    """
    def __init__(self):
        super().__init__("https://www.oni.navy.mil/ONI-Reports/Shipping-Threat-Reports/Worldwide-Threat-to-Shipping/")
        self.base = "https://www.oni.navy.mil"

    def normalize(self, text: str) -> str:
        return text.replace("\r\n", "\n").replace("\r", "\n").strip()

    def _write_txt(self, slug: str, text: str) -> str:
        outdir = Path(Config.DATA_DIR) / "txt"
        outdir.mkdir(parents=True, exist_ok=True)
        path = outdir / f"{slug}.txt"
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
        self.logger.info(f"TXT saved -> {path}")
        return str(path)

    def scrape_website(self) -> dict[str, str]:
        Path(Config.DATA_DIR).mkdir(parents=True, exist_ok=True)

        emitted = 0
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            context = browser.new_context(
                user_agent=("Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                            "AppleWebKit/537.36 (KHTML, like Gecko) "
                            "Chrome/124.0.0.0 Safari/537.36")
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
                page.goto(self.url, wait_until="domcontentloaded", timeout=45000)
                page.wait_for_selector("a[href]", timeout=20000)

                anchors = page.locator("a[href$='.pdf'], a[href*='.pdf?']")
                count = anchors.count()
                candidates, seen = [], set()
                for i in range(count):
                    a = anchors.nth(i)
                    href = (a.get_attribute("href") or "").strip()
                    text = (a.inner_text() or "").strip()
                    if not href:
                        continue
                    if not href.startswith("http"):
                        href = f"{self.base.rstrip('/')}/{href.lstrip('/')}"
                    if href in seen:
                        continue
                    seen.add(href)
                    date_obj, date_iso = parse_date_from_text_or_href(text, href)
                    candidates.append({"text": text, "href": href, "date_obj": date_obj, "date_iso": date_iso})

                if not candidates:
                    self.logger.warning("No PDF links found.")
                    return {"count_emitted": 0}

                chosen = choose_current_issue(candidates)
                if not chosen:
                    self.logger.warning("No suitable PDF candidate chosen.")
                    return {"count_emitted": 0}

                href, text, date_iso = chosen["href"], chosen["text"], chosen["date_iso"]

                # Download PDF bytes and extract text (no file saved)
                resp = context.request.get(href)
                assert resp.ok, f"{href} -> HTTP {resp.status()}"
                pdf_bytes = resp.body()
                extracted = extract_pdf_text(pdf_bytes)
                slug = make_safe_slug(href)
                txt_path = self._write_txt(slug, extracted)

                # Build data record that includes the extracted text
                data_dict = self.parse_content(href, text)
                data_dict["pdf_text"] = extracted
                data_dict["pdf_text_chars"] = len(extracted)
                data_dict["txt_path"] = txt_path

                # Hash & publish (site_json drives dedupe)
                site_json = json.dumps(
                    data_dict, sort_keys=True, separators=(",", ":"), ensure_ascii=False
                )
                self.new_hashes[href] = (
                    self.hash_scraped_data(site_json),
                    datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S"),
                )

                if self.is_new_hash(href):
                    # Save JSON via BaseScraper
                    self.save_scraped_data(data_dict, slug)
                    self.logger.info("Publishing site data to rmq")
                    self.publish_site_data(data_dict)
                    emitted += 1
                else:
                    self.logger.info("PDF content unchanged (hash match) — skipping publish")

            finally:
                context.close()
                browser.close()

        # Persist hashes + publish hash index
        self.save_hash_data()
        self.logger.info("Publishing new hash to rmq")
        self.publish_updated_hash()

        return {"count_emitted": emitted}

    def parse_content(self, href: str, link_text: str) -> dict[str, str]:
        _, date_iso = parse_date_from_text_or_href(link_text, href)
        return {
            "href": href,
            "title": link_text or href.split("/")[-1],
            "source": "ONI_WTS",
            "timestamp": datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S"),
            "published_date": date_iso,
            "url": self.url,
            "scraped_at": datetime.now(timezone.utc).isoformat(),
        }
