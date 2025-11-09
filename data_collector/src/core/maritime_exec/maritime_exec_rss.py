# -----------------------------------------------------------------------------
# Maritime Executive → Piracy News scraper (HTML only)
# -----------------------------------------------------------------------------

from ..base_scraper import BaseScraper
from src.config import Config
from playwright.sync_api import sync_playwright
from datetime import datetime, timezone
from urllib.parse import urljoin, urlparse
from pathlib import Path
import json, re, os

LIST_URL = "https://maritime-executive.com/piracy-news"
BASE = "https://maritime-executive.com"

# --- tiny text helpers --------------------------------------------------------

def _clean_ws(s: str) -> str:
    """Replace NBSPs, collapse runs of whitespace to single spaces, and trim."""
    if not s:
        return ""
    s = s.replace("\xa0", " ")
    return " ".join(s.split())

def make_safe_slug_from_url(href: str) -> str:
    path = urlparse(href).path.strip("/").replace("/", "_")
    slug = re.sub(r"[^A-Za-z0-9._-]+", "_", path).strip("_")
    return (slug or "item")[:120]

def normalize_text(s: str) -> str:
    s = (s or "").replace("\r\n", "\n").replace("\r", "\n")
    # also normalize NBSPs inside paragraphs
    s = s.replace("\xa0", " ")
    return s.strip()

def parse_iso_date_from_text(s: str) -> str | None:
    if not s:
        return None
    s = _clean_ws(s)
    for fmt in ("%B %d, %Y", "%b %d, %Y", "%Y-%m-%d",
                "%Y-%m-%dT%H:%M:%S%z", "%Y-%m-%dT%H:%M:%S%Z",
                "%Y-%m-%dT%H:%M:%S"):
        try:
            dt = datetime.strptime(s, fmt)
            return dt.date().isoformat()
        except Exception:
            pass
    m = re.search(r"\b(\d{4}-\d{2}-\d{2})\b", s)
    return m.group(1) if m else None

# --- parse MarEx header like "PUBLISHED OCT 7, 2025 5:19 PM ..." --------------

MONTHS3 = {
    "JAN":1,"FEB":2,"MAR":3,"APR":4,"MAY":5,"JUN":6,
    "JUL":7,"AUG":8,"SEP":9,"OCT":10,"NOV":11,"DEC":12
}

def parse_mar_ex_header_date(text: str) -> str | None:
    """
    Handles lines like:
      'PUBLISHED OCT 7, 2025 5:19 PM BY THE MARITIME EXECUTIVE'
      'Published Oct 7, 2025 05:19 PM by The Maritime Executive'
    Returns YYYY-MM-DD or None.
    """
    if not text:
        return None
    line = _clean_ws(text).upper()
    if "PUBLISHED" not in line:
        return None
    # Find OCT 7, 2025 (allow any number of spaces)
    m = re.search(r"\b([A-Z]{3})\s+(\d{1,2}),\s*(\d{4})\b", line)
    if not m:
        return None
    mon3, day, year = m.group(1), int(m.group(2)), int(m.group(3))
    mon = MONTHS3.get(mon3)
    if not mon:
        return None
    try:
        return datetime(year, mon, day).date().isoformat()
    except Exception:
        return None

# -----------------------------------------------------------------------------
# Scraper
# -----------------------------------------------------------------------------

class Scraper_MarEx_Piracy(BaseScraper):
    """Scrapes Maritime Executive's Piracy News index and pulls latest articles."""

    def __init__(self, max_articles: int = 8):
        super().__init__(LIST_URL, publisher=None)
        self.base = BASE
        self.max_articles = max_articles

    def _write_txt(self, slug: str, text: str) -> str:
        outdir = Path(Config.DATA_DIR) / "txt"
        outdir.mkdir(parents=True, exist_ok=True)
        path = outdir / f"{slug}.txt"
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
        self.logger.info(f"TXT saved -> {path}")
        return str(path)

    def _dismiss_banners(self, p):
        for sel in [
            "#onetrust-accept-btn-handler",
            "button:has-text('Accept')",
            "button:has-text('I Accept')",
            "button:has-text('Agree')",
            "[aria-label*='accept']",
            "[id*='accept']",
        ]:
            try:
                p.locator(sel).first.click(timeout=900)
                break
            except Exception:
                pass

    def _collect_links_resilient(self, page):
        links = []
        try:
            cards = page.locator(
                "article:has(h2 a), article:has(h3 a), "
                ".article:has(h2 a), .article:has(h3 a), "
                ".article-list article, .article-list li, .listing article"
            )
            count = cards.count()
            n = min(count, self.max_articles)
            for i in range(n):
                card = cards.nth(i)
                link = card.locator("h2 a, h3 a, a[href]:not([href=''])").first
                href = (link.get_attribute("href") or "").strip()
                title = (card.locator("h2, h3, .title, .headline").first.inner_text() or "").strip()
                if href and not href.startswith("http"):
                    href = urljoin(self.base, href)
                if href and title:
                    links.append({"href": href, "title": title})
        except Exception:
            pass

        if not links:
            try:
                raw = page.eval_on_selector_all(
                    "a[href]:not([href=''])",
                    "els => els.map(e => ({href: e.href, text: (e.textContent||'').trim()}))"
                )
                seen = set()
                for r in raw:
                    href = (r.get("href") or "").strip()
                    if not href or href in seen:
                        continue
                    seen.add(href)
                    path = urlparse(href).path
                    if "/article/" in path:
                        text = (r.get("text") or "").strip()
                        title = text or path.split("/")[-1].replace("-", " ").title()
                        links.append({"href": href, "title": title})
                    if len(links) >= self.max_articles:
                        break
            except Exception:
                pass

        return links

    def scrape_website(self) -> dict[str, str]:
        Path(Config.DATA_DIR).mkdir(parents=True, exist_ok=True)

        results = []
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
                page.set_default_timeout(8000)
                page.goto(self.url, wait_until="domcontentloaded", timeout=45000)
                self._dismiss_banners(page)
                page.wait_for_timeout(700)

                links = self._collect_links_resilient(page)
                if not links:
                    debug_dir = Path(Config.DATA_DIR) / "debug"
                    debug_dir.mkdir(parents=True, exist_ok=True)
                    html_path = debug_dir / "maritime_exec_piracy_listing.html"
                    with open(html_path, "w", encoding="utf-8") as f:
                        f.write(page.content())
                    self.logger.warning(f"No article links found. Saved HTML to: {html_path}")
                    return {"count_emitted": 0}

                for item in links:
                    href = item["href"]
                    title = item["title"]

                    ap = context.new_page()
                    try:
                        ap.set_default_timeout(8000)
                        ap.goto(href, wait_until="domcontentloaded", timeout=45000)
                        self._dismiss_banners(ap)
                        ap.wait_for_timeout(500)

                        # --- meta + ld-json helpers ----------------------------------------
                        def _meta(prop=None, name=None):
                            try:
                                if prop:
                                    return ap.locator(f"meta[property='{prop}']").first.get_attribute("content") or ""
                                if name:
                                    return ap.locator(f"meta[name='{name}']").first.get_attribute("content") or ""
                            except Exception:
                                pass
                            return ""

                        def _from_ldjson():
                            try:
                                blobs = ap.locator("script[type='application/ld+json']").all_text_contents()
                                for blob in blobs:
                                    try:
                                        obj = json.loads(blob)
                                    except Exception:
                                        continue
                                    cand = obj[0] if isinstance(obj, list) and obj else obj
                                    if isinstance(cand, dict):
                                        dp = cand.get("datePublished") or cand.get("dateCreated")
                                        if dp:
                                            return str(dp)
                            except Exception:
                                pass
                            return ""

                        # --- title -----------------------------------------------------------
                        title_meta = _meta(prop="og:title")
                        if title_meta:
                            title = title_meta
                        else:
                            try:
                                h1t = ap.locator("h1").first.inner_text().strip()
                                if h1t:
                                    title = h1t
                            except Exception:
                                pass
                        title = normalize_text(title)

                        # --- date (meta → json-ld → header text) ----------------------------
                        raw_date = (
                            _meta(prop="article:published_time")
                            or _meta(name="pubdate")
                            or _from_ldjson()
                        )
                        date_iso = parse_iso_date_from_text(raw_date) if raw_date else None

                        # --- summary (prefer meta) -------------------------------------------
                        summary = (
                            _meta(prop="og:description")
                            or _meta(name="description")
                        )
                        summary = normalize_text(summary)

                        # --- body text (robust containers) ----------------------------------
                        body_text = ""
                        for sel in [
                            "[itemprop='articleBody']",
                            ".field--name-body",
                            ".article-body",
                            "article .content",
                            ".node-article",
                            "article"
                        ]:
                            try:
                                container = ap.locator(sel).first
                                paras = container.locator("p").all()
                                chunks = []
                                for pnode in paras:
                                    t = (pnode.inner_text() or "").strip()
                                    if t:
                                        chunks.append(_clean_ws(t))
                                if chunks:
                                    body_text = "\n\n".join(chunks)
                                    break
                            except Exception:
                                continue

                        # --- clean boilerplate + header date --------------------------------
                        if body_text:
                            lines = [ln for ln in body_text.splitlines() if ln.strip()]

                            # Try header date from first couple lines
                            header_iso = None
                            for head in lines[:2]:
                                header_iso = parse_mar_ex_header_date(head)
                                if header_iso:
                                    if not date_iso:
                                        date_iso = header_iso
                                    break

                            # strip "PUBLISHED ... MARITIME EXECUTIVE" lines (NBSP-proof)
                            cleaned = []
                            for ln in lines:
                                up = _clean_ws(ln).upper()
                                if up.startswith("PUBLISHED ") and "MARITIME EXECUTIVE" in up:
                                    continue
                                cleaned.append(ln)
                            body_text = "\n\n".join(cleaned)

                        body_text = normalize_text(body_text)

                        # If no summary, use first paragraph
                        if not summary and body_text:
                            first = body_text.split("\n\n", 1)[0]
                            summary = first[:400]

                        # Fallback debug dump
                        if not body_text and not summary:
                            debug_dir = Path(Config.DATA_DIR) / "debug"
                            debug_dir.mkdir(parents=True, exist_ok=True)
                            dbg = debug_dir / f"article_debug_{make_safe_slug_from_url(href)}.html"
                            with open(dbg, "w", encoding="utf-8") as f:
                                f.write(ap.content())
                            self.logger.warning(f"Empty article extract. Saved debug HTML -> {dbg}")

                        # save text file
                        slug = make_safe_slug_from_url(href)
                        txt_path = self._write_txt(slug, body_text or summary or title)

                        data = self.parse_content({
                            "href": href,
                            "title": title,
                            "source": "MARITIME_EXEC_PIRACY_NEWS",
                            "timestamp": datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S"),
                            "published_date": date_iso,
                            "url": self.url,
                            "scraped_at": datetime.now(timezone.utc).isoformat(),
                            "summary": summary,
                            "text": body_text,
                            "lat": None,
                            "lon": None,
                            "txt_path": txt_path,
                        })

                        site_json = json.dumps(data, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
                        self.hash_scraped_data(site_json)

                        if self.is_new_hash():
                            self.save_scraped_data(data, slug)
                            self.logger.info("Publishing site data to rmq")
                            self.publish_site_data(data)
                            emitted += 1
                            results.append(data)
                        else:
                            self.logger.info("Article unchanged (hash match) — skipping publish")

                    finally:
                        ap.close()

            finally:
                context.close()
                browser.close()

        self.save_hash_data()
        self.logger.info("Publishing new hash to rmq")
        self.publish_updated_hash()

        return {"count_emitted": emitted, "items": len(results)}

    def parse_content(self, data: dict) -> dict:
        return data

# -----------------------------------------------------------------------------
# Local test runner (won't hit RMQ)
# -----------------------------------------------------------------------------
if __name__ == "__main__":
    import logging
    logging.basicConfig(level=logging.INFO)

    class NullPublisher:
        def publish(self, *_args, **_kwargs): pass
        def connect(self): pass
        @property
        def connection(self):
            class _C:
                def process_data_events(self): pass
            return _C()

    s = Scraper_MarEx_Piracy(max_articles=2)
    s.publisher = NullPublisher()
    print(s.scrape_website())
