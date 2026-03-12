import json, fiona, tempfile
import geopandas as gpd
from typing import Any
from pathlib import Path
from datetime import datetime, timezone
from playwright.sync_api import sync_playwright, Playwright
from ..base_scraper import BaseScraper
from ..mappings.convert_nga_to_schema import convert_nga_to_schema

class Scraper_piracy(BaseScraper):
    def __init__(self, publisher):
        super().__init__("https://msi.nga.mil/Piracy", publisher)
        self.grid = "GLOBAL_PIRACY"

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

    #hashes entire block of data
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

    def parse_content(self, data: dict) -> None: # CHAT: This method is only called for it's hashing/publishing features, so no return type needed
        """Processes scraped piracy data: hashes, checks for changes, publishes.
        The raw_text field is what Mistral will later parse into structured fields.
        Keep raw_text intact, adding metadata as needed.
        """

        if self.is_new_hash():
            normalized = convert_nga_to_schema(data)

            raw_text = (f"Incident Date: {normalized.get('incident_date', 'Unknown')}\n"
                      f"Report Date: {normalized.get('report_date', 'Unknown')}\n"
                      f"Location: Latitude {normalized.get('latitude')}, Longitude {normalized.get('longitude')}\n"
                      f"Nav Area: {normalized.get('nav_area', 'Unknown')}\n"
                      f"Vessel Name: {normalized.get('vessel_name', 'Unknown')}\n"
                      f"Vessel Type: {normalized.get('vessel_type', 'Unknown')}\n"
                      f"Attack Type: {normalized.get('attack_type', 'Unknown')}\n"
                      f"Deaths: {normalized.get('deaths', 0)}\n"
                      f"Description: {normalized.get('description', '')}")

            message = {
                'raw_text': raw_text,
                'grid': self.grid,
                'url': self.url,
                'source_name': 'NGA',
                'timestamp': datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')
            }

            # Publish raw piracy data to data_processor
            self.publish_site_data(message)
            self.save_scraped_data(normalized, "piracy_report")

            return normalized
        return
