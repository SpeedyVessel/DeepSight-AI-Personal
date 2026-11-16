"""
IMO monthly piracy report scraper. 
IN PROGRESS: This is a new implementation that uses pdfplumber and camelot to extract tables from IMO PDF reports. 
"""
from __future__ import annotations
import json
import re
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import urljoin
import pdfplumber
import requests
from bs4 import BeautifulSoup
try:
    import camelot
except ImportError:  # Camelot if pdfplumber fails.
    camelot = None
from ..base_scraper import BaseScraper

class IMOScraper(BaseScraper):

    #Column information is generally consistent across IMO reports.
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

    # Labels are intentionally normalized before matching. Headers can have slightly different wording across report years.
    HEADER_ALIASES = {
        "incident_number": ("n°", "nº", "no.", "no", "number"),
        "ship_information": (
            "ship name", "type of ship", "ship type", "flag",
            "gross tonnage", "imo number",
        ),
        "date_time": ("date time", "date", "time"),
        "position": ("position of the incident", "position"),
        "incident_details": ("details of the incident", "incident details"),
        "consequences": ("consequences for crew", "consequences"),
        "crew_action": ("action taken by the master", "master and the crew"),
        "coastal_authority_report": ("incident reported to the coastal", "coastal authority"),
        "reporting_state_or_organization": ("reporting state", "international organization"),
        "coastal_state_action": ("coastal state action taken",),
    }

    COUNTRIES = [
        "Antigua and Barbuda", "Saint Vincent and the Grenadines",
        "Trinidad and Tobago", "United Arab Emirates", "United Kingdom",
        "United States", "United Republic of Tanzania", "Tanzania", "Hong Kong, China",
        "Hong Kong China", "Papua New Guinea", "Marshall Islands",
        "New Zealand", "South Africa", "South Korea", "Sri Lanka",
        "The Netherlands", "Netherlands", "Bahamas", "Bangladesh",
        "Barbados", "Belgium", "Belize", "Bermuda", "Bolivia", "Brazil",
        "Brunei", "Bulgaria", "Cambodia", "Cameroon", "Canada",
        "Cape Verde", "Cayman Islands", "Chile", "China", "Comoros",
        "Croatia", "Cuba", "Cyprus", "Denmark", "Dominica", "Ecuador",
        "Egypt", "Estonia", "Fiji", "Finland", "France", "Georgia",
        "Germany", "Ghana", "Greece", "Honduras", "Iceland", "India",
        "Indonesia", "Iran", "Ireland", "Israel", "Italy", "Jamaica",
        "Japan", "Jordan", "Kenya", "Kiribati", "Kuwait", "Latvia",
        "Lebanon", "Liberia", "Libya", "Lithuania", "Luxembourg",
        "Malaysia", "Malta", "Mauritius", "Mexico", "Monaco", "Mongolia",
        "Montenegro", "Morocco", "Myanmar", "Namibia", "Nigeria",
        "Norway", "Oman", "Pakistan", "Palau", "Panama", "Philippines",
        "Poland", "Portugal", "Qatar", "Romania", "Russia",
        "Saint Kitts and Nevis", "Saudi Arabia", "Singapore", "Slovakia",
        "Slovenia", "Spain", "Sudan", "Sweden", "Switzerland", "Taiwan",
        "Thailand", "Togo", "Tonga", "Tunisia", "Turkey", "Tuvalu",
        "Ukraine", "Uruguay", "Vanuatu", "Venezuela", "Vietnam",
        "Zanzibar (United Republic of Tanzania)",
    ]

    SHIP_TYPES = [
        "Fishing vessel", "General cargo ship", "Tug", "Bulk carrier", "Tanker", 
        "Product tanker", "Passenger ship", "Container ship", "Chemical tanker", "Supply ship", "Oil tanker", 
        "Ro-ro-cargo ship", "Ore/bulk/oil Carrier", "Ore carrier", "Oil carrier", "Gas carrier - LPG", 
        "Gas carrier", "Dhow", "Refrigerated cargo carrier"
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

    # Getting the list of pdf reports from the IMO website.
    def scrape_website(self) -> dict[str, Any]:
        headers = {
            "User-Agent": (
                "Mozilla/5.0 (compatible; IMOPiracyReportScraper/1.0)"
            )
        }
        response = requests.get(self.url, headers=headers, timeout=30)
        response.raise_for_status()
        soup = BeautifulSoup(response.text, "html.parser")

        reports = []
        seen_urls = set()
        for link in soup.find_all("a", href=True):
            href = link["href"].strip()
            if ".pdf" not in href.lower():
                continue
            pdf_url = urljoin(self.url, href)
            if pdf_url in seen_urls:
                continue
            seen_urls.add(pdf_url)
            reports.append({
                "url": pdf_url,
                "name": link.get_text(" ", strip=True) or Path(href).name,
            })

        if not reports:
            self.logger.error("No IMO PDF reports found")
            return {"source": "IMO", "error": "No PDF reports found"}

        # IMO's page lists reports newest first in normal page order.
        return {
            "source": "IMO",
            "scraped_at": datetime.now(timezone.utc).isoformat(),
            "latest_report": reports[0],
            "reports": reports,
        }

    # DOWNLOAD + PUBLISH
    def parse_content(self, data: dict) -> str:
        latest_report = data.get("latest_report")
        if not latest_report:
            return json.dumps({"error": "No report found", "source": "IMO"})

        pdf_url = latest_report["url"]
        headers = {
            "Referer": self.url,
            "User-Agent": "Mozilla/5.0 (compatible; IMOPiracyReportScraper/1.0)",
        }
        temp_path = None
        try:
            self.logger.info("Downloading IMO PDF: %s", pdf_url)
            response = requests.get(pdf_url, headers=headers, timeout=60)
            response.raise_for_status()
            if not response.content.startswith(b"%PDF"):
                raise ValueError("IMO URL did not return PDF bytes")

            with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as tmp:
                tmp.write(response.content)
                temp_path = Path(tmp.name)

            incidents = self.parse_incidents(temp_path)
            result = {
                "source": "IMO",
                "report_name": latest_report.get("name"),
                "pdf_url": pdf_url,
                "scraped_at": data.get("scraped_at"),
                "incident_count": len(incidents),
                "incidents": incidents,
            }

            #De-duplication/publishing contract. No need to publish if the hash matches the previous scrape.
            self.hash_scraped_data(response.content)
            if self.is_new_hash():
                self.logger.info("New IMO report detected")
                self.publish_site_data(result)
            else:
                self.logger.info("No new IMO report - hash matches")

            return json.dumps(result, ensure_ascii=False)

        except Exception as exc:
            self.logger.exception("Failed to process IMO PDF")
            return json.dumps({"source": "IMO", "error": str(exc)})
        finally:
            if temp_path:
                try:
                    temp_path.unlink(missing_ok=True)
                except OSError:
                    self.logger.warning("Could not remove temporary PDF %s", temp_path)

    #PDF EXTRACTION
    def parse_incidents(self, pdf_path: str | Path) -> list[dict[str, Any]]:
        pdf_path = Path(pdf_path)
        if not pdf_path.is_file():
            raise FileNotFoundError(f"PDF not found: {pdf_path}")

        tables: list[list[list[Any]]] = []
        extraction_methods: list[str] = []
        text_chars = 0

        # pdfplumber first: its strategies can handle tables with and without
        # visible grid lines. Run more than one strategy because layouts vary.
        settings_to_try = [
            {
                "vertical_strategy": "lines",
                "horizontal_strategy": "lines",
                "snap_tolerance": 4,
                "join_tolerance": 4,
                "intersection_tolerance": 5,
            },
            {
                "vertical_strategy": "text",
                "horizontal_strategy": "text",
                "min_words_vertical": 2,
                "min_words_horizontal": 1,
                "text_x_tolerance": 3,
                "text_y_tolerance": 3,
            },
        ]

        with pdfplumber.open(str(pdf_path)) as pdf:
            for page_number, page in enumerate(pdf.pages, start=1):
                page_text = page.extract_text() or ""
                text_chars += len(page_text.strip())
                selected_tables = []

                for settings in settings_to_try:
                    try:
                        page_tables = page.extract_tables(table_settings=settings) or []
                    except Exception as exc:
                        self.logger.debug(
                            "pdfplumber table extraction failed on page %s: %s",
                            page_number, exc,
                        )
                        continue

                    # Prefer a table close to the IMO logical schema (9-11 columns).
                    # Text strategy can otherwise fragment a table into dozens of
                    # narrow columns, creating false incident rows.
                    plausible = [
                        table for table in page_tables
                        if table and self._table_has_content(table)
                        and 8 <= max((len(row) for row in table), default=0) <= 12
                    ]
                    if plausible:
                        selected_tables = plausible
                        break

                for table in selected_tables:
                    tables.append(table)
                    extraction_methods.append(f"pdfplumber:{page_number}")

        incidents = self._tables_to_incidents(tables)
        self.logger.info(
            "pdfplumber found %d table candidates and %d incidents",
            len(tables), len(incidents),
        )

        # Camelot fallback is useful on PDFs where pdfplumber's inferred
        # table boundaries are poor. It is optional, not a hard dependency.
        # if not incidents and camelot is not None:
        #     camelot_tables = []
        #     for flavor in ("stream", "lattice"):
        #         try:
        #             extracted = camelot.read_pdf(
        #                 str(pdf_path), pages="all", flavor=flavor
        #             )
        #             for table in extracted:
        #                 rows = table.df.values.tolist()
        #                 if rows:
        #                     camelot_tables.append(rows)
        #             self.logger.info(
        #                 "Camelot %s found %d tables", flavor, len(extracted)
        #             )
        #         except Exception as exc:
        #             self.logger.warning("Camelot %s extraction failed: %s", flavor, exc)
        #     incidents = self._tables_to_incidents(camelot_tables)

        # Camelot fallback is useful when pdfplumber fails.
        if not incidents and camelot is not None:
            best_incidents = []
            best_score = -1

            for flavor in ("stream", "lattice"):
                try:
                    extracted = camelot.read_pdf(
                        str(pdf_path), pages="all", flavor=flavor
                    )

                    camelot_tables = [
                        table.df.values.tolist()
                        for table in extracted
                        if not table.df.empty
                    ]

                    candidate_incidents = self._tables_to_incidents(camelot_tables)

                    # Prefer the extraction with the most complete ship information.
                    score = sum(
                        sum(bool(incident.get(field)) for field in (
                            "ship_name",
                            "ship_type",
                            "flag",
                            "gross_tonnage",
                            "imo_number",
                        ))
                        for incident in candidate_incidents
                    )

                    self.logger.info(
                        "Camelot %s found %d incidents (score: %d)",
                        flavor, len(candidate_incidents), score
                    )

                    if score > best_score:
                        best_score = score
                        best_incidents = candidate_incidents

                except Exception as exc:
                    self.logger.warning(
                        "Camelot %s extraction failed: %s", flavor, exc
                    )

            incidents = best_incidents


        if text_chars == 0:
            raise ValueError(
                "This PDF has no extractable text layer. It may be scanned; "
                "OCR must be run before table parsing."
            )

        if not incidents:
            self.logger.warning(
                "No incident rows parsed from %s. Text layer has %d characters. "
                "Inspect extracted table rows; the PDF may use a new layout.",
                pdf_path, text_chars,
            )
            # Do not invent incidents or return malformed partial records.
            return []

        # De-duplicate repeated tables and page-boundary overlaps.
        unique = []
        seen = set()
        for incident in incidents:
            key = (
                incident.get("date"),
                incident.get("time"),
                (incident.get("ship_name") or "").casefold(),
                incident.get("imo_number"),
                (incident.get("position") or "").casefold(),
            )
            if key in seen:
                continue
            seen.add(key)
            unique.append(incident)

        self.logger.info("Parsed %d unique IMO incidents", len(unique))
        return unique

    @staticmethod
    def _table_has_content(table: list[list[Any]]) -> bool:
        return any(
            any(cell is not None and str(cell).strip() for cell in row)
            for row in table
        )

    @classmethod
    def _tables_to_incidents(
        cls, tables: list[list[list[Any]]]
    ) -> list[dict[str, Any]]:
        incidents: list[dict[str, Any]] = []
        current_type = None
        current_waters = None

        for table in tables:
            if not table:
                continue
            header_map = None

            for raw_row in table:
                row = [cls._clean_cell(cell) for cell in raw_row]
                row_text = " ".join(cell for cell in row if cell)
                lower = row_text.casefold()

                # Section labels are often full-width merged cells.
                if "attempted" in lower and len(row_text) < 180:
                    current_type = "attempted"
                elif "committed" in lower and len(row_text) < 180:
                    current_type = "committed"

                if "international waters" in lower and len(row_text) < 180:
                    current_waters = "international_waters"
                elif "territorial waters" in lower and len(row_text) < 180:
                    current_waters = "territorial_waters"
                elif "in port area" in lower or lower.strip() == "port area":
                    current_waters = "port_area"

                possible_map = cls._header_map(row)
                if possible_map and len(possible_map) >= 4:
                    header_map = possible_map
                    continue

                if cls._is_header_or_note(row_text):
                    continue
                incident_number, number_index = cls._find_incident_number(row)
                if incident_number is None:
                    # Some extractors split a tall row into continuation rows.
                    # Attach continuation cell text to the last record only
                    # when there is a previous incident and the row isn't a
                    # section/header/footer line.
                    if incidents and cls._looks_like_continuation(row):
                        cls._append_continuation(incidents[-1], row, header_map)
                    continue

                mapped = cls._map_row(row, header_map, number_index)
                ship_info = mapped.get("ship_information", "")
                date_time = mapped.get("date_time", "")
                position = mapped.get("position", "")

                # Avoid accepting unrelated numeric rows from page furniture.
                if not ship_info and not date_time and not position:
                    continue

                date_time_data = cls.parse_date_time(date_time)
                coordinates = cls.extract_coordinates(position)
                ship_data = cls.parse_ship_information(ship_info)




                # Prefer exact values when a report has separate ship columns.
                if mapped.get("ship_name_part"):
                    name_data = cls.parse_ship_information(mapped["ship_name_part"])
                    ship_data["ship_name"] = name_data["ship_name"]
                if mapped.get("ship_type_part"):
                    ship_data["ship_type"] = mapped.get("ship_type_part") or None
                if mapped.get("flag_part"):
                    ship_data["flag"] = mapped.get("flag_part") or None
                if mapped.get("gross_tonnage_part"):
                    ship_data["gross_tonnage"] = cls._safe_int(
                        mapped.get("gross_tonnage_part", "")
                    )
                if mapped.get("imo_number_part"):
                    ship_data["imo_number"] = mapped.get("imo_number_part") or None

                # Avoid false positives from fragmented text-strategy tables,
                # page numbers, tonnage values, and other numeric page furniture.
                if not ship_info or not date_time_data["date"] or not position:
                    continue

                incidents.append({
                    "incident_number": incident_number,
                    "ship_information": ship_info or None,
                    "date_time": date_time or None,
                    "position": position or None,
                    "incident_details": mapped.get("incident_details") or None,
                    "consequences": mapped.get("consequences") or None,
                    "crew_action": mapped.get("crew_action") or None,
                    "coastal_authority_report": mapped.get("coastal_authority_report") or None,
                    "reporting_state_or_organization": mapped.get("reporting_state_or_organization") or None,
                    "coastal_state_action": mapped.get("coastal_state_action") or None,
                    "incident_type": current_type,
                    "waters": current_waters,
                    **ship_data,
                    "date": date_time_data["date"],
                    "time": date_time_data["time"],
                    "coordinates": coordinates,
                    "latitude": cls.coordinate_to_decimal(coordinates["latitude"]),
                    "longitude": cls.coordinate_to_decimal(coordinates["longitude"]),
                })

        return incidents

    @classmethod
    def _header_map(cls, row: list[str]) -> dict[str, int] | None:
        mapping: dict[str, int] = {}
        for index, cell in enumerate(row):
            text = cls._normalize_header(cell)
            if not text:
                continue

            # Some reports put all five vessel fields in one cell; others
            # give each vessel attribute its own column.
            if (
                "ship name" in text
                and ("type of ship" in text or "gross tonnage" in text or "imo number" in text)
            ):
                mapping["ship_information"] = index
            elif "type of ship" in text or text == "ship type":
                mapping["ship_type_part"] = index
            elif text == "ship name":
                mapping["ship_name_part"] = index
            elif text == "flag":
                mapping["flag_part"] = index
            elif "gross tonnage" in text:
                mapping["gross_tonnage_part"] = index
            elif "imo number" in text:
                mapping["imo_number_part"] = index
            elif "date" in text and "time" in text:
                mapping["date_time"] = index
            elif text == "date":
                mapping["date_part"] = index
            elif text == "time":
                mapping["time_part"] = index
            elif "position" in text:
                mapping["position"] = index
            elif "details of the incident" in text or "incident details" in text:
                mapping["incident_details"] = index
            elif "consequences" in text:
                mapping["consequences"] = index
            elif "action taken by the master" in text or "master and the crew" in text:
                mapping["crew_action"] = index
            elif "coastal authority" in text or "incident reported" in text:
                mapping["coastal_authority_report"] = index
            elif "reporting state" in text or "international organization" in text:
                mapping["reporting_state_or_organization"] = index
            elif "coastal state action" in text:
                mapping["coastal_state_action"] = index
            elif text in {"n", "n°", "nº", "no", "no.", "number"}:
                mapping["incident_number"] = index
        return mapping or None

    @staticmethod
    def _normalize_header(value: str) -> str:
        value = (value or "").casefold().replace("\n", " ").replace("\xa0", " ")
        value = re.sub(r"\s+", " ", value)
        return value.strip(" :*")

    @classmethod
    def _map_row(
        cls, row: list[str], header_map: dict[str, int] | None, number_index: int
    ) -> dict[str, str]:
        if header_map:
            result: dict[str, str] = {}
            for field, index in header_map.items():
                if index < len(row):
                    result[field] = row[index]

            result["incident_number"] = row[number_index]

            # Reconstruct vessel/date fields when a report uses separate columns.
            if not result.get("ship_information"):
                vessel_parts = [
                    result.get("ship_name_part", ""),
                    result.get("ship_type_part", ""),
                    result.get("flag_part", ""),
                    result.get("gross_tonnage_part", ""),
                    result.get("imo_number_part", ""),
                ]
                result["ship_information"] = " ".join(
                    part for part in vessel_parts if part
                ).strip()

            if not result.get("date_time"):
                result["date_time"] = " ".join(
                    part for part in (
                        result.get("date_part", ""),
                        result.get("time_part", ""),
                    ) if part
                ).strip()

            return result

        # Fallback for tables with no readable header row.
        values = list(row)
        number_cell = values.pop(number_index) if 0 <= number_index < len(values) else ""
        result = {"incident_number": number_cell}
        for i, field in enumerate(cls.COLUMN_NAMES[1:]):
            if i < len(values):
                result[field] = values[i]
        return result

    @staticmethod
    def _find_incident_number(row: list[str]) -> tuple[str | None, int]:
        # Incident IDs are usually in the first cell. Look only in the first
        # three non-empty columns so IMO/tonnage numbers aren't misidentified.
        for index, value in enumerate(row[:3]):
            if re.fullmatch(r"\s*\d{1,3}\s*", value or ""):
                return value.strip(), index
        return None, -1

    @staticmethod
    def _is_header_or_note(text: str) -> bool:
        lower = (text or "").casefold().strip()
        if not lower:
            return True
        if lower.startswith(("acts of piracy", "the position given", "note:", "page ")):
            return True
        if "ship name" in lower and "date" in lower:
            return True
        if "details of the incident" in lower and "position" in lower:
            return True
        if lower in {
            "in international waters", "in territorial waters", "in port area",
            "international waters", "territorial waters", "port area",
        }:
            return True
        return False

    @staticmethod
    def _looks_like_continuation(row: list[str]) -> bool:
        nonempty = [cell for cell in row if cell]
        if not nonempty:
            return False
        text = " ".join(nonempty).casefold()
        if any(word in text for word in ("ship name", "date time", "position of the incident")):
            return False
        if any(label in text for label in ("in international waters", "in territorial waters", "in port area")):
            return False
        return True

    @classmethod
    def _append_continuation(
        cls, incident: dict[str, Any], row: list[str], header_map: dict[str, int] | None
     ) -> None:
        fields = cls.COLUMN_NAMES
        if header_map:
            for field, index in header_map.items():
                if field == "incident_number" or index >= len(row) or not row[index]:
                    continue
                old = incident.get(field)
                incident[field] = f"{old} {row[index]}".strip() if old else row[index]
        elif len(row) >= 9:
            # Continuation rows from a table extractor usually retain the
            # same column count, with an empty incident-number cell.
            for index, field in enumerate(fields[1:], start=1):
                if index < len(row) and row[index]:
                    old = incident.get(field)
                    incident[field] = f"{old} {row[index]}".strip() if old else row[index]

    @staticmethod
    def _clean_cell(value: Any) -> str:
        if value is None:
            return ""
        text = str(value).replace("\xa0", " ").replace("\u2591", "°").replace("░", "°").replace("º", "°")
        text = text.replace("\r", "\n")
        text = re.sub(r"[ \t]+", " ", text)
        text = re.sub(r"\s*\n\s*", " ", text)
        return re.sub(r"\s+", " ", text).strip()

    # ------------------------------------------------------------------
    # FIELD PARSERS (compatible names with the previous implementation)
    # ------------------------------------------------------------------

    @staticmethod
    def clean_pdf_text(value: Any) -> str:
        return IMOScraper._clean_cell(value)

    @classmethod
    def parse_ship_information(cls, value: str) -> dict[str, Any]:
        result = {
            "ship_name": None,
            "ship_type": None,
            "flag": None,
            "gross_tonnage": None,
            "imo_number": None,
        }
        value = cls.clean_pdf_text(value or "")
        if not value:
            return result

        # IMO numbers are seven digits, normally at the end, unless ommited (older reports).
        imo_match = re.search(r"(?<!\d)(\d{7})\s*$", value)
        if imo_match:
            result["imo_number"] = imo_match.group(1)
            before_imo = value[:imo_match.start()].rstrip()
            tonnage_match = re.search(r"(\d+)\s*$", before_imo)
            if tonnage_match:
                result["gross_tonnage"] = cls._safe_int(tonnage_match.group(1))
                text_part = before_imo[:tonnage_match.start()].strip()
            else:
                text_part = before_imo
        else:
            tonnage_match = re.search(r"(\d+)\s*$", value)
            if tonnage_match:
                result["gross_tonnage"] = cls._safe_int(tonnage_match.group(1))
                text_part = value[:tonnage_match.start()].strip()
            else:
                text_part = value

        flag_match = None
        for country in sorted(cls.COUNTRIES, key=len, reverse=True):
            match = re.search(re.escape(country), text_part, re.IGNORECASE)
            if match:
                flag_match = match
                break
        if flag_match:
            result["flag"] = flag_match.group(0).strip()
            ship_and_type = text_part[:flag_match.start()].strip()
        else:
            ship_and_type = text_part

        

        ship_type_match = None
        # Find all recognised ship types in the extracted text.
        for ship_type in sorted(cls.SHIP_TYPES, key=len, reverse=True):

            matches = list(re.finditer(
                r"(?<=\s)" + re.escape(ship_type) + r"(?=\s|$)",
                ship_and_type,
                re.IGNORECASE
            ))

            if matches:
                ship_type_match = matches[-1]
                break

        if ship_type_match:
            result["ship_type"] = ship_type_match.group(0).strip()
            ship_and_type = ship_and_type[:ship_type_match.start()].strip()


        result["ship_name"] = ship_and_type or None
        return result
        

    @staticmethod
    def _safe_int(value: str) -> int | None:
        try:
            return int(value)
        except (TypeError, ValueError):
            return None

    @staticmethod
    def parse_date_time(value: str) -> dict[str, str | None]:
        value = IMOScraper.clean_pdf_text(value or "")
        date_match = re.search(r"\b(\d{2}/\d{2}/\d{4})\b", value)
        time_match = re.search(r"\b(\d{1,2}:\d{2})\s*(UTC|LT|L.T.)?\b", value, re.IGNORECASE)
        return {
            "date": date_match.group(1) if date_match else None,
            "time": (
                f"{time_match.group(1)} {time_match.group(2).upper().replace('.', '')}"
                if time_match and time_match.group(2)
                else time_match.group(1) if time_match else None
            ),
        }

    @staticmethod
    def extract_coordinates(position: str) -> dict[str, str | None]:
        result = {"latitude": None, "longitude": None}
        text = IMOScraper.clean_pdf_text(position or "")
        pattern = re.compile(
            r"(?P<degrees>\d{1,3})\s*°\s*(?P<minutes>\d{1,2}(?:\.\d+)?)\s*['′]?\s*(?P<direction>[NSEW])",
            re.IGNORECASE,
        )
        for match in pattern.finditer(text):
            direction = match.group("direction").upper()
            coordinate = f"{match.group('degrees')}° {match.group('minutes')}' {direction}"
            if direction in ("N", "S"):
                 result["latitude"] = coordinate
            else:
                result["longitude"] = coordinate
        return result

    @staticmethod
    def coordinate_to_decimal(coordinate: str | None) -> float | None:
        if not coordinate:
            return None
        match = re.search(
            r"(?P<degrees>\d{1,3})\s*°\s*(?P<minutes>\d+(?:\.\d+)?)\s*['′]?\s*(?P<direction>[NSEW])",
            coordinate.replace("░", "°").replace("\u2591", "°"),
            re.IGNORECASE,
        )
        if not match:
            return None
        value = float(match.group("degrees")) + float(match.group("minutes")) / 60
        if match.group("direction").upper() in ("S", "W"):
            value *= -1
        return round(value, 6)


# Local test:
# python -m src.core.imo.imo_scraper path/to/report.pdf
if __name__ == "__main__":
    import sys

    if len(sys.argv) != 2:
        raise SystemExit("Usage: python -m src.core.imo.imo_scraper <pdf_path>")
    path = Path(sys.argv[1])
    if not path.is_file():
        raise SystemExit(f"PDF not found: {path}")

    scraper = IMOScraper(publisher=None)
    parsed = scraper.parse_incidents(path)
    print(f"Found {len(parsed)} incidents")
    print(json.dumps(parsed, indent=2, ensure_ascii=False))
