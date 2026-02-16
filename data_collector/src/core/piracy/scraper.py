from playwright.sync_api import sync_playwright, Playwright
import os

# opens Chromium browser to home url specified by the calling function
# might change to a different browser later if it works better than Chromium
def start_browser(p, home_url):
    browser = p.chromium.launch(headless=False)
    context = browser.new_context()
    page = context.new_page()
    page.goto(home_url)
    return browser, context, page

# downloads ARCGIS and GeoDatabase files
def nga_piracy_scrape(p: Playwright):
    browser, context, page = start_browser(p, "https://msi.nga.mil/Piracy")

    # download ARCGIS files
    with page.expect_download() as download_info:
        page.click("a.btn-asam:nth-child(2)")

    download = download_info.value
    download.save_as(os.path.join(
        os.path.expanduser("~"),
        "path", # insert desired save path
        download.suggested_filename
    ))

    # download GeoDatabase files
    with page.expect_download() as download_info:
        page.click("a.btn-asam:nth-child(3)")

    download = download_info.value
    download.save_as(os.path.join(
        os.path.expanduser("~"),
        "path", # insert desired save path
        download.suggested_filename
    ))

    page.pause()
    browser.close()

# ONI provides PDF reports in browser
# TODO: Still need to figure out how to collect this PDF from browser
def oni_scrape(p: Playwright):
    browser, context, page = start_browser(p, "https://www.oni.navy.mil/ONI-Reports/Shipping-Threat-Reports/Worldwide-Threat-to-Shipping/")

    with page.expect_response(lambda r: "application/pdf" in r.headers.get("content-type", "")) as response_info:
        page.click("#dnn_ctr73882_HtmlModule_lblContent > ul:nth-child(8) > li:nth-child(1) > a:nth-child(1) > span:nth-child(1)")

    response = response_info.value
    pdf_bytes = response.body()

    with open("path", "wb") as f: # insert desired path
        f.write(pdf_bytes)

    page.pause()
    browser.close()

# NGA provides daily reports for 5 regions: NavArea IV, NavArea XII, Hydrolant, Hydropac, Hydroarc
def nga_nav_warnings_scrape(p: Playwright):
    base_url = "https://msi.nga.mil"
    browser, context, page = start_browser(p, "https://msi.nga.mil/NavWarnings")
    page.wait_for_timeout(800) # let page load before clicking links

    # open 5 report links in new tabs
    links = page.query_selector_all("div.col-sm-6 > a")
    for link in links:
        href = link.get_attribute("href")
        if href:
            full_url = base_url + href if href.startswith("/") else href
            context.new_page().goto(full_url)

    page.pause()
    browser.close()

# IMO provides monthly reports, in PDF form, in browser
# TODO: Still need to figure out how to collect this PDF from browser
def imo_scrape(p: Playwright):
    browser, context, page = start_browser(p, "https://www.imo.org/en/ourwork/security/pages/piracy-reports-default.aspx")

    # click link to most recent report
    page.click(".table > tbody:nth-child(2) > tr:nth-child(1) > td:nth-child(1) > strong:nth-child(1) > a:nth-child(1)")
    page.pause()

    browser.close()

# MSCI provides alerts and advisories
# This checks both pages for active alerts/advisories
def msci_scrape(p: Playwright):
    browser, context, page = start_browser(p, "https://www.maritime.dot.gov/msci-advisories")

    # click links for active advisories
    while True:
        for link in page.locator(".view-display-id-block_msci_active > div:nth-child(1) > div:nth-child(1) > table:nth-child(1) > tbody:nth-child(2) > tr:nth-child(1) > td:nth-child(1) > a:nth-child(1)").all():
            if page.locator("#view-field-msci-status-table-column").text_content() == "Active":
                href = link.get_attribute("href")
                new_page = browser.new_page()
                new_page.goto("https://www.maritime.dot.gov/" + href)
                new_page.pause()

    # TODO: add functionality for checking alerts

def main():
    with sync_playwright() as p:
        # uncomment any scraper(s) below that you want to test
        #nga_piracy_scrape(p)
        #oni_scrape(p)
        #nga_nav_warnings_scrape(p)
        #imo_scrape(p)
        #msci_scrape(p)

if __name__ == "__main__":
    main()