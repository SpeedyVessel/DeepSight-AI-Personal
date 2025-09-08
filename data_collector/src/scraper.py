import requests
from bs4 import BeautifulSoup
import time
import random

def scrape_with_retry(url, max_retries=3):
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
    }
    
    for attempt in range(max_retries):
        try:
            # Add random delay
            time.sleep(random.uniform(1, 2))
            
            response = requests.get(url, headers=headers, timeout=10)
            
            if response.status_code == 200:
                return response
            else:
                print(f"Attempt {attempt + 1}: Status {response.status_code}")
                
        except requests.exceptions.RequestException as e:
            print(f"Attempt {attempt + 1} failed: {e}")
    
    return None

# Use it
url = "https://www.metoc.navy.mil/"
response = scrape_with_retry(url)

if response:
    soup = BeautifulSoup(response.content, 'html.parser')
    print(soup.title.text if soup.title else "No title found")
else:
    print("Failed to scrape after all retries")


