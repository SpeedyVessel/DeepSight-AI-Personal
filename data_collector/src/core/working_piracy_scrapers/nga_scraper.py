import json, fiona, tempfile
import geopandas as gpd
from typing import Any
from pathlib import Path
from datetime import datetime, timezone
from playwright.sync_api import sync_playwright, Playwright
from ..base_scraper import BaseScraper
from ..mappings.convert_nga_to_schema import convert_nga_to_schema
import hashlib

"""
This scraper downloads ASAM (Anti-Shipping Activity Messages) geospatial files, loads, and then normalizes all the data.
It returns a list of dictionaries. Each dictionary is one piracy incident. We've left the output in
data_collector/src/core/unfinished_piracy_scrapers/gdb.json if you want to check it out.

Since the keys in the output are already formatted to match the database schema, the parser only needs to provide a few missing keys.

It is currently set up to hash the entire list to see if any changes have been made or new incidents added. As of April 12, 2026, it is not set up to hash each incident.
"""

class ScraperPiracyNGA(BaseScraper):
    def __init__(self, publisher):
        super().__init__("https://msi.nga.mil/Piracy", publisher)
        self.grid = "NGA_PIRACY_GLOBAL"

    # opens Chromium browser to home url specified by the calling function
    def start_browser(self, p, home_url):
        browser = p.chromium.launch()
        context = browser.new_context(accept_downloads=True)
        page = context.new_page()
        page.goto(home_url)
        return browser, context, page

    # extracts data from downloaded ASAM files
    # AI made this cleaner/less error-prone
    def load_gdb(self, gdb_path: str, layer: str = None) -> gpd.GeoDataFrame:
        if not layer:
            layers = fiona.listlayers(gdb_path)
            self.logger.info(f"Available layers: {layers}")
            layer = layers[0]

        gdf = gpd.read_file(gdb_path, layer=layer)

        return gdf

    # normalizes data extracted from load_gdb
    def normalize_gdf(self, gdf: gpd.GeoDataFrame):
        # Standardize coordinate system
        gdf = gdf.to_crs(epsg=4326)

        # Convert datetime columns to strings
        for col in gdf.columns:
            if gdf[col].dtype.kind == "M":  # datetime64
                gdf[col] = gdf[col].astype(str)

        # Build JSON-safe structure
        features = []
        for _, row in gdf.iterrows():
            feature = row.drop(labels="geometry").to_dict()
            geometry = row.geometry.__geo_interface__

            features.append({
                "properties": feature,
                "geometry": geometry
            })

        return features

    #hashes entire list of data
    def on_batch_hash(self, items):
        full_json = json.dumps(items, sort_keys=True)
        self.hash_scraped_data(full_json)
        self.publish_updated_hash()
        self.save_hash_data()

    def scrape_website(self) -> list[dict[str, Any]]:
        with sync_playwright() as p:
            browser, context, page = self.start_browser(p, "https://msi.nga.mil/Piracy")
            with tempfile.TemporaryDirectory() as tmpdir:
                with page.expect_download() as download_info:
                    page.click("a.btn-asam:nth-child(3)")

                download = download_info.value
                geo_path = Path(tmpdir) / download.suggested_filename
                download.save_as(geo_path)

                self.logger.info(f"GDB downloaded to {geo_path}")

                gdb_gdf = self.load_gdb(geo_path)
                gdb_features = self.normalize_gdf(gdb_gdf)

            browser.close()

        return gdb_features

    def parse_content(self, data: dict) -> None:
        """Processes scraped piracy data: hashes, checks for changes, publishes.
        The raw_text field is what Mistral will later parse into structured fields.
        Keep raw_text intact, adding metadata as needed.
        """

        raw_description = data["properties"].get("description")

        # Skip records with no usable description (NaN, None, non-string).
        # A float/NaN description means the source had no incident text — not worth embedding.
        if not isinstance(raw_description, str) or not raw_description.strip():
            self.logger.warning(
                f"Skipping incident — description is not a valid string: "
                f"{repr(raw_description)} | Available property keys: {list(data['properties'].keys())}"
            )
            return None

        normalized = convert_nga_to_schema(data)
        # TODO: is_new_hash() bypass — hash check operates on the batch-level object hash, not per-incident.
        # Per-incident dedup should be done in the DB against hash_id. Re-add once hash logic is reworked.
        normalized["source_id"] = self.get_stored_hash()
        normalized["hash_id"] = hashlib.sha256(raw_description.encode()).hexdigest()

        lng = data["geometry"]["coordinates"][0]
        lat = data["geometry"]["coordinates"][1]
        piracy_grid = self.latlng_to_mgrs(lat, lng)

        publish_data = {}
        publish_data['grid'] = piracy_grid
        publish_data['url'] = self.url
        publish_data['timestamp'] = datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')
        publish_data['mapped_data'] = normalized
        publish_data['description'] = raw_description
        # TODO: source_id lives in both mapped_data and top-level. Downstream handlers
        # expect it at the top level; DB insertion uses it from mapped_data. Consolidate later.
        publish_data['source_id'] = normalized['source_id']

        self.logger.info(
            f"Publishing piracy incident | MGRS: {piracy_grid} | "
            f"Description: {raw_description[:120]}{'...' if len(raw_description) > 120 else ''}"
        )

        # Publish raw piracy data to data_processor
        self.publish_site_data_threat(publish_data)
        self.save_scraped_data(publish_data, "piracy_report")

        return publish_data
