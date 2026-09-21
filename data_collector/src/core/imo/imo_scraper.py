import requests
from bs4 import BeautifulSoup
from typing import Any
from datetime import datetime, timezone
import json
import re
from io import BytesIO
import pandas as pd
try:
    import camelot
except ImportError:
    camelot = None
import tempfile
from pathlib import Path
from base_scraper import BaseScraper

# IMO provides monthly reports, in PDF form, in browser
# TODO: test pdf parsing and table extraction with camelot, and text extraction with PyPDF2
#scraper for IMO website
class IMOScraper(BaseScraper):

    def __init__(self, publisher):
        super().__init__(
            url="https://www.imo.org/en/ourwork/security/pages/piracy-reports-default.aspx",
            publisher=publisher
        )

        self.base_url = "https://www.imo.org"

    def scrape_website(self) -> dict[str, Any]:

        headers = {
            'User-Agent': (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 "
                "(KHTML, like Gecko) Chrome/140.0 Safari/537.36"
            )
        }
        response = requests.get(self.url, headers=headers, timeout=30)

        response.raise_for_status()

        soup = BeautifulSoup(
            response.text,
            "html.parser"
        )

        reports = []

        # Find every PDF link on the page
        for link in soup.find_all("a", href=True):

            href = link["href"].strip()

            if ".pdf" not in href.lower():
                continue

            # Convert URL: relative to absolute
            if href.startswith("/"):
                pdf_url = self.base_url + href

            elif href.startswith("http"):
                pdf_url = href

            else:
                continue

            name = link.get_text(
                " ",
                strip=True
            )

            reports.append({
                "url": pdf_url,
                "name": name
            })

        if not reports:
            self.logger.error(
                "No IMO PDF reports found"
            )

            return {
                "source": "IMO",
                "error": "No PDF reports found"
            }

        # IMO page should list newest reports first
        latest_report = reports[0]

        self.logger.info(
            f"Found {len(reports)} IMO reports"
        )

        self.logger.info(
            f"Latest report: {latest_report['name']}"
        )

        return {
            "source": "IMO",
            "scraped_at": datetime.now(
                timezone.utc
            ).isoformat(),

            "latest_report": latest_report,

            # Keep all reports available for future historical analysis.
            "reports": reports
        }

    def parse_content(self, data: dict) -> str:
        latest_report = data.get("latest_report")
        
        if not latest_report:
            self.logger.error(
                "No IMO report found"
            )

            return json.dumps({
                "error": "No report"
            })

        pdf_url = latest_report["url"]

        headers = {
            "Referer": self.url,
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 "
                "(KHTML, like Gecko) Chrome/140.0 Safari/537.36"
            )
        }

        try:
            # Download
            self.logger.info(
                f"Downloading IMO PDF: {pdf_url}"
            )

            response = requests.get(
                pdf_url,
                headers=headers,
                timeout=60
            )

            response.raise_for_status()
            if not response.content.startswith(b"%PDF"):
                raise ValueError(
                    "IMO URL did not return a PDF"
                )

            #save temporary pdf
            with tempfile.NamedTemporaryFile(
                suffix=".pdf",
                delete=False
            ) as tmp_pdf:
                tmp_pdf.write(response.content)
                pdf_path = Path(tmp_pdf.name)
            self.logger.info(
                f"Saved temporary PDF: {pdf_path}")

            #parse tables from pdf using camelot
            incidents = self.parse_incidents(pdf_path)
            self.logger.info(
                f"Parsed {len(incidents)} incidents from IMO PDF")

            #hash
            self.hash_scraped_data(
                response.content
            )

            if self.is_new_hash():
                self.logger.info(
                    "New IMO report detected"
                )
                self.publish_site_data({
                    "source": "IMO",

                    "report_name":
                        latest_report["name"],

                    "pdf_url":
                        pdf_url,

                    "scraped_at":
                        data["scraped_at"],

                    "incidents":
                        incidents,

                    "incident_count":
                        len(incidents)
                })
            else:
                self.logger.info(
                    "No new IMO report - hash matches"
                )
            return json.dumps({
                "source": "IMO",

                "report_name":
                    latest_report["name"],

                "pdf_url":
                    pdf_url,

                "incident_count":
                    len(incidents),

                "incidents":
                    incidents
            })
        except Exception as e:
            self.logger.error(
                f"Failed to process IMO PDF: {e}"
            )
            return json.dumps({
                "error": str(e)
            })

    def parse_incidents(self, pdf_path: str) -> list[dict]:
            if camelot is None:
                raise ImportError(
                    "Camelot is required to parse IMO PDF tables. "
                    "Install it with 'pip install camelot-py'."
                )

            self.logger.info(
                "Extracting tables from IMO PDF using Camelot"
            )
            tables = camelot.read_pdf(pdf_path, pages='all', flavor='stream')

            self.logger.info(
                f"Camelot found {tables.n} tables."
            )
            if tables.n == 0:
                raise ValueError("No tables found in PDF")

            #combine all tables into a single DataFrame
            tables_dfs = []

            for i, table in enumerate(tables):
                df = table.df
                self.logger.info(
                    f"Table {i} has {df.shape[0]} rows and {df.shape[1]} columns."
                )
                tables_dfs.append(df)
            combined_df = pd.concat(tables_dfs, ignore_index=True)
            #remove empty rows
            combined_df = combined_df[~combined_df.isna().all(axis=1)]
            #remove repeated headers
            combined_df = combined_df[~combined_df.iloc[:, 0].astype(str).str.contains(r"N°|Incident No", na=False)]

            #column handling
            expected_columns = [
                "Incident No",
                "Ship Name",
                "Date/Time",
                "Position",
                "Details",
                "Consequences",
                "Action by Crew",
                "Reported",
                "Reporting Authority",
                "Coastal State Action"
            ]

            num_cols = combined_df.shape[1]
            if num_cols < len(expected_columns):
                for i in range(num_cols - len(expected_columns)):
                    expected_columns.append(f"Extra Column {i+1}")
            elif num_cols > len(expected_columns):
                expected_columns = expected_columns[:num_cols]

            combined_df.columns = expected_columns

            combined_df = combined_df[combined_df.iloc[:, 0].astype(str).str.contains("N°", na=False)]

            #clean whitespace
            for col in combined_df.columns:
                combined_df[col] = combined_df[col].astype(str).str.strip()

            #parse ship names
            ship_split = combined_df[ship_col].astype(str).str.split("\n", expand=True)
            combined_df["Ship Name"] = ship_split.str[0].fillna("")
            combined_df["Ship Type"] = (
                ship_split.str[1].fillna("")
                if ship_split.str.len().max() > 1
                else ""
            )
            combined_df["Flag"] = (
                ship_split.str[2].fillna("")
                if ship_split.str.len().max() > 2
                else ""
            )
            combined_df["Gross Tonnage"] = (
                ship_split.str[3].fillna("")
                if ship_split.str.len().max() > 3
                else ""
            )
            #Parse Date/Time
            if "Date/Time" in combined_df.columns:
                date_parts = combined_df["Date/Time"].astype(str).str.split("\n")
                combined_df["Date"] = date_parts.str[0].fillna("")
                combined_df["Time"] = (
                    date_parts.str[1].fillna("")
                    if date_parts.str.len().max() > 1
                    else ""
                )
            #Parse Position
            if "Position" in combined_df.columns:
                pos_parts = combined_df["Position"].astype(str).str.split("\n")
                combined_df["Region"] = pos_parts.str[0].fillna("")
                combined_df["Nearby Landmark"] = (
                    pos_parts.str[1].fillna("")
                    if pos_parts.str.len().max() > 1
                    else ""
                )
                combined_df["Country"] = (
                    pos_parts.str[2].fillna("")
                    if pos_parts.str.len().max() > 2
                    else ""
                )
                combined_df["Latitude"] = (
                    pos_parts.str[3].fillna("")
                    if pos_parts.str.len().max() > 3
                    else ""
                )
                combined_df["Longitude"] = (
                    pos_parts.str[4].fillna("")
                    if pos_parts.str.len().max() > 4
                    else ""
                )

            #return the records
            combined_df = combined_df.fillna("")

            records = combined_df.to_dict(orient="records")
            return records
    


            # Extract text
    
            pdf_file = BytesIO(response.content)
            pdf_reader = PyPDF2.PdfReader(pdf_file)
            full_text = ""

            for page_num, page in range(len(pdf_reader.pages)):
                page = pdf_reader.pages[page_num]
                text = page.extract_text()
                if text:
                    full_text += text + "\n\n"


            self.logger.info(
                f"Extracted {len(full_text)} "
                f"characters from IMO PDF"
            )

            # Hash raw extracted content    
            # ->Move to before parsing tables, we dont need to parse our tables if the hash matches, 
            # we can just return the previous data.

            self.hash_scraped_data(response.content)
            if self.is_new_hash():
                self.logger.info(
                    "New IMO report detected"
                )

                # Publish raw report

                self.publish_site_data({
                    "source": "IMO",
                    "report_name":
                        latest_report["name"],

                    "pdf_url":
                        pdf_url,

                    "scraped_at":
                        data["scraped_at"],

                    "full_text":
                        full_text,

                    "text_length":
                        len(full_text)
                })    

                self.publish_updated_hash()    

            else:

                self.logger.info(
                    "No new IMO report - hash matches"
                )

            return json.dumps({

                "source": "IMO",

                "report_name":
                    latest_report["name"],

                "pdf_url":
                    pdf_url,

                "text_length":
                    len(full_text),

                "preview":
                    full_text[:500]
            })

