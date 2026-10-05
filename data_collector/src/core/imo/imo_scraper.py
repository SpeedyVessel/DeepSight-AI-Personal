import json
import re
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import camelot
import requests
from bs4 import BeautifulSoup

from ..base_scraper import BaseScraper


class IMOScraper(BaseScraper):

    COLUMN_NAMES = [
        "incident_number",
        "ship_information",
        "date_time",
        "position",
        "incident_details",
        "consequences",
        "crew_action",
        "coastal_authority_report",
        "reporting_state_or_organization",
        "coastal_state_action",
    ]

    def __init__(self, publisher):
        super().__init__(
            url=(
                "https://www.imo.org/en/ourwork/security/"
                "pages/piracy-reports-default.aspx"
            ),
            publisher=publisher,
        )

        self.base_url = "https://www.imo.org"

    # ==================================================================
    # WEBSITE SCRAPING
    # ==================================================================

    def scrape_website(self) -> dict[str, Any]:

        headers = {
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 "
                "(KHTML, like Gecko) Chrome/140.0 Safari/537.36"
            )
        }

        response = requests.get(
            self.url,
            headers=headers,
            timeout=30,
        )

        response.raise_for_status()

        soup = BeautifulSoup(
            response.text,
            "html.parser",
        )

        reports = []

        for link in soup.find_all("a", href=True):

            href = link["href"].strip()

            if ".pdf" not in href.lower():
                continue

            if href.startswith("/"):
                pdf_url = self.base_url + href

            elif href.startswith("http"):
                pdf_url = href

            else:
                continue

            name = link.get_text(
                " ",
                strip=True,
            )

            reports.append({
                "url": pdf_url,
                "name": name,
            })

        if not reports:

            self.logger.error(
                "No IMO PDF reports found"
            )

            return {
                "source": "IMO",
                "error": "No PDF reports found",
            }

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
            "reports": reports,
        }

    # ==================================================================
    # DOWNLOAD + PARSE
    # ==================================================================

    def parse_content(self, data: dict) -> str:

        latest_report = data.get(
            "latest_report"
        )

        if not latest_report:

            self.logger.error(
                "No IMO report found"
            )

            return json.dumps({
                "error": "No report",
            })

        pdf_url = latest_report["url"]

        headers = {
            "Referer": self.url,
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 "
                "(KHTML, like Gecko) Chrome/140.0 Safari/537.36"
            ),
        }

        try:

            self.logger.info(
                f"Downloading IMO PDF: {pdf_url}"
            )

            response = requests.get(
                pdf_url,
                headers=headers,
                timeout=60,
            )

            response.raise_for_status()

            if not response.content.startswith(b"%PDF"):

                raise ValueError(
                    "IMO URL did not return a PDF"
                )

            with tempfile.NamedTemporaryFile(
                suffix=".pdf",
                delete=False,
            ) as tmp_pdf:

                tmp_pdf.write(
                    response.content
                )

                pdf_path = Path(
                    tmp_pdf.name
                )

            self.logger.info(
                f"Saved temporary PDF: {pdf_path}"
            )

            incidents = self.parse_incidents(
                pdf_path
            )

            self.logger.info(
                f"Parsed {len(incidents)} incidents "
                "from IMO PDF"
            )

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
                        len(incidents),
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
                    incidents,
            })

        except Exception as e:

            self.logger.error(
                f"Failed to process IMO PDF: {e}"
            )

            return json.dumps({
                "error": str(e),
            })

    # ==================================================================
    # MAIN PDF PARSER
    # ==================================================================

    def parse_incidents(
        self,
        pdf_path: str | Path,
    ) -> list[dict]:
        """
        Parse piracy incidents from an IMO monthly piracy report.

        The IMO PDF contains tables whose cells may be flattened by
        Camelot, for example:

            Golden ArsenalBulk carrierSaint Vincent and the Grenadines170259493212

        This parser reconstructs the individual fields using the known
        structure of the IMO table.

        Expected output per incident:

            - incident_number
            - ship_information
            - date_time
            - position
            - incident_details
            - consequences
            - crew_action
            - coastal_authority_report
            - reporting_state_or_organization
            - coastal_state_action
            - incident_type
            - waters
            - ship_name
            - ship_type
            - flag
            - gross_tonnage
            - imo_number
            - date
            - time
            - coordinates
            - latitude
            - longitude
        """

        pdf_path = Path(pdf_path)

        if not pdf_path.exists():
            raise FileNotFoundError(
                f"PDF not found: {pdf_path}"
            )

        # ==============================================================
        # 1. Extract tables with Camelot
        # ==============================================================

        tables = camelot.read_pdf(
            str(pdf_path),
            pages="all",
            flavor="stream",
            strip_text="\n",
        )

        self.logger.info(
            f"Camelot extracted {len(tables)} tables"
        )

        incidents = []

        current_incident_type = None
        current_waters = None

        # ==============================================================
        # 2. Process every Camelot table
        # ==============================================================

        for table_index, table in enumerate(tables):

            df = table.df

            if df.empty:
                continue

            self.logger.debug(
                f"Processing Camelot table {table_index}: "
                f"{df.shape[0]} rows x {df.shape[1]} columns"
            )

            # ----------------------------------------------------------
            # Normalize every cell
            # ----------------------------------------------------------

            df = df.map(
                lambda x: self.clean_pdf_text(x)
            )

            # ----------------------------------------------------------
            # Detect section information from the table itself.
            #
            # IMO reports normally contain sections such as:
            #
            #   Piracy and armed robbery against ships
            #
            # followed by categories like:
            #
            #   Committed
            #   Attempted
            #
            # and geographical/waters categories.
            #
            # We inspect every cell instead of assuming a particular
            # row number.
            # ----------------------------------------------------------

            for row_index in range(len(df)):

                row_values = [
                    str(value).strip()
                    for value in df.iloc[row_index].tolist()
                ]

                row_text = " ".join(
                    value
                    for value in row_values
                    if value
                )

                row_lower = row_text.lower()

                # ------------------------------------------------------
                # Detect incident type
                # ------------------------------------------------------

                if (
                    "attempted" in row_lower
                    and len(row_text) < 150
                ):
                    current_incident_type = "attempted"

                elif (
                    "committed" in row_lower
                    and len(row_text) < 150
                ):
                    current_incident_type = "committed"

                # ------------------------------------------------------
                # Detect waters.
                #
                # Keep this deliberately conservative. We don't want
                # words inside the actual incident description to change
                # the waters classification.
                # ------------------------------------------------------

                if len(row_text) < 150:

                    if (
                        "international waters"
                        in row_lower
                    ):
                        current_waters = (
                            "international_waters"
                        )

                    elif (
                        "territorial waters"
                        in row_lower
                    ):
                        current_waters = (
                            "territorial_waters"
                        )

                    elif (
                        "port area"
                        in row_lower
                    ):
                        current_waters = (
                            "port_area"
                        )

            # ==========================================================
            # 3. Locate actual incident rows
            # ==========================================================

            for row_index in range(len(df)):

                row = df.iloc[row_index].tolist()

                # Need at least the expected 9 columns.
                if len(row) < 9:
                    continue

                row = [
                    self.clean_pdf_text(
                        value
                    )
                    for value in row
                ]

                # ------------------------------------------------------
                # Skip table headers.
                # ------------------------------------------------------

                first_cell = row[0].strip().lower()

                if (
                    first_cell in {
                        "",
                        "n°",
                        "nº",
                        "no.",
                        "no",
                        "n",
                    }
                ):
                    continue

                # ------------------------------------------------------
                # Incident number must look numeric.
                #
                # This prevents title/header rows from being parsed as
                # incidents.
                # ------------------------------------------------------

                incident_number_match = re.match(
                    r"^\s*(\d+)\s*$",
                    row[0],
                )

                if not incident_number_match:
                    continue

                incident_number = (
                    incident_number_match.group(1)
                )

                # ======================================================
                # 4. Extract raw columns
                # ======================================================

                ship_information = row[1]
                date_time = row[2]
                position = row[3]
                incident_details = row[4]
                consequences = row[5]
                crew_action = row[6]
                coastal_authority_report = row[7]
                reporting_state = row[8]

                # ------------------------------------------------------
                # Some IMO PDFs have a tenth column for:
                #
                #   Coastal State Action Taken
                #
                # Camelot may expose it separately.
                # ------------------------------------------------------

                coastal_state_action = ""

                if len(row) >= 10:
                    coastal_state_action = row[9]

                # ------------------------------------------------------
                # Skip rows that aren't actually incidents.
                # ------------------------------------------------------

                if not ship_information:
                    continue

                if not date_time:
                    continue

                if not position:
                    continue

                # ======================================================
                # 5. Parse ship information
                # ======================================================

                ship_data = self.parse_ship_information(
                    ship_information
                )

                # ======================================================
                # 6. Parse date/time
                # ======================================================

                date_time_data = (
                    self.parse_date_time(
                        date_time
                    )
                )

                # ======================================================
                # 7. Parse coordinates
                # ======================================================

                coordinates = (
                    self.extract_coordinates(
                        position
                    )
                )

                latitude = None
                longitude = None

                if coordinates["latitude"]:
                    latitude = (
                        self.coordinate_to_decimal(
                            coordinates["latitude"]
                        )
                    )

                if coordinates["longitude"]:
                    longitude = (
                        self.coordinate_to_decimal(
                            coordinates["longitude"]
                        )
                    )

                # ======================================================
                # 8. Build incident
                # ======================================================

                incident = {
                    "incident_number": incident_number,

                    "ship_information":
                        ship_information,

                    "date_time":
                        date_time,

                    "position":
                        position,

                    "incident_details":
                        incident_details,

                    "consequences":
                        consequences,

                    "crew_action":
                        crew_action,

                    "coastal_authority_report":
                        coastal_authority_report,

                    "reporting_state_or_organization":
                        reporting_state,

                    "coastal_state_action":
                        coastal_state_action,

                    "incident_type":
                        current_incident_type,

                    "waters":
                        current_waters,

                    "ship_name":
                        ship_data["ship_name"],

                    "ship_type":
                        ship_data["ship_type"],

                    "flag":
                        ship_data["flag"],

                    "gross_tonnage":
                        ship_data["gross_tonnage"],

                    "imo_number":
                        ship_data["imo_number"],

                    "date":
                        date_time_data["date"],

                    "time":
                        date_time_data["time"],

                    "coordinates":
                        coordinates,

                    "latitude":
                        latitude,

                    "longitude":
                        longitude,
                }

                incidents.append(
                    incident
                )

        # ==============================================================
        # 9. Deduplicate incidents
        #
        # Camelot can occasionally return the same row more than once
        # when a table spans pages.
        # ==============================================================

        unique_incidents = []

        seen = set()

        for incident in incidents:

            key = (
                incident["date"],
                incident["time"],
                incident["ship_name"],
                incident["imo_number"],
                incident["latitude"],
                incident["longitude"],
            )

            if key in seen:
                continue

            seen.add(key)

            unique_incidents.append(
                incident
            )

        self.logger.info(
            f"Parsed {len(unique_incidents)} incidents"
        )

        return unique_incidents


    # ==================================================================
    # PDF TEXT CLEANING
    # ==================================================================

    @staticmethod
    def clean_pdf_text(
        value: Any,
    ) -> str:

        """
        Normalize text extracted from the IMO PDF.

        Camelot/PDF extraction commonly introduces:

            ░
            non-breaking spaces
            excessive whitespace
            line breaks
        """

        if value is None:
            return ""

        value = str(value)

        # PDF's broken degree symbol.
        value = value.replace(
            "\u2591",
            "°",
        )

        value = value.replace(
            "░",
            "°",
        )

        value = value.replace(
            "º",
            "°",
        )

        # Non-breaking space.
        value = value.replace(
            "\xa0",
            " ",
        )

        # Normalize line breaks.
        value = value.replace(
            "\r",
            " ",
        )

        value = value.replace(
            "\n",
            " ",
        )

        # Collapse whitespace.
        value = re.sub(
            r"\s+",
            " ",
            value,
        )

        return value.strip()


    # ==================================================================
    # SHIP INFORMATION
    # ==================================================================

        # ==================================================================
    # SHIP INFORMATION
    # ==================================================================

    @staticmethod
    def parse_ship_information(
        value: str,
    ) -> dict:
        """
        Parse the flattened IMO ship-information column without relying
        on a hardcoded list of ship names or ship types.

        Examples of flattened PDF text:

            Golden ArsenalBulk carrierSaint Vincent and the Grenadines170259493212

            CNC NeptuneContainer shipLiberia6441

            BroomparkGeneral cargo shipPanama1234567890123

        The parser works from the END of the string first because the
        numeric fields have much more predictable structure:

            [ship name][ship type][flag][gross tonnage][IMO number]

        IMO number:
            Normally exactly 7 digits.

        Gross tonnage:
            Numeric value immediately before the IMO number.

        The remaining text is then split into:
            [ship name][ship type][flag]

        Since ship names and ship types are both free-form text, the
        final split between those fields cannot always be determined
        perfectly from flattened PDF text alone. Therefore this method
        attempts several structural strategies and preserves the raw
        value when confidence is low.
        """

        result = {
            "ship_name": None,
            "ship_type": None,
            "flag": None,
            "gross_tonnage": None,
            "imo_number": None,
        }

        if not value:
            return result

        value = IMOScraper.clean_pdf_text(value)

        if not value:
            return result

        # ==============================================================
        # 1. Extract numeric values from the END of the string
        # ==============================================================

        # Remove spaces between numeric fields only conceptually.
        #
        # We do NOT modify the original string because spaces can be
        # useful when determining the text fields.
        #
        # First try to locate a 7-digit IMO number near the end.
        #
        # Example:
        #
        #   "...Saint Vincent and the Grenadines170259493212"
        #
        # The final 7 digits are:
        #
        #   9493212
        #
        # and the number before that is:
        #
        #   17025
        #
        imo_match = re.search(
            r"(?P<tonnage>\d+)?\s*(?P<imo>\d{7})\s*$",
            value,
        )

        if imo_match:

            result["imo_number"] = (
                imo_match.group("imo")
            )

            tonnage = (
                imo_match.group("tonnage")
            )

            if tonnage:
                try:
                    result["gross_tonnage"] = int(
                        tonnage
                    )
                except ValueError:
                    pass

            # Everything before the numeric tail.
            text_part = value[
                :imo_match.start()
            ].strip()

        else:

            # ==========================================================
            # 2. No IMO number
            # ==========================================================
            #
            # The final numeric value is most likely gross tonnage.
            #
            # Example:
            #
            #   "Some ShipContainer vesselLiberia6441"
            #
            # becomes:
            #
            #   text_part = "Some ShipContainer vesselLiberia"
            #   gross_tonnage = 6441
            #

            tonnage_match = re.search(
                r"(?P<tonnage>\d+)\s*$",
                value,
            )

            if tonnage_match:

                tonnage = (
                    tonnage_match.group("tonnage")
                )

                try:
                    result["gross_tonnage"] = int(
                        tonnage
                    )
                except ValueError:
                    pass

                text_part = value[
                    :tonnage_match.start()
                ].strip()

            else:

                # No numeric information at all.
                #
                # Preserve the raw value rather than guessing.
                result["ship_name"] = value

                return result

        # ==============================================================
        # 3. Try to identify the flag
        # ==============================================================
        #
        # The flag is difficult because both the ship name and flag are
        # free-form text.
        #
        # We therefore use a small set of structural clues rather than
        # hardcoding ship names or ship types.
        #
        # First look for common PDF extraction separators.
        # ==============================================================

        flag = None
        ship_and_type = text_part

        # Some Camelot extractions retain multiple spaces where columns
        # originally existed. Try those first.
        parts = [
            part.strip()
            for part in re.split(
                r"\s{2,}",
                text_part,
            )
            if part.strip()
        ]

        if len(parts) >= 3:

            # Typical structure:
            #
            #   ship name | ship type | flag
            #
            # This is the ideal case because the PDF's original spacing
            # survived extraction.
            result["ship_name"] = parts[0]
            result["ship_type"] = parts[1]
            result["flag"] = " ".join(
                parts[2:]
            )

            return result

        # ==============================================================
        # 4. Detect likely country/flag boundary
        # ==============================================================
        #
        # If Camelot flattened everything together, we need another
        # strategy.
        #
        # Rather than maintaining a list of SHIP NAMES, use a list of
        # country names for flags.
        #
        # This is fundamentally different: countries are a finite,
        # standardized domain and are much more stable than ship names.
        #
        # It also means:
        #
        #   CNC Neptune
        #
        # does not need to be hardcoded anywhere.
        # ==============================================================

        countries = [
            "Antigua and Barbuda",
            "Bahamas",
            "Bangladesh",
            "Barbados",
            "Belgium",
            "Belize",
            "Bermuda",
            "Bolivia",
            "Brazil",
            "Brunei",
            "Bulgaria",
            "Cambodia",
            "Cameroon",
            "Canada",
            "Cape Verde",
            "Cayman Islands",
            "Chile",
            "China",
            "Comoros",
            "Croatia",
            "Cuba",
            "Cyprus",
            "Denmark",
            "Dominica",
            "Ecuador",
            "Egypt",
            "Equatorial Guinea",
            "Estonia",
            "Fiji",
            "Finland",
            "France",
            "Georgia",
            "Germany",
            "Ghana",
            "Greece",
            "Honduras",
            "Hong Kong",
            "Iceland",
            "India",
            "Indonesia",
            "Iran",
            "Ireland",
            "Israel",
            "Italy",
            "Jamaica",
            "Japan",
            "Jordan",
            "Kenya",
            "Kiribati",
            "Kuwait",
            "Latvia",
            "Lebanon",
            "Liberia",
            "Libya",
            "Lithuania",
            "Luxembourg",
            "Malaysia",
            "Malta",
            "Marshall Islands",
            "Mauritius",
            "Mexico",
            "Monaco",
            "Mongolia",
            "Montenegro",
            "Morocco",
            "Myanmar",
            "Namibia",
            "Netherlands",
            "New Zealand",
            "Nigeria",
            "Norway",
            "Oman",
            "Pakistan",
            "Palau",
            "Panama",
            "Papua New Guinea",
            "Philippines",
            "Poland",
            "Portugal",
            "Qatar",
            "Romania",
            "Russia",
            "Saint Kitts and Nevis",
            "Saint Vincent and the Grenadines",
            "Saudi Arabia",
            "Singapore",
            "Slovakia",
            "Slovenia",
            "South Africa",
            "South Korea",
            "Spain",
            "Sri Lanka",
            "Sudan",
            "Sweden",
            "Switzerland",
            "Taiwan",
            "Tanzania",
            "Thailand",
            "Togo",
            "Tonga",
            "Trinidad and Tobago",
            "Tunisia",
            "Turkey",
            "Tuvalu",
            "Ukraine",
            "United Arab Emirates",
            "United Kingdom",
            "United States",
            "Uruguay",
            "Vanuatu",
            "Venezuela",
            "Vietnam",
        ]

        # Longest first prevents:
        #
        #   "Saint Vincent and the Grenadines"
        #
        # from being accidentally matched as just "Saint Vincent".
        countries = sorted(
            countries,
            key=len,
            reverse=True,
        )

        flag_match = None

        for country in countries:

            match = re.search(
                re.escape(country),
                text_part,
                re.IGNORECASE,
            )

            if match:
                flag_match = match
                break

        if flag_match:

            result["flag"] = (
                flag_match.group(0)
            )

            ship_and_type = (
                text_part[
                    :flag_match.start()
                ].strip()
            )

        # ==============================================================
        # 5. Split ship name from ship type
        # ==============================================================
        #
        # At this point we have something like:
        #
        #     "CNC NeptuneContainer ship"
        #
        # or:
        #
        #     "Golden ArsenalBulk carrier"
        #
        # We deliberately DO NOT maintain a list of ship names.
        #
        # Instead, inspect the casing transition that commonly occurs
        # when Camelot concatenates PDF cells.
        #
        # Example:
        #
        #     CNC NeptuneContainer ship
        #                ^
        #
        # The transition from lowercase -> uppercase is a useful
        # boundary.
        # ==============================================================

        boundary_matches = list(
            re.finditer(
                r"(?<=[a-z])(?=[A-Z])",
                ship_and_type,
            )
        )

        if boundary_matches:

            # Prefer the LAST lowercase -> uppercase transition.
            #
            # This handles names containing multiple words better than
            # simply taking the first transition.
            boundary = (
                boundary_matches[-1]
            )

            ship_name = (
                ship_and_type[
                    :boundary.start()
                ].strip()
            )

            ship_type = (
                ship_and_type[
                    boundary.start():
                ].strip()
            )

            if ship_name and ship_type:

                result["ship_name"] = ship_name
                result["ship_type"] = ship_type

        # ==============================================================
        # 6. Fallback
        # ==============================================================

        if not result["ship_name"]:

            result["ship_name"] = (
                ship_and_type
                if ship_and_type
                else None
            )

        # If the flag was not found, preserve whatever text remains
        # rather than inventing a value.
        if result["flag"] is None:

            result["flag"] = None

        return result



    # ==================================================================
    # DATE / TIME
    # ==================================================================

    @staticmethod
    def parse_date_time(
        value: str,
    ) -> dict:

        """
        Parse IMO date/time values.

        Handles:

            01/07/202606:50 UTC
            17/07/202606:30 UTC
            04/07/202621:00 UTC
            07/07/202615:39 UTC
            05/07/202607:15 UTC

        Returns:

            {
                "date": "01/07/2026",
                "time": "06:50 UTC"
            }
        """

        result = {
            "date": None,
            "time": None,
        }

        if not value:
            return result

        value = IMOScraper.clean_pdf_text(
            value
        )

        # --------------------------------------------------------------
        # Date
        # --------------------------------------------------------------

        date_match = re.search(
            r"(\d{2}/\d{2}/\d{4})",
            value,
        )

        if not date_match:
            return result

        result["date"] = (
            date_match.group(1)
        )

        # --------------------------------------------------------------
        # Time starts immediately after the date.
        # --------------------------------------------------------------

        remaining = value[
            date_match.end():
        ]

        time_match = re.search(
            r"(\d{1,2}:\d{2})\s*(UTC)?",
            remaining,
            re.IGNORECASE,
        )

        if time_match:

            result["time"] = (
                time_match.group(1)
                + " UTC"
            )

        return result


    # ==================================================================
    # COORDINATES
    # ==================================================================

    @staticmethod
    def extract_coordinates(
        position: str,
    ) -> dict:

        """
        Extract latitude and longitude from the position column.

        Example:

            INDIAN OCEAN
            Gulf of Aden
            Yemen
            12° 47.00' N
            048° 02.00' E

        Returns:

            {
                "latitude": "12° 47.00' N",
                "longitude": "048° 02.00' E"
            }
        """

        result = {
            "latitude": None,
            "longitude": None,
        }

        if not position:
            return result

        position = IMOScraper.clean_pdf_text(
            position
        )

        # --------------------------------------------------------------
        # Coordinates can contain:
        #
        #   °
        #   '
        #   ′
        #
        # and variable whitespace.
        # --------------------------------------------------------------

        coordinate_pattern = re.compile(
            r"""
            (?P<degrees>\d{1,3})
            \s*
            °
            \s*
            (?P<minutes>\d{1,2}(?:\.\d+)?)
            \s*
            ['′]?
            \s*
            (?P<direction>[NSEW])
            """,
            re.IGNORECASE | re.VERBOSE,
        )

        matches = list(
            coordinate_pattern.finditer(
                position
            )
        )

        for match in matches:

            degrees = match.group(
                "degrees"
            )

            minutes = match.group(
                "minutes"
            )

            direction = match.group(
                "direction"
            ).upper()

            coordinate = (
                f"{degrees}° "
                f"{minutes}' "
                f"{direction}"
            )

            if direction in (
                "N",
                "S",
            ):

                result["latitude"] = (
                    coordinate
                )

            elif direction in (
                "E",
                "W",
            ):

                result["longitude"] = (
                    coordinate
                )

        return result


    # ==================================================================
    # DECIMAL COORDINATES
    # ==================================================================

    @staticmethod
    def coordinate_to_decimal(
        coordinate: str,
    ) -> float | None:

        """
        Convert:

            12° 47.00' N

        into:

            12.783333

        Handles N/S/E/W.
        """

        if not coordinate:
            return None

        coordinate = (
            coordinate
            .replace("░", "°")
            .replace("\u2591", "°")
            .strip()
        )

        match = re.search(
            r"""
            (?P<degrees>\d{1,3})
            \s*°
            \s*
            (?P<minutes>\d+(?:\.\d+)?)
            \s*
            ['′]?
            \s*
            (?P<direction>[NSEW])
            """,
            coordinate,
            re.IGNORECASE | re.VERBOSE,
        )

        if not match:
            return None

        degrees = float(
            match.group("degrees")
        )

        minutes = float(
            match.group("minutes")
        )

        direction = match.group(
            "direction"
        ).upper()

        decimal = (
            degrees
            + (minutes / 60.0)
        )

        if direction in (
            "S",
            "W",
        ):
            decimal *= -1

        return round(
            decimal,
            6,
        )




# ======================================================================
# LOCAL TEST
# ======================================================================

if __name__ == "__main__":

    import sys

    if len(sys.argv) != 2:

        print(
            "Usage: "
            "python -m src.core.imo.imo_scraper <pdf_path>"
        )

        sys.exit(1)

    pdf_path = Path(
        sys.argv[1]
    )

    if not pdf_path.exists():

        print(
            f"PDF not found: {pdf_path}"
        )

        sys.exit(1)

    scraper = IMOScraper(
        publisher=None
    )

    print(
        f"Parsing: {pdf_path}"
    )

    incidents = scraper.parse_incidents(
        pdf_path
    )

    print(
        f"\nFound {len(incidents)} incidents\n"
    )

    print(
        json.dumps(
            incidents,
            indent=2,
            ensure_ascii=False,
        )
    )