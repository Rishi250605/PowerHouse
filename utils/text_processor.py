import re
from typing import List
import logging

logger = logging.getLogger(__name__)

class TextProcessor:
    def __init__(self):
        self.chunk_size = 1000
        self.chunk_overlap = 200

    def clean_text(self, text: str) -> str:
        """Clean and normalize text"""
        if not text:
            return ""
        
        # Remove excessive whitespace
        text = re.sub(r'\s+', ' ', text)
        
        # Remove special characters but keep basic punctuation
        text = re.sub(r'[^\w\s\.\,\!\?\:\;\-\(\)]', '', text)
        
        # Remove URLs
        text = re.sub(r'http[s]?://(?:[a-zA-Z]|[0-9]|[$-_@.&+]|[!*\\(\\),]|(?:%[0-9a-fA-F][0-9a-fA-F]))+', '', text)
        
        # Remove email addresses
        text = re.sub(r'\S+@\S+', '', text)
        
        # Clean up extra spaces
        text = ' '.join(text.split())
        
        return text.strip()

    def chunk_text(self, text: str, chunk_size: int = None, overlap: int = None) -> List[str]:
        """Split text into overlapping chunks"""
        if not text:
            return []
            
        chunk_size = chunk_size or self.chunk_size
        overlap = overlap or self.chunk_overlap
        
        words = text.split()
        if len(words) <= chunk_size:
            return [text]
        
        chunks = []
        start = 0
        
        while start < len(words):
            end = start + chunk_size
            chunk_words = words[start:end]
            chunk_text = ' '.join(chunk_words)
            
            if len(chunk_text.strip()) > 0:
                chunks.append(chunk_text)
            
            if end >= len(words):
                break
                
            start = end - overlap
        
        return chunks

    def extract_sentences(self, text: str) -> List[str]:
        """Extract sentences from text"""
        if not text:
            return []
        
        # Simple sentence splitting
        sentences = re.split(r'[.!?]+', text)
        
        # Clean and filter sentences
        cleaned_sentences = []
        for sentence in sentences:
            sentence = sentence.strip()
            if len(sentence) > 10:  # Filter out very short sentences
                cleaned_sentences.append(sentence)
        
        return cleaned_sentences

    def extract_key_phrases(self, text: str, max_phrases: int = 10) -> List[str]:
        """Extract key phrases from text (simple implementation)"""
        if not text:
            return []
        
        # Convert to lowercase and split into words
        words = re.findall(r'\b[a-zA-Z]{3,}\b', text.lower())
        
        # Count word frequencies
        word_freq = {}
        for word in words:
            word_freq[word] = word_freq.get(word, 0) + 1
        
        # Get most frequent words (excluding common stop words)
        stop_words = {
            'the', 'and', 'or', 'but', 'in', 'on', 'at', 'to', 'for', 'of', 'with',
            'by', 'from', 'up', 'about', 'into', 'through', 'during', 'before',
            'after', 'above', 'below', 'over', 'under', 'again', 'further',
            'then', 'once', 'here', 'there', 'when', 'where', 'why', 'how',
            'all', 'any', 'both', 'each', 'few', 'more', 'other', 'some',
            'such', 'only', 'own', 'same', 'than', 'too', 'very', 'can',
            'will', 'just', 'should', 'now', 'said', 'would', 'could', 'get'
        }
        
        # Filter out stop words and get top phrases
        key_words = [
            word for word, freq in sorted(word_freq.items(), key=lambda x: x[1], reverse=True)
            if word not in stop_words and freq > 1
        ]
        
        return key_words[:max_phrases]

    def summarize_text(self, text: str, max_sentences: int = 3) -> str:
        """Create a simple extractive summary"""
        if not text:
            return ""
        
        sentences = self.extract_sentences(text)
        
        if len(sentences) <= max_sentences:
            return '. '.join(sentences) + '.'
        
        # Simple scoring: prefer sentences with more unique words
        sentence_scores = []
        for sentence in sentences:
            words = set(re.findall(r'\b[a-zA-Z]{3,}\b', sentence.lower()))
            score = len(words)
            sentence_scores.append((sentence, score))
        
        # Sort by score and take top sentences
        top_sentences = sorted(sentence_scores, key=lambda x: x[1], reverse=True)[:max_sentences]
        
        # Sort by original order
        original_order = []
        for sentence, _ in top_sentences:
            original_order.append((sentences.index(sentence), sentence))
        
        original_order.sort(key=lambda x: x[0])
        summary_sentences = [sentence for _, sentence in original_order]
        
        return '. '.join(summary_sentences) + '.'