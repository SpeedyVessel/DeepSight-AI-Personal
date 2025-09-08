FROM python:3.12-slim
WORKDIR /app

# Copy requirements FIRST (separate from your code)
COPY requirements.txt .
RUN pip install -r requirements.txt

# Copy your code LAST
COPY . .

CMD ["python", "src/scraper.py"]
