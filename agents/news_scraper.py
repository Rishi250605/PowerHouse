import asyncio
import aiohttp
import feedparser
import requests
from bs4 import BeautifulSoup
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional
import logging
import time
import re
from urllib.parse import urljoin, urlparse
import json

from config import Config
from utils.text_processor import TextProcessor
from utils.source_validator import SourceValidator

logger = logging.getLogger(__name__)

class NewsScraperAgent:
    def __init__(self):
        self.config = Config()
        self.text_processor = TextProcessor()
        self.source_validator = SourceValidator()
        self.session = None
        
    async def __aenter__(self):
        """Async context manager entry"""
        self.session = aiohttp.ClientSession(
            timeout=aiohttp.ClientTimeout(total=self.config.REQUEST_TIMEOUT),
            headers={
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
            }
        )
        return self
        
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit"""
        if self.session:
            await self.session.close()

    def search_google_news(self, company: str, days_back: int = 7) -> List[Dict[str, Any]]:
        """Search Google News RSS for company news"""
        articles = []
        try:
            # Google News RSS search
            search_url = f"https://news.google.com/rss/search?q={company}&hl=en-US&gl=US&ceid=US:en"
            
            response = requests.get(search_url, timeout=self.config.REQUEST_TIMEOUT)
            response.raise_for_status()
            
            feed = feedparser.parse(response.content)
            
            cutoff_date = datetime.now() - timedelta(days=days_back)
            
            for entry in feed.entries[:self.config.MAX_ARTICLES_PER_COMPANY]:
                try:
                    # Parse published date
                    pub_date = datetime(*entry.published_parsed[:6])
                    
                    if pub_date >= cutoff_date:
                        article = {
                            'title': entry.title,
                            'url': entry.link,
                            'published': pub_date,
                            'source': self._extract_source_from_url(entry.link),
                            'summary': entry.get('summary', ''),
                            'company': company
                        }
                        articles.append(article)
                        
                except Exception as e:
                    logger.warning(f"Error parsing RSS entry: {e}")
                    continue
                    
        except Exception as e:
            logger.error(f"Error searching Google News for {company}: {e}")
            
        return articles

    async def scrape_article_content(self, url: str) -> Optional[str]:
        """Scrape full article content from URL"""
        if not self.session:
            return None
            
        try:
            async with self.session.get(url) as response:
                if response.status != 200:
                    return None
                    
                html = await response.text()
                soup = BeautifulSoup(html, 'html.parser')
                
                # Remove unwanted elements
                for element in soup(['script', 'style', 'nav', 'header', 'footer', 'aside']):
                    element.decompose()
                
                # Try to find main content using common selectors
                content_selectors = [
                    'article',
                    '.article-body',
                    '.story-body',
                    '.entry-content',
                    '.post-content',
                    '.content',
                    'main',
                    '.main-content'
                ]
                
                content = None
                for selector in content_selectors:
                    element = soup.select_one(selector)
                    if element:
                        content = element.get_text(strip=True)
                        break
                
                if not content:
                    # Fallback: get all paragraph text
                    paragraphs = soup.find_all('p')
                    content = ' '.join([p.get_text(strip=True) for p in paragraphs])
                
                return self.text_processor.clean_text(content) if content else None
                
        except Exception as e:
            logger.warning(f"Error scraping {url}: {e}")
            return None

    async def get_company_news(self, company: str, max_articles: int = 10, days_back: int = 7) -> List[Dict[str, Any]]:
        """Get comprehensive news for a company"""
        all_articles = []
        
        # Search Google News
        rss_articles = self.search_google_news(company, days_back)
        all_articles.extend(rss_articles)
        
        # Scrape full content for articles
        enhanced_articles = []
        for article in all_articles[:max_articles]:
            if self.source_validator.is_reliable_source(article['url']):
                # Add delay to be respectful
                await asyncio.sleep(self.config.REQUEST_DELAY)
                
                full_content = await self.scrape_article_content(article['url'])
                if full_content:
                    article['content'] = full_content
                    article['content_length'] = len(full_content)
                    enhanced_articles.append(article)
        
        # Sort by publication date (newest first)
        enhanced_articles.sort(key=lambda x: x['published'], reverse=True)
        
        logger.info(f"Retrieved {len(enhanced_articles)} articles for {company}")
        return enhanced_articles

    def _extract_source_from_url(self, url: str) -> str:
        """Extract source name from URL"""
        try:
            domain = urlparse(url).netloc
            # Remove 'www.' and get main domain
            domain = domain.replace('www.', '')
            return domain
        except:
            return "Unknown"

    async def get_multiple_companies_news(self, companies: List[str], max_articles: int = 10, days_back: int = 7) -> Dict[str, List[Dict[str, Any]]]:
        """Get news for multiple companies"""
        results = {}
        
        for company in companies:
            try:
                news = await self.get_company_news(company, max_articles, days_back)
                results[company] = news
                logger.info(f"Retrieved {len(news)} articles for {company}")
            except Exception as e:
                logger.error(f"Error getting news for {company}: {e}")
                results[company] = []
        
        return results