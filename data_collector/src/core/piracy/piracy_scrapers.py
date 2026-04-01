from playwright.sync_api import sync_playwright, Playwright
from bs4 import BeautifulSoup
from pathlib import Path
import zipfile, tempfile, fiona, json, requests, fitz, camelot
import geopandas as gpd
import pandas as pd

base_dir = Path(__file__).resolve().parent
downloads_dir = base_dir / "Downloads"


# opens Chromium browser to home url specified by the calling function
# might change to a different browser later if it works better than Chromium
def start_browser(p, home_url):
    browser = p.chromium.launch(headless=True)
    context = browser.new_context(accept_downloads=True)
    page = context.new_page()
    page.goto(home_url)
    return browser, context, page


# get data from ARCGIS Shapefile
# not using this anymore
# --------CAN DELETE--------
def extract_and_load_shapefile(zip_path: str) -> gpd.GeoDataFrame:
    with tempfile.TemporaryDirectory() as tmpdir:
        with zipfile.ZipFile(zip_path, 'r') as zip_ref:
            zip_ref.extractall(tmpdir)
        # Find the .shp file
        shp_file = next(Path(tmpdir).rglob("*.shp"))
        gdf = gpd.read_file(shp_file)

    return gdf


# get data from File GeoDatabase
def load_gdb(gdb_path: str, layer: str = None) -> gpd.GeoDataFrame:
    if not layer:
        # List layers
        layers = fiona.listlayers(gdb_path)
        print("Available layers:", layers)
        # Load one layer
        gdf = gpd.read_file(gdb_path, layer=layers[0])
        #print(f"For debugging purposes: {gdf}")

    gdf = gpd.read_file(gdb_path, layer=layer)

    return gdf


def normalize_gdf(gdf: gpd.GeoDataFrame):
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


# downloads GDB files then converts to JSON
def nga_piracy_scrape(p: Playwright):
    browser, context, page = start_browser(p, "https://msi.nga.mil/Piracy")

    # download GeoDatabase files
    with page.expect_download() as download_info:
        page.click("a.btn-asam:nth-child(3)")
    download = download_info.value
    # full destination path
    geo_path = downloads_dir / download.suggested_filename
    # save file
    download.save_as(geo_path)
    print(f"GeoDatabase (gdb) saved to: {geo_path}")

    browser.close()

    # Load, normalize, save GDB JSON
    gdb_gdf = load_gdb(geo_path)
    gdb_features = normalize_gdf(gdb_gdf)

    gdb_json_path = downloads_dir / "gdb.json"
    with open(gdb_json_path, "w") as f:
        json.dump(gdb_features, f, indent=2)
    print(f"GeoDatabase JSON saved to: {gdb_json_path}")


# ONI provides PDF reports in browser
# TODO: This is a PDF of scanned images, so still trying to figure out how to get the text
def oni_scrape(p: Playwright):
    browser, context, page = start_browser(p, "https://www.oni.navy.mil/ONI-Reports/Shipping-Threat-Reports/Worldwide-Threat-to-Shipping/")

    pdf_url = "https://www.oni.navy.mil/Portals/12/Intel%20agencies/piracy/WTS/20260218_WTS.pdf"

    headers = {
        "Referer": "https://www.oni.navy.mil/ONI-Reports/Shipping-Threat-Reports/Worldwide-Threat-to-Shipping/",
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:147.0) Gecko/20100101 Firefox/147.0"
    }

    resp = requests.get(pdf_url, headers=headers)
    content_type = resp.headers.get("content-type", "")

    if "pdf" not in content_type.lower():
        raise Exception("Not a PDF! Server returned HTML or something else.")

    with open("latest_report.pdf", "wb") as f:
        f.write(resp.content)

    with open("latest_report.pdf", "rb") as f:
        data = f.read(20)
        print(data)

    browser.close()

    doc = fitz.open("latest_report.pdf")
    text_objects = sum([len(page.get_text("blocks")) for page in doc])
    print("Text objects:", text_objects)
    text = ""
    for page in doc:
        text += page.get_text()
    doc.close()

    with open("report.txt", "w", encoding="utf-8") as f:
        f.write(text)


def nga_nav_warnings_scrape(p: Playwright):
    base_url = "https://msi.nga.mil"
    browser, context, page = start_browser(p, base_url)
    results = {}

    page.goto(f"{base_url}/NavWarnings")
    page.wait_for_selector("div.col-sm-6 > a")  # wait for links to load

    # Grab all link elements
    link_elements = page.query_selector_all("div.col-sm-6 > a")

    for el in link_elements:
        title = el.inner_text().strip()  # human-readable title
        url = el.get_attribute("href")
        if not url.startswith("http"):
            url = base_url + url

        # Fetch the plain-text content from the download URL
        resp = requests.get(url)
        if resp.status_code == 200:
            results[title] = resp.text.strip()
        else:
            results[title] = ""

    browser.close()

    # Save JSON
    nav_warnings_path = downloads_dir / "nav_warnings.json"
    with open(nav_warnings_path, "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=4)

    print("Saved NAV warnings to nav_warnings.json")


# IMO provides monthly reports, in PDF form, in browser
# TODO: figure out how to pull text correctly from tables in a pdf
def imo_scrape(p: Playwright):
    # Start browser (only if needed for other interactions)
    browser, context, page = start_browser(p, "https://www.imo.org/en/ourwork/security/pages/piracy-reports-default.aspx")

    links = page.query_selector_all(".table > tbody:nth-child(2) > tr:nth-child(1) > td:nth-child(1) > strong:nth-child(1) > a:nth-child(1)")
    pdf_url = ""
    for el in links:
        pdf_url = el.get_attribute("href")

    print(f"Link to most recent IMO report: {pdf_url}")
    headers = {
        "Referer": "https://www.imo.org/",
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:147.0) Gecko/20100101 Firefox/147.0"
    }

    resp = requests.get(pdf_url, headers=headers)
    if "pdf" not in resp.headers.get("content-type", "").lower():
        raise Exception("Not a PDF! Server returned HTML or something else.")

    # Save PDF
    with open("IMO_report.pdf", "wb") as f:
        f.write(resp.content)

    browser.close()  # done with Playwright

    # Extract tables with Camelot
    tables = camelot.read_pdf("IMO_report.pdf", pages="all", flavor="stream")
    if tables.n == 0:
        raise Exception("No tables detected!")

    # Combine all tables
    dfs = [table.df for table in tables]
    combined_df = pd.concat(dfs, ignore_index=True)

    # Remove repeated header rows (Camelot sometimes repeats "N°")
    combined_df = combined_df[~combined_df.iloc[:,0].str.contains("N°", na=False)]

    # Dynamically handle column mismatch
    num_cols = combined_df.shape[1]
    columns = [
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
    # Add extra column names if needed
    if num_cols > len(columns):
        for i in range(num_cols - len(columns)):
            columns.append(f"Extra_{i+1}")
    elif num_cols < len(columns):
        columns = columns[:num_cols]
    combined_df.columns = columns

    # Split multi-line Ship Name into subfields (column index 1)
    ship_col = combined_df.columns[1]
    ship_split = combined_df[ship_col].str.split("\n", expand=True)
    combined_df["Ship Name"] = ship_split[0]
    combined_df["Ship Type"] = ship_split[1] if ship_split.shape[1] > 1 else ""
    combined_df["Flag"] = ship_split[2] if ship_split.shape[1] > 2 else ""
    combined_df["Gross Tonnage"] = ship_split[3] if ship_split.shape[1] > 3 else ""

    # Split Date/Time into separate fields (column index 2)
    date_col = combined_df.columns[2]
    date_split = combined_df[date_col].str.split("\n", expand=True)
    combined_df["Date"] = date_split[0]
    combined_df["Time"] = date_split[1] if date_split.shape[1] > 1 else ""

    # Drop old multi-line columns if desired
    combined_df = combined_df.drop(columns=[ship_col, date_col])

    # Optional: Split Position into Region / Landmark / Country / Latitude / Longitude
    pos_col = combined_df.columns[1]  # after dropping Ship/Date columns, Position is likely column index 1
    pos_split = combined_df[pos_col].str.split("\n", expand=True)
    combined_df["Region"] = pos_split[0] if pos_split.shape[1] > 0 else ""
    combined_df["Nearby Landmark"] = pos_split[1] if pos_split.shape[1] > 1 else ""
    combined_df["Country"] = pos_split[2] if pos_split.shape[1] > 2 else ""
    combined_df["Latitude"] = pos_split[3] if pos_split.shape[1] > 3 else ""
    combined_df["Longitude"] = pos_split[4] if pos_split.shape[1] > 4 else ""

    # Save final structured JSON
    imo_json_path = downloads_dir / "IMO_report_final.json"
    combined_df.to_json(imo_json_path, orient="records", indent=2, force_ascii=False)

    print(f"Cleaned JSON saved as IMO_report_final.json with {len(combined_df)} incidents.")


# MSCI provides alerts and advisories
# This checks both pages for active alerts/advisories
def msci_scrape(p: Playwright):
    base_url = "https://www.maritime.dot.gov"
    browser, context, page = start_browser(p, base_url)
    page.wait_for_timeout(700)  # let page load before clicking links

    advisory_results = []
    alert_results = []

    page.goto(base_url + "/msci-advisories")

    # Grab ONLY links inside the Active Advisories table
    links = page.eval_on_selector_all(
        ".view-display-id-block_msci_active table a",
        "elements => elements.map(el => el.href)"
    )

    advisory_page = context.new_page()

    for href in links:
        if not href:
            continue

        url = href
        advisory_page.goto(url)
        advisory_page.wait_for_load_state("networkidle")

        # Title
        try:
            title = advisory_page.locator(".field--name-title").text_content()
        except:
            title = "None"

        # Full advisory body (cleaner target than #main-content)
        try:
            body = advisory_page.locator(".field--name-body p").text_content()
        except:
            body = "None"

        advisory_results.append({
            "url": url,
            "title": title,
            "body": body
        })

    page.goto(base_url + "/msci-alerts")

    # Grab ONLY links inside the Active Alerts table
    links = page.eval_on_selector_all(
        ".view-display-id-block_msci_active table a",
        "elements => elements.map(el => el.href)"
    )

    alert_page = context.new_page()

    for href in links:
        if not href:
            continue

        url = href
        alert_page.goto(url)
        alert_page.wait_for_load_state("networkidle")

        # Title
        try:
            title = alert_page.locator(".field--name-title").inner_text().strip()
        except:
            title = "None"

        # Full advisory body (cleaner target than #main-content)
        try:
            body = alert_page.locator(".field--name-body p").inner_text().strip()
        except:
            body = "None"

        alert_results.append({
            "url": url,
            "title": title,
            "body": body
        })

    page.pause()
    browser.close()

    advisory_path = downloads_dir / "advisories.json"
    alert_path = downloads_dir / "alerts.json"
    with open(advisory_path, "w", encoding="utf-8") as f:
        json.dump(advisory_results, f, indent=2, ensure_ascii=False)

    with open(alert_path, "w", encoding="utf-8") as f:
        json.dump(alert_results, f, indent=2, ensure_ascii=False)


def maritime_exec_scrape(p: Playwright):
    base_url = "https://maritime-executive.com/piracy-news"
    browser, context, page = start_browser(p, base_url)

    # Uncomment line below if connection is slow and no text being returned/scraper not working
    #page.wait_for_selector("div.no-padding h1 a") # wait for links to load

    # collect all links to articles on this page
    links = page.locator("div.no-padding h1 a")
    urls = []
    for i in range(links.count()):
        urls.append(links.nth(i).get_attribute("href"))

    piracy_news_articles = []

    # opens each article in a new tab
    for url in urls:
        article_page = context.new_page()
        article_page.goto(url)

        # Grab date published
        report_date = article_page.locator(".image p").inner_text()

        # Grab text from paragraphs
        paragraphs = article_page.locator("#article-container p")
        article_text = "\n".join(paragraphs.all_inner_texts())

        raw_article = {
            "raw_text": article_text,
            "source_name": url,
            "report_date": report_date
        }

        # add each article's dict to list of all article dicts
        piracy_news_articles.append(raw_article)

        article_page.close()

    # print(piracy_news_articles)

    return piracy_news_articles




def main():
    with sync_playwright() as p:
        #nga_piracy_scrape(p)
        #oni_scrape(p)
        #nga_nav_warnings_scrape(p)
        #imo_scrape(p)
        #msci_scrape(p)
        articles = maritime_exec_scrape(p)  # returns a list of dicts

        for article in articles:
            print("Source:", article["source_name"])
            print("Date:", article["report_date"])
            print("Text snippet:", article["raw_text"][:200])  # first 200 chars
            print("-" * 40)  # separator between articles
        #pass


if __name__ == "__main__":
    main()
