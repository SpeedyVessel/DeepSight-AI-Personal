import logging
logging.basicConfig(level=logging.INFO)

from src.core.maritime_exec import Scraper_MarEx_Piracy

# minimal stand-in so BaseScraper calls don't blow up
class NullPublisher:
    def publish(self, *_args, **_kwargs):
        # print to prove we "published" without RMQ
        # e.g., print("[null-pub]", _args, _kwargs)
        pass

    def connect(self):  # used by _run health check
        pass

    @property
    def connection(self):
        class _C:
            def process_data_events(self):  # used by _run health check
                pass
        return _C()

if __name__ == "__main__":
    s = Scraper_MarEx_Piracy(max_articles=1)
    s.publisher = NullPublisher()  # <-- inject the stub
    print(s.scrape_website())
