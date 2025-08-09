"""
Base model interface for LLM providers
"""
from abc import ABC, abstractmethod
from typing import Dict, Any, List, Optional
from dataclasses import dataclass
import os


@dataclass
class ModelResponse:
    """Standardized response from any model provider"""
    content: str
    usage: Optional[Dict[str, Any]] = None
    model: Optional[str] = None
    finish_reason: Optional[str] = None


@dataclass 
class ModelConfig:
    """Configuration for model providers"""
    provider: str
    model_name: str
    api_key: str
    max_tokens: int = 4000
    temperature: float = 0.3
    timeout: int = 60


class BaseLLMProvider(ABC):
    """Base interface for all LLM providers"""
    
    def __init__(self, config: ModelConfig):
        self.config = config
        self.validate_config()
    
    @abstractmethod
    def validate_config(self) -> None:
        """Validate the configuration for this provider"""
        pass
    
    @abstractmethod
    async def generate(
        self, 
        prompt: str, 
        system_prompt: Optional[str] = None,
        **kwargs
    ) -> ModelResponse:
        """Generate a response from the model"""
        pass
    
    @abstractmethod
    async def generate_structured(
        self,
        prompt: str,
        schema: Dict[str, Any],
        system_prompt: Optional[str] = None,
        **kwargs
    ) -> ModelResponse:
        """Generate a structured response following a schema"""
        pass
    
    def _prepare_messages(
        self, 
        prompt: str, 
        system_prompt: Optional[str] = None
    ) -> List[Dict[str, str]]:
        """Prepare messages in a standard format"""
        messages = []
        
        if system_prompt:
            messages.append({
                "role": "system",
                "content": system_prompt
            })
        
        messages.append({
            "role": "user", 
            "content": prompt
        })
        
        return messages