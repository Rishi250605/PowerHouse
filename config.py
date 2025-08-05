import os
from pathlib import Path

class Config:
    # Base paths
    BASE_DIR = Path(__file__).parent
    DATA_DIR = BASE_DIR / "data"
    CHROMA_DB_DIR = DATA_DIR / "chroma_db"
    
    # Ollama configuration
    OLLAMA_BASE_URL = "http://localhost:11434"
    
    # Model configurations
    MODELS = {
        "Fastest": "llama3.2:latest",
        "Day-to-day": "llama3.2:latest",
        "Advanced": "deepseek-r1:14b"
    }
    
    # Embedding model
    EMBEDDING_MODEL = "nomic-embed-text"
    
    # News scraping configuration
    MAX_ARTICLES_PER_COMPANY = 10
    NEWS_SEARCH_DAYS = 7
    REQUEST_TIMEOUT = 30
    REQUEST_DELAY = 1  # Delay between requests in seconds
    
    # News sources
    NEWS_SOURCES = [
        "reuters.com",
        "cnbc.com",
        "finance.yahoo.com",
        "bloomberg.com",
        "marketwatch.com",
        "wsj.com",
        "ft.com",
        "businessinsider.com"
    ]
    
    # Search engines for news
    SEARCH_ENGINES = [
        "https://news.google.com/rss/search",
        "https://www.bing.com/news/search"
    ]
    
    # Output styles
    OUTPUT_STYLES = {
        "Formal business summary": {
            "tone": "professional",
            "format": "paragraph",
            "length": "detailed"
        },
        "Casual conversation style": {
            "tone": "conversational",
            "format": "narrative",
            "length": "moderate"
        },
        "Quick bullet points": {
            "tone": "concise",
            "format": "bullets",
            "length": "brief"
        }
    }
    
    # Company matching
    FUZZY_MATCH_THRESHOLD = 80
    
    # Known companies (can be expanded)
    KNOWN_COMPANIES = [
        "Apple", "Microsoft", "Google", "Amazon", "Tesla", "Meta", "Netflix",
        "Nvidia", "Intel", "AMD", "IBM", "Oracle", "Salesforce", "Adobe",
        "Zoom", "Spotify", "Twitter", "LinkedIn", "Uber", "Airbnb",
        "PayPal", "Square", "Stripe", "Coinbase", "Robinhood"
    ]
    
    @classmethod
    def ensure_directories(cls):
        """Ensure required directories exist"""
        cls.DATA_DIR.mkdir(exist_ok=True)
        cls.CHROMA_DB_DIR.mkdir(exist_ok=True)