import chromadb
from chromadb.config import Settings
import uuid
from typing import List, Dict, Any, Optional
from datetime import datetime
import logging
import json

from models.ollama_client import OllamaClient
from config import Config
from utils.text_processor import TextProcessor

logger = logging.getLogger(__name__)

class RAGManager:
    def __init__(self):
        self.config = Config()
        self.config.ensure_directories()
        self.text_processor = TextProcessor()
        self.ollama_client = OllamaClient()
        
        # Initialize ChromaDB
        self.chroma_client = chromadb.PersistentClient(
            path=str(self.config.CHROMA_DB_DIR),
            settings=Settings(anonymized_telemetry=False)
        )
        
        # Get or create collection
        self.collection = self.chroma_client.get_or_create_collection(
            name="company_news",
            metadata={"description": "Company news articles for RAG"}
        )

    async def embed_text(self, text: str) -> List[float]:
        """Generate embeddings using Ollama nomic model"""
        try:
            embeddings = await self.ollama_client.generate_embeddings(text)
            return embeddings
        except Exception as e:
            logger.error(f"Error generating embeddings: {e}")
            return []

    async def add_articles_to_vector_store(self, articles: List[Dict[str, Any]], company: str) -> bool:
        """Add news articles to vector database"""
        try:
            documents = []
            metadatas = []
            ids = []
            embeddings = []
            
            for article in articles:
                # Prepare document text
                doc_text = f"Title: {article['title']}\n\n"
                if article.get('summary'):
                    doc_text += f"Summary: {article['summary']}\n\n"
                if article.get('content'):
                    doc_text += f"Content: {article['content'][:2000]}..."  # Limit content length
                
                # Clean and chunk the text
                cleaned_text = self.text_processor.clean_text(doc_text)
                chunks = self.text_processor.chunk_text(cleaned_text)
                
                for i, chunk in enumerate(chunks):
                    if len(chunk.strip()) > 50:  # Only add substantial chunks
                        # Generate embedding
                        embedding = await self.embed_text(chunk)
                        if embedding:
                            doc_id = f"{company}_{article['url']}_{i}_{uuid.uuid4().hex[:8]}"
                            
                            documents.append(chunk)
                            embeddings.append(embedding)
                            ids.append(doc_id)
                            metadatas.append({
                                'company': company,
                                'title': article['title'],
                                'url': article['url'],
                                'source': article.get('source', 'Unknown'),
                                'published': article['published'].isoformat() if isinstance(article['published'], datetime) else str(article['published']),
                                'chunk_index': i,
                                'timestamp': datetime.now().isoformat()
                            })
            
            if documents:
                # Add to ChromaDB
                self.collection.add(
                    documents=documents,
                    embeddings=embeddings,
                    metadatas=metadatas,
                    ids=ids
                )
                
                logger.info(f"Added {len(documents)} document chunks for {company}")
                return True
            
        except Exception as e:
            logger.error(f"Error adding articles to vector store: {e}")
            return False
        
        return False

    async def retrieve_relevant_articles(self, query: str, company: str = None, n_results: int = 5) -> List[Dict[str, Any]]:
        """Retrieve relevant articles from vector database"""
        try:
            # Generate query embedding
            query_embedding = await self.embed_text(query)
            if not query_embedding:
                return []
            
            # Prepare where clause for filtering
            where_clause = {}
            if company:
                where_clause['company'] = company
            
            # Query the collection
            results = self.collection.query(
                query_embeddings=[query_embedding],
                n_results=n_results,
                where=where_clause if where_clause else None,
                include=['documents', 'metadatas', 'distances']
            )
            
            # Format results
            retrieved_docs = []
            if results['ids'] and results['ids'][0]:
                for i in range(len(results['ids'][0])):
                    doc = {
                        'content': results['documents'][0][i],
                        'metadata': results['metadatas'][0][i],
                        'distance': results['distances'][0][i],
                        'relevance_score': 1 - results['distances'][0][i]  # Convert distance to relevance
                    }
                    retrieved_docs.append(doc)
            
            logger.info(f"Retrieved {len(retrieved_docs)} relevant documents for query: {query}")
            return retrieved_docs
            
        except Exception as e:
            logger.error(f"Error retrieving articles: {e}")
            return []

    def get_company_statistics(self, company: str) -> Dict[str, Any]:
        """Get statistics about stored articles for a company"""
        try:
            results = self.collection.get(
                where={'company': company},
                include=['metadatas']
            )
            
            if not results['ids']:
                return {'total_chunks': 0, 'unique_articles': 0, 'sources': []}
            
            metadatas = results['metadatas']
            unique_urls = set()
            sources = set()
            
            for metadata in metadatas:
                unique_urls.add(metadata['url'])
                sources.add(metadata['source'])
            
            return {
                'total_chunks': len(results['ids']),
                'unique_articles': len(unique_urls),
                'sources': list(sources),
                'last_updated': max([m.get('timestamp', '') for m in metadatas])
            }
            
        except Exception as e:
            logger.error(f"Error getting company statistics: {e}")
            return {'total_chunks': 0, 'unique_articles': 0, 'sources': []}

    def cleanup_old_articles(self, days_old: int = 30):
        """Remove articles older than specified days"""
        try:
            cutoff_date = datetime.now() - timedelta(days=days_old)
            
            # Get all articles
            all_results = self.collection.get(include=['metadatas'])
            
            old_ids = []
            for i, metadata in enumerate(all_results['metadatas']):
                try:
                    timestamp = datetime.fromisoformat(metadata.get('timestamp', ''))
                    if timestamp < cutoff_date:
                        old_ids.append(all_results['ids'][i])
                except:
                    continue
            
            if old_ids:
                self.collection.delete(ids=old_ids)
                logger.info(f"Cleaned up {len(old_ids)} old article chunks")
                
        except Exception as e:
            logger.error(f"Error cleaning up old articles: {e}")