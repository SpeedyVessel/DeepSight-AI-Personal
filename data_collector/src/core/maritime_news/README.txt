This module implements a Playwright-based scraper for the Maritime Executive – Piracy News page:

	Index URL: https://maritime-executive.com/piracy-news

Source tag used in records: MARITIME_EXEC_PIRACY_NEWS

The scraper:

Visits the piracy news listing page and collects links to the latest articles.

Opens each article and extracts:

	Title

	Published date (from meta tags, JSON-LD, or header text)

	Short summary (from meta description or first paragraph)

	Full body text (from multiple possible article-body containers)

	Cleans boilerplate (e.g., “PUBLISHED … BY THE MARITIME EXECUTIVE” headers).

	Writes the article text to a .txt file under DATA_DIR/txt.

	Wraps the extracted fields into a normalized dictionary and passes it through the shared BaseScraper pipeline:

	Deduplication via content hashing

	Optional publishing to RabbitMQ

	Hash persistence for change detection

The scraper is functional and will emit structured records for new or changed piracy articles.

Output Fields

Each emitted article record includes at least:

	href – article URL

	title – cleaned article title

	source – "MARITIME_EXEC_PIRACY_NEWS"

	timestamp – scraper run timestamp

	published_date – ISO date if detected

	summary – short text summary

	text – cleaned full article body (if available)

	lat – currently None

	lon – currently None

	txt_path – path to the saved .txt file

Latitude/longitude are intentionally left as None for now. The scraper does not attempt to geocode locations from the article text.

To make these records fully geo-aware, a downstream component will need to:

	Extract location mentions from summary/text (e.g., via NLP or regex on known area names), and/or

	Resolve those locations to coordinates using a separate geocoding or maritime GIS service.

How to Run (Local Test)

The module includes a simple local test runner that bypasses RabbitMQ and only prints a summary of the run:

	python -m <your_package_path>.mar_ex_piracy

This will:

Scrape up to max_articles (default is 8; test runner uses 2).

Save article text files to DATA_DIR/txt.

Log what was emitted.

Return a small summary dict like {"count_emitted": N, "items": N}.

In production, this scraper is intended to be run via the shared BaseScraper/RabbitMQ pipeline, where emitted records are published to the rest of the DeepSight system.
