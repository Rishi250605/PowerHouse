import aiohttp
import asyncio
import json
from typing import List, Dict, Any, Optional
import logging

from config import Config

logger = logging.getLogger(__name__)

class OllamaClient:
    def __init__(self):
        self.config = Config()
        self.base_url = self.config.OLLAMA_BASE_URL
        self.session = None

    async def _get_session(self):
        """Get or create aiohttp session"""
        if not self.session:
            self.session = aiohttp.ClientSession(
                timeout=aiohttp.ClientTimeout(total=60)
            )
        return self.session

    async def close_session(self):
        """Close aiohttp session"""
        if self.session:
            await self.session.close()
            self.session = None

    async def check_model_availability(self, model_name: str) -> bool:
        """Check if a model is available in Ollama"""
        try:
            session = await self._get_session()
            async with session.get(f"{self.base_url}/api/tags") as response:
                if response.status == 200:
                    data = await response.json()
                    available_models = [model['name'] for model in data.get('models', [])]
                    return model_name in available_models
                return False
        except Exception as e:
            logger.error(f"Error checking model availability: {e}")
            return False

    async def generate_response(self, prompt: str, system_prompt: str = "", model: str = "llama3.2:latest") -> str:
        """Generate text response using Ollama"""
        try:
            session = await self._get_session()
            
            payload = {
                "model": model,
                "prompt": prompt,
                "system": system_prompt,
                "stream": False,
                "options": {
                    "temperature": 0.7,
                    "top_p": 0.9,
                    "top_k": 40
                }
            }
            
            async with session.post(
                f"{self.base_url}/api/generate",
                json=payload,
                headers={"Content-Type": "application/json"}
            ) as response:
                
                if response.status == 200:
                    data = await response.json()
                    return data.get('response', 'No response generated')
                else:
                    error_text = await response.text()
                    logger.error(f"Ollama API error: {response.status} - {error_text}")
                    return f"Error generating response (Status: {response.status})"
                    
        except Exception as e:
            logger.error(f"Error generating response: {e}")
            return f"Error: Could not connect to Ollama. Make sure Ollama is running and the model '{model}' is installed."

    async def generate_embeddings(self, text: str, model: str = "nomic-embed-text") -> List[float]:
        """Generate embeddings using Ollama"""
        try:
            session = await self._get_session()
            
            payload = {
                "model": model,
                "prompt": text
            }
            
            async with session.post(
                f"{self.base_url}/api/embeddings",
                json=payload,
                headers={"Content-Type": "application/json"}
            ) as response:
                
                if response.status == 200:
                    data = await response.json()
                    return data.get('embedding', [])
                else:
                    error_text = await response.text()
                    logger.error(f"Ollama embeddings error: {response.status} - {error_text}")
                    return []
                    
        except Exception as e:
            logger.error(f"Error generating embeddings: {e}")
            return []

    async def pull_model(self, model_name: str) -> bool:
        """Pull a model from Ollama registry"""
        try:
            session = await self._get_session()
            
            payload = {"name": model_name}
            
            async with session.post(
                f"{self.base_url}/api/pull",
                json=payload,
                headers={"Content-Type": "application/json"}
            ) as response:
                
                if response.status == 200:
                    logger.info(f"Successfully pulled model: {model_name}")
                    return True
                else:
                    error_text = await response.text()
                    logger.error(f"Error pulling model {model_name}: {response.status} - {error_text}")
                    return False
                    
        except Exception as e:
            logger.error(f"Error pulling model {model_name}: {e}")
            return False

    async def list_models(self) -> List[str]:
        """List available models in Ollama"""
        try:
            session = await self._get_session()
            
            async with session.get(f"{self.base_url}/api/tags") as response:
                if response.status == 200:
                    data = await response.json()
                    return [model['name'] for model in data.get('models', [])]
                return []
                
        except Exception as e:
            logger.error(f"Error listing models: {e}")
            return []