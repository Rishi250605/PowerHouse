from typing import List, Set
from urllib.parse import urlparse
import re
import logging

logger = logging.getLogger(__name__)

class SourceValidator:
    def __init__(self):
        # Trusted news sources
        self.trusted_domains = {
            'reuters.com',
            'cnbc.com',
            'finance.yahoo.com',
            'bloomberg.com',
            'marketwatch.com',
            'wsj.com',
            'ft.com',
            'businessinsider.com',
            'techcrunch.com',
            'theverge.com',
            'engadget.com',
            'arstechnica.com',
            'wired.com',
            'forbes.com',
            'fortune.com',
            'cnn.com',
            'bbc.com',
            'npr.org',
            'apnews.com',
            'axios.com',
            'politico.com'
        }
        
        # Domains to avoid
        self.unreliable_domains = {
            'blog.com',
            'wordpress.com',
            'medium.com',  # Unless specific publication
            'reddit.com',
            'facebook.com',
            'twitter.com',
            'instagram.com',
            'youtube.com'
        }
        
        # Keywords that indicate reliable business/financial content
        self.reliable_keywords = {
            'earnings', 'financial', 'investor', 'SEC', 'stock', 'market',
            'quarterly', 'revenue', 'profit', 'merger', 'acquisition',
            'IPO', 'dividend', 'analyst', 'forecast'
        }

    def is_reliable_source(self, url: str) -> bool:
        """Check if a URL is from a reliable news source"""
        try:
            parsed_url = urlparse(url)
            domain = parsed_url.netloc.lower()
            
            # Remove 'www.' prefix
            domain = domain.replace('www.', '')
            
            # Check if domain is in trusted list
            if any(trusted in domain for trusted in self.trusted_domains):
                return True
            
            # Check if domain is in unreliable list
            if any(unreliable in domain for unreliable in self.unreliable_domains):
                return False
            
            # Check for business/financial news indicators in URL
            url_lower = url.lower()
            if any(keyword in url_lower for keyword in self.reliable_keywords):
                return True
            
            # Additional checks for legitimate news domains
            if self._looks_like_news_domain(domain):
                return True
                
            return False
            
        except Exception as e:
            logger.warning(f"Error validating source {url}: {e}")
            return False

    def _looks_like_news_domain(self, domain: str) -> bool:
        """Check if domain looks like a legitimate news source"""
        # Check for news-related keywords in domain
        news_indicators = ['news', 'times', 'post', 'journal', 'herald', 'tribune', 'gazette']
        
        if any(indicator in domain for indicator in news_indicators):
            return True
        
        # Check for country-specific news domains
        country_tlds = ['.com', '.org', '.net', '.co.uk', '.ca', '.au', '.de', '.fr']
        if any(domain.endswith(tld) for tld in country_tlds):
            return True
            
        return False

    def validate_article_content(self, content: str, title: str = "") -> bool:
        """Validate if article content appears to be legitimate news"""
        if not content or len(content) < 100:
            return False
        
        # Check for minimum word count
        word_count = len(content.split())
        if word_count < 50:
            return False
        
        # Check for spam indicators
        spam_indicators = [
            'click here', 'buy now', 'limited time', 'act now',
            'free money', 'get rich', 'make money fast'
        ]
        
        content_lower = content.lower()
        spam_count = sum(1 for indicator in spam_indicators if indicator in content_lower)
        
        if spam_count > 2:
            return False
        
        # Check for legitimate news content indicators
        news_indicators = [
            'according to', 'reported', 'sources say', 'statement',
            'announced', 'confirmed', 'declined to comment',
            'spokesperson', 'official', 'analysts', 'experts'
        ]
        
        news_count = sum(1 for indicator in news_indicators if indicator in content_lower)
        
        # Article should have some news-like language
        return news_count > 0

    def get_source_credibility_score(self, url: str, content: str = "", title: str = "") -> float:
        """Get a credibility score (0-1) for a source"""
        try:
            score = 0.0
            
            # Domain credibility (0-0.6)
            if self.is_reliable_source(url):
                parsed_url = urlparse(url)
                domain = parsed_url.netloc.lower().replace('www.', '')
                
                if any(trusted in domain for trusted in ['reuters', 'bloomberg', 'wsj', 'ft']):
                    score += 0.6  # Highest tier sources
                elif any(trusted in domain for trusted in ['cnbc', 'marketwatch', 'yahoo']):
                    score += 0.5  # High tier sources
                else:
                    score += 0.3  # Moderate tier sources
            
            # Content quality (0-0.3)
            if content and self.validate_article_content(content, title):
                word_count = len(content.split())
                if word_count > 300:
                    score += 0.3
                elif word_count > 150:
                    score += 0.2
                else:
                    score += 0.1
            
            # URL structure (0-0.1)
            if '/business/' in url or '/finance/' in url or '/tech/' in url:
                score += 0.1
            
            return min(score, 1.0)
        
        except Exception as e:
            logger.warning(f"Error calculating credibility score for {url}: {e}")
            return 0.0

    def filter_reliable_sources(self, articles: List[dict]) -> List[dict]:
        """Filter articles to keep only reliable sources"""
        reliable_articles = []
        
        for article in articles:
            url = article.get('url', '')
            content = article.get('content', '')
            title = article.get('title', '')
            
            if self.is_reliable_source(url):
                credibility_score = self.get_source_credibility_score(url, content, title)
                article['credibility_score'] = credibility_score
                
                if credibility_score > 0.3:  # Minimum credibility threshold
                    reliable_articles.append(article)
        
        # Sort by credibility score
        reliable_articles.sort(key=lambda x: x.get('credibility_score', 0), reverse=True)
        
        return reliable_articles