import os
from dotenv import load_dotenv, find_dotenv

# Load .env from repo root even when running from /src
load_dotenv(find_dotenv())

load_dotenv('data_collector/.env')
class Config:
    """
    Configuration Settings for the Data Processor
    """