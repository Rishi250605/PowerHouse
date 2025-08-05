from typing import List, Dict, Set
import re
from fuzzywuzzy import fuzz, process
import logging

from config import Config

logger = logging.getLogger(__name__)

class CompanyMatcher:
    def __init__(self):
        self.config = Config()
        
        # Extended company database with variations
        self.company_database = {
            # Tech Giants
            'Apple': ['Apple Inc', 'AAPL', 'Apple Computer'],
            'Microsoft': ['Microsoft Corp', 'MSFT', 'MS'],
            'Google': ['Alphabet', 'GOOGL', 'GOOG', 'Alphabet Inc'],
            'Amazon': ['Amazon.com', 'AMZN', 'AWS'],
            'Meta': ['Facebook', 'FB', 'Meta Platforms'],
            'Tesla': ['TSLA', 'Tesla Motors', 'Tesla Inc'],
            'Netflix': ['NFLX', 'Netflix Inc'],
            'Nvidia': ['NVDA', 'nVidia Corporation'],
            'Intel': ['INTC', 'Intel Corp'],
            'AMD': ['Advanced Micro Devices', 'AMD Inc'],
            
            # Other major companies
            'IBM': ['International Business Machines', 'Big Blue'],
            'Oracle': ['ORCL', 'Oracle Corp'],
            'Salesforce': ['CRM', 'Salesforce.com'],
            'Adobe': ['ADBE', 'Adobe Systems'],
            'Zoom': ['ZM', 'Zoom Video'],
            'Spotify': ['SPOT', 'Spotify Technology'],
            'Twitter': ['X', 'X Corp', 'TWTR'],
            'LinkedIn': ['LinkedIn Corp'],
            'Uber': ['Uber Technologies', 'UBER'],
            'Airbnb': ['ABNB', 'Airbnb Inc'],
            'PayPal': ['PYPL', 'PayPal Holdings'],
            'Square': ['Block', 'SQ', 'Block Inc'],
            'Stripe': ['Stripe Inc'],
            'Coinbase': ['COIN', 'Coinbase Global'],
            'Robinhood': ['HOOD', 'Robinhood Markets'],
            
            # Traditional companies
            'Walmart': ['WMT', 'Wal-Mart'],
            'JPMorgan': ['JPM', 'JP Morgan Chase', 'JPMorgan Chase'],
            'Johnson & Johnson': ['JNJ', 'J&J'],
            'Procter & Gamble': ['PG', 'P&G'],
            'Coca-Cola': ['KO', 'Coke', 'Coca Cola'],
            'Disney': ['DIS', 'Walt Disney', 'The Walt Disney Company'],
            'McDonald\'s': ['MCD', 'McDonalds'],
            'Nike': ['NKE', 'Nike Inc'],
            'Visa': ['V', 'Visa Inc'],
            'Mastercard': ['MA', 'MasterCard'],
        }
        
        # Create reverse lookup for variations
        self.variation_to_company = {}
        for company, variations in self.company_database.items():
            self.variation_to_company[company.lower()] = company
            for variation in variations:
                self.variation_to_company[variation.lower()] = company

    def find_companies_in_text(self, text: str) -> List[str]:
        """Find company names in text using various matching techniques"""
        companies = set()
        text_lower = text.lower()
        
        # Direct matching
        for company_key, canonical_name in self.variation_to_company.items():
            if company_key in text_lower:
                companies.add(canonical_name)
        
        # Pattern-based matching for stock symbols
        stock_pattern = r'\b[A-Z]{2,5}\b'
        potential_symbols = re.findall(stock_pattern, text)
        
        for symbol in potential_symbols:
            symbol_lower = symbol.lower()
            if symbol_lower in self.variation_to_company:
                companies.add(self.variation_to_company[symbol_lower])
        
        # Fuzzy matching for typos
        words = re.findall(r'\b[A-Za-z]+\b', text)
        for word in words:
            if len(word) > 3:  # Only check longer words
                best_match = process.extractOne(
                    word.lower(),
                    self.variation_to_company.keys(),
                    scorer=fuzz.ratio
                )
                
                if best_match and best_match[1] >= self.config.FUZZY_MATCH_THRESHOLD:
                    companies.add(self.variation_to_company[best_match[0]])
        
        return list(companies)

    def suggest_companies(self, text: str) -> List[str]:
        """Suggest possible companies based on partial matches"""
        suggestions = []
        text_lower = text.lower()
        
        # Look for partial matches
        for company_key, canonical_name in self.variation_to_company.items():
            if any(word in company_key for word in text_lower.split() if len(word) > 2):
                suggestions.append(canonical_name)
        
        # Remove duplicates and limit results
        return list(set(suggestions))[:5]

    def normalize_company_name(self, company_name: str) -> str:
        """Normalize company name to canonical form"""
        company_lower = company_name.lower().strip()
        
        if company_lower in self.variation_to_company:
            return self.variation_to_company[company_lower]
        
        # Fuzzy match as fallback
        best_match = process.extractOne(
            company_lower,
            self.variation_to_company.keys(),
            scorer=fuzz.ratio
        )
        
        if best_match and best_match[1] >= self.config.FUZZY_MATCH_THRESHOLD:
            return self.variation_to_company[best_match[0]]
        
        # Return original if no match found
        return company_name.title()

    def is_valid_company(self, company_name: str) -> bool:
        """Check if company name is in our database"""
        return company_name.lower() in self.variation_to_company

    def get_company_variations(self, company_name: str) -> List[str]:
        """Get all known variations of a company name"""
        canonical = self.normalize_company_name(company_name)
        return self.company_database.get(canonical, [canonical])