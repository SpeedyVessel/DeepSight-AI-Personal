from mscio_scraper import MSCIOScraper

#hijacking publisher's "publishing" flow for testing purposes
#Mock publisher should have the same named functions as rabbitmq,
#  but prints on publish
#should make it easier to intergrate when done
class MockPublisher:
    def publish(self, routing_key, message):
        print(f"\nParsed Publish Data {routing_key}")
        if routing_key == 'data.scraped':
            print(f"PDF URL: {message.get('pdf_url')}")
            print(f"Date: {message.get('pdf_date')}")
            print(f"Text length: {message.get('text_length')}")
            print(f"Preview:\n{message.get('full_text', '')[:300]}...")
            print("=" * 60)
        else:
            print(f"Message: {str(message)[:100]}...")
    
    def connect(self):
        pass
    
    class connection:
        @staticmethod
        def process_data_events():
            pass

if __name__ == "__main__":
    publisher = MockPublisher()
    scraper = MSCIOScraper(publisher)
    
    print("Scraping...\n")
    scraper.scrape(None)
    print("\nComplete!")