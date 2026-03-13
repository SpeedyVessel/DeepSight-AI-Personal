import json, fiona, tempfile
import geopandas as gpd
from typing import Any
from pathlib import Path
from datetime import datetime, timezone
from playwright.sync_api import sync_playwright, Playwright
from ..base_scraper import BaseScraper
from ..mappings.convert_nga_to_schema import convert_nga_to_schema
import hashlib

class Scraper_piracy(BaseScraper):
    def __init__(self, publisher):
        super().__init__("https://msi.nga.mil/Piracy", publisher)

    # opens Chromium browser to home url specified by the calling function
    # might change to a different browser later if it works better than Chromium
    def start_browser(self, p, home_url):
        browser = p.chromium.launch()
        context = browser.new_context(accept_downloads=True)
        page = context.new_page()
        page.goto(home_url)
        return browser, context, page

    # load_gdb, and normalize_gdf are methods Geodatabase scraper needs

    # get data from File GeoDatabase
    # AI made this cleaner/less error-prone for me
    def load_gdb(self, gdb_path: str, layer: str = None) -> gpd.GeoDataFrame:
        if not layer:
            layers = fiona.listlayers(gdb_path)
            self.logger.info(f"Available layers: {layers}")
            layer = layers[0]

        gdf = gpd.read_file(gdb_path, layer=layer)

        return gdf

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

    def parse_content(self, data: dict) -> None: # CHAT: This method is only called for it's hashing/publishing features, so no return type needed
        """Processes scraped piracy data: hashes, checks for changes, publishes.
        The raw_text field is what Mistral will later parse into structured fields.
        Keep raw_text intact, adding metadata as needed.
        """

        # Hash the raw content for change detection (same as weather/wave)
        json_data = json.dumps(data, sort_keys=True)  # CHAT: Always sorts keys so the same data doesn't return a different hash depending on key order
        self.hash_scraped_data(json_data)
        self.publish_updated_hash()
        self.save_hash_data()

        if self.is_new_hash():
            normalized = convert_nga_to_schema(data)

            normalized["source_id"] = self.get_stored_hash()
            hash_description = hashlib.sha256(data["properties"]["description"])
            normalized["hash_id"] = hash_description.hexdigest()

            publish_data = []
            publish_data['grid'] = self.grid
            publish_data['url'] = self.url #idk if we need this
            publish_data['timestamp'] = datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')
            publish_data['parsed_data'] = normalized
            publish_data['description'] = data["properties"]["description"]

            # Publish raw piracy data to data_processor
            self.publish_site_data_threat(publish_data)
            self.save_scraped_data(publish_data, "piracy_report")

            return publish_data
        return
