import requests
from bs4 import BeautifulSoup
from typing import Any
from datetime import datetime, timezone
import json
import re
from base_scraper import BaseScraper
import PyPDF2
from io import BytesIO

#Scraper for MSC IO Website
class MSCIOScraper(BaseScraper):
    # The 2026 reports url
    def __init__(self, publisher):
        super().__init__(
            url="https://www.mscio.eu/folder/documents/WEEKLY%20THREAT%20ASSESSMENT%202026/",
            publisher=publisher
        )
        self.base_url = "https://www.mscio.eu"
    
    def scrape_website(self) -> dict[str, Any]:
        """Scrape webite for PDFs."""
        # Currently just pulls the latest. Logic needs added to
        # look historically and pull based on Geo. It is going to be
        #a balacing act of only keeping what is needed, but keeping enough
        #so that we are not checking reports we checked already just due
        #to them not being near the current geos
        #I might be able to get something working off of a last
        #seen report date and only storing the date, and drop the date when new routes/geos
        #are added setting back to null, otherwise, check everything on null, 
        # or stop at last pulled report date.
        # the "crawl" logic might need to vary site to site
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
        }
        
        response = requests.get(self.url, headers=headers, timeout=30)
        response.raise_for_status()
        
        soup = BeautifulSoup(response.text, 'html.parser')
        
        # Find the table with reports
        table = soup.find('table')
        
        if not table:
            self.logger.error("No table found on page")
            return {'source': 'MSCIO', 'error': 'No table found'}
        
        # Get first row (most recent report)
        # logic will need adjusted to "crawl" reports.
        rows = table.find_all('tr')
        
        piracy_pdf = None
        
        for row in rows[1:]:
            cols = row.find_all('td')
            if len(cols) >= 2:
                link = cols[0].find('a')
                if link:
                    pdf_url = link.get('href')
                    pdf_name = link.text.strip()
                    created = cols[1].text.strip()
                    
                    if pdf_url:
                        if not pdf_url.startswith('http'):
                            pdf_url = f"{self.base_url}{pdf_url}"
                        
                        piracy_pdf = {
                            'url': pdf_url,
                            'name': pdf_name,
                            'created': created
                        }
                        #break after grabbing latest.
                        #Logic for check if should continue will
                        #need added here.
                        break
        
        #Debugging logging
        if piracy_pdf:
            self.logger.info(f"Found PDF: {piracy_pdf['name']}")
            self.logger.info(f"Created: {piracy_pdf['created']}")
        else:
            self.logger.error("No PDF links found")
        
        return {
            'source': 'MSCIO',
            'scraped_at': datetime.now(timezone.utc).isoformat(),
            'latest_report': piracy_pdf
        }
    
    def parse_content(self, data: dict) -> str:
        """Download PDF and extract/prime for parsing text."""
        
        latest_report = data.get('latest_report')
        
        if not latest_report:
            self.logger.error("No report found")
            return json.dumps({'error': 'No report'})
        
        pdf_url = latest_report['url']
        
        try:
            #Download
            self.logger.info(f"Downloading PDF from {pdf_url}")
            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
            }
            pdf_response = requests.get(pdf_url, headers=headers, timeout=60)
            pdf_response.raise_for_status()
            
            # get text
            pdf_file = BytesIO(pdf_response.content)
            pdf_reader = PyPDF2.PdfReader(pdf_file)
            
            full_text = ""
            for page_num in range(len(pdf_reader.pages)):
                page = pdf_reader.pages[page_num]
                full_text += page.extract_text() + "\n\n"
            
            self.logger.info(f"Extracted {len(full_text)} characters from PDF")
            
            # Hash txt
            self.hash_scraped_data(full_text)
            
            # Check Hash
            if self.is_new_hash():
                self.logger.info("New MSCIO report detected")
                
                # publish
                self.publish_site_data({
                    'source': 'MSCIO',
                    'report_name': latest_report['name'],
                    'pdf_url': pdf_url,
                    'created_date': latest_report['created'],
                    'full_text': full_text[:1000],#currently limiting text for dev
                    'text_length': len(full_text),
                    'scraped_at': data['scraped_at']
                })
                
                self.publish_updated_hash()
            else:
                self.logger.info("No new report - hash matches")
            
            return json.dumps({
                'report_name': latest_report['name'],
                'pdf_url': pdf_url,
                'text_length': len(full_text),
                'preview': full_text[:500]
            })
            
        except Exception as e:
            self.logger.error(f"Failed to process PDF: {e}")
            import traceback
            traceback.print_exc()
            return json.dumps({'error': str(e)})