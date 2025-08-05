import asyncio
import re
from typing import List, Dict, Any, Optional
import logging
from datetime import datetime

from agents.news_scraper import NewsScraperAgent
from agents.rag_manager import RAGManager
from agents.company_matcher import CompanyMatcher
from models.ollama_client import OllamaClient
from config import Config

logger = logging.getLogger(__name__)

class ChatAgent:
    def __init__(self, model_tier: str = "Day-to-day"):
        self.config = Config()
        self.model_tier = model_tier
        self.model_name = self.config.MODELS[model_tier]
        self.ollama_client = OllamaClient()
        self.rag_manager = RAGManager()
        self.company_matcher = CompanyMatcher()
        
        # Chat patterns
        self.greeting_patterns = [
            r'\b(hi|hello|hey|greetings|good\s+(morning|afternoon|evening))\b',
            r'\bhow\s+are\s+you\b',
            r'\bwhat\'?s\s+up\b'
        ]
        
        self.news_patterns = [
            r'\b(news|updates?|information|latest|recent)\b.*\b(about|on|regarding)\b',
            r'\btell\s+me\s+about\b',
            r'\bwhat.*happened.*with\b',
            r'\bany.*news.*about\b'
        ]

    def check_ollama_status(self) -> bool:
        """Check if Ollama is running and model is available"""
        try:
            return asyncio.run(self.ollama_client.check_model_availability(self.model_name))
        except:
            return False

    def is_greeting(self, message: str) -> bool:
        """Check if message is a greeting"""
        message_lower = message.lower()
        return any(re.search(pattern, message_lower) for pattern in self.greeting_patterns)

    def extract_companies(self, message: str) -> List[str]:
        """Extract company names from message"""
        # Use the company matcher to find companies
        companies = self.company_matcher.find_companies_in_text(message)
        
        # Also check for company-related keywords
        if not companies:
            # Look for patterns that might indicate company interest
            company_indicators = [
                r'\b([A-Z][a-z]+(?:\s+[A-Z][a-z]+)*)\s+(stock|shares|company|corp|inc|ltd)\b',
                r'\b(stock|shares)\s+of\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+)*)\b'
            ]
            
            for pattern in company_indicators:
                matches = re.findall(pattern, message, re.IGNORECASE)
                for match in matches:
                    company_name = match[0] if isinstance(match, tuple) else match
                    companies.append(company_name.strip())
        
        return list(set(companies))  # Remove duplicates

    def is_news_request(self, message: str) -> bool:
        """Check if message is requesting news"""
        message_lower = message.lower()
        return any(re.search(pattern, message_lower) for pattern in self.news_patterns)

    async def handle_greeting(self, message: str) -> Dict[str, Any]:
        """Handle greeting messages"""
        greetings = [
            "Hello! I'm your Smart News Chatbot 📰",
            "Hi there! I'm here to help you get the latest company news.",
            "Hey! Ask me about any company's recent news and I'll find it for you.",
            "Greetings! I can help you stay updated with company news and developments."
        ]
        
        import random
        greeting = random.choice(greetings)
        
        return {
            'content': f"{greeting}\n\n**What I can do:**\n- Get latest news about any company\n- Search multiple companies at once\n- Chat and answer general questions\n\n**Try asking:** \"What's the latest news about Apple?\" or \"Tell me about Tesla and Microsoft\"",
            'sources': []
        }

    async def handle_general_chat(self, message: str, output_style: str) -> Dict[str, Any]:
        """Handle general chat messages using LLM"""
        try:
            system_prompt = f"""You are a helpful and friendly news chatbot. You specialize in providing company news but can also engage in general conversation. 

Current context: The user is asking a general question, not specifically about company news.

Response style: {output_style}

Keep your response helpful, concise, and engaging. If the user seems to be asking about a company indirectly, suggest they ask for news about that company."""

            response = await self.ollama_client.generate_response(
                prompt=message,
                system_prompt=system_prompt,
                model=self.model_name
            )
            
            return {
                'content': response,
                'sources': []
            }
            
        except Exception as e:
            logger.error(f"Error in general chat: {e}")
            return {
                'content': "I'm sorry, I'm having trouble processing your message right now. Could you try asking about company news instead?",
                'sources': []
            }

    async def handle_news_request(self, message: str, companies: List[str], output_style: str, max_articles: int, days_back: int) -> Dict[str, Any]:
        """Handle news requests for companies"""
        try:
            if not companies:
                return {
                    'content': "I couldn't identify any specific companies in your message. Could you please mention the company name you'd like news about? For example: 'Tell me about Apple news' or 'What's happening with Tesla?'",
                    'sources': []
                }
            
            # Get news for companies
            async with NewsScraperAgent() as scraper:
                company_news = await scraper.get_multiple_companies_news(
                    companies=companies,
                    max_articles=max_articles,
                    days_back=days_back
                )
            
            # Store articles in vector database
            all_sources = []
            for company, articles in company_news.items():
                if articles:
                    await self.rag_manager.add_articles_to_vector_store(articles, company)
                    # Collect sources for response
                    for article in articles[:3]:  # Limit sources shown
                        all_sources.append({
                            'title': article['title'],
                            'url': article['url'],
                            'source': article.get('source', 'Unknown'),
                            'company': company
                        })
            
            # Retrieve relevant content using RAG
            relevant_docs = []
            for company in companies:
                docs = await self.rag_manager.retrieve_relevant_articles(
                    query=message,
                    company=company,
                    n_results=3
                )
                relevant_docs.extend(docs)
            
            # Generate response using retrieved content
            if relevant_docs:
                context = self._prepare_context_from_docs(relevant_docs, companies)
                response = await self._generate_news_summary(
                    context=context,
                    companies=companies,
                    output_style=output_style,
                    user_query=message
                )
            else:
                response = f"I couldn't find recent news about {', '.join(companies)}. This might be because:\n- No recent articles were found\n- The companies might not be recognized\n- There might be connectivity issues\n\nTry checking the company name spelling or ask about a different company."
            
            return {
                'content': response,
                'sources': all_sources
            }
            
        except Exception as e:
            logger.error(f"Error handling news request: {e}")
            return {
                'content': f"I encountered an error while fetching news for {', '.join(companies)}. Please try again later or with a different company.",
                'sources': []
            }

    def _prepare_context_from_docs(self, docs: List[Dict[str, Any]], companies: List[str]) -> str:
        """Prepare context string from retrieved documents"""
        context_parts = []
        
        for company in companies:
            company_docs = [doc for doc in docs if doc['metadata'].get('company', '').lower() == company.lower()]
            
            if company_docs:
                context_parts.append(f"\n=== {company.upper()} NEWS ===")
                for doc in company_docs[:3]:  # Limit to top 3 docs per company
                    context_parts.append(f"\nSource: {doc['metadata'].get('source', 'Unknown')}")
                    context_parts.append(f"Title: {doc['metadata'].get('title', 'Untitled')}")
                    context_parts.append(f"Content: {doc['content'][:500]}...")  # Limit content length
                    context_parts.append("---")
        
        return '\n'.join(context_parts)

    async def _generate_news_summary(self, context: str, companies: List[str], output_style: str, user_query: str) -> str:
        """Generate news summary using LLM"""
        try:
            style_config = self.config.OUTPUT_STYLES.get(output_style, {})
            
            system_prompt = f"""You are a professional news analyst. Based on the provided news context, create a comprehensive summary about the requested companies.

Output Style: {output_style}
- Tone: {style_config.get('tone', 'professional')}
- Format: {style_config.get('format', 'paragraph')}
- Length: {style_config.get('length', 'detailed')}

Companies requested: {', '.join(companies)}
User query: {user_query}

Instructions:
1. Summarize the key news and developments for each company
2. Focus on the most recent and significant information
3. Maintain accuracy and avoid speculation
4. If multiple companies, organize information clearly
5. Use the specified tone and format
6. Don't mention that you're using provided context - present as if you're knowledgeable about the news

News Context:
{context}
"""

            user_prompt = f"Please provide a {output_style.lower()} about the recent news for {', '.join(companies)} based on the latest information available."
            
            response = await self.ollama_client.generate_response(
                prompt=user_prompt,
                system_prompt=system_prompt,
                model=self.model_name
            )
            
            return response
            
        except Exception as e:
            logger.error(f"Error generating news summary: {e}")
            return f"I found news about {', '.join(companies)} but had trouble summarizing it. Please check the sources below for details."

    async def process_message(self, message: str, output_style: str, max_articles: int, days_back: int) -> Dict[str, Any]:
        """Main message processing method"""
        try:
            message = message.strip()
            
            # Handle greetings
            if self.is_greeting(message):
                return await self.handle_greeting(message)
            
            # Extract companies from message
            companies = self.extract_companies(message)
            
            # Handle news requests
            if companies or self.is_news_request(message):
                # If no companies found but it seems like a news request, try to help
                if not companies and self.is_news_request(message):
                    suggested_companies = self.company_matcher.suggest_companies(message)
                    if suggested_companies:
                        suggestion_text = f"I think you might be asking about: {', '.join(suggested_companies[:3])}. "
                        suggestion_text += "Please specify the company name clearly, for example: 'Tell me about Apple news'"
                        return {
                            'content': suggestion_text,
                            'sources': []
                        }
                
                return await self.handle_news_request(
                    message=message,
                    companies=companies,
                    output_style=output_style,
                    max_articles=max_articles,
                    days_back=days_back
                )
            
            # Handle general chat
            return await self.handle_general_chat(message, output_style)
            
        except Exception as e:
            logger.error(f"Error processing message: {e}")
            return {
                'content': "I'm sorry, I encountered an error processing your message. Please try again or ask about company news.",
                'sources': []
            }