## Abstract Base Scraper
- This class handles common functionality that scrapers for each site will need
    - MGRS Grid to lat/lon conversion (and vice versa)
    - Hashing of scraped data to see if data has changed since the last scrape
    - Verification of hashes to ensure hash from database was valid
    - Publishing data scraped from websites
    - Publishing hashes to update hash/timestamp in db
    - Printing of data scraped and hashes to local files for easy review

- To implement this class you will need to extend it and implement the scrape_website() and parse_content() methods
- Suggested to add a new file inside the `core/` folder for each website you intended to get data from. 
- Inside `core/meteo/` you can see examples of hitting a public api for a website
- Inside `core/working_piracy_scapers/` you can see examples of using a Playwright headless browser to scrape data from a website. 

- After implementing a new scraper you will need to update `main.py`
    - Add a publisher to publish the new data.  Each website or api call is giving data in different formats, it will need to be parsed differently in `data_processor` to store it and pass it to `rag_sqlite_app`. 
    - Instantiate a new base_scraper class that you implemented
    - Add RMQ receiver handlers for the sites hashes.
        - This is the `hash_response_yourscraper`: `yourscraper.response_key` so that each instance of the base scraper will only check it's own hashes.  
    - Add the new handler to your handlers dictionary. 
        - You can refer to `shared/rmq_client/README.md` for general receiver set up info
        - This implementation is slightly different since we're calling a classes specific method, which is why the extra steps are needed here.  The `.response_key` handles setting up a unique response key and routing to that classes handle hash method.  