"""
Factory for creating LLM provider instances
"""
import os
import yaml
from typing import Dict, Any
from .base_model import BaseLLMProvider, ModelConfig
from .claude_provider import ClaudeProvider
from .openai_provider import OpenAIProvider
from .google_provider import GoogleProvider


class ModelFactory:
    """Factory class for creating LLM provider instances"""
    
    PROVIDERS = {
        "claude": ClaudeProvider,
        "openai": OpenAIProvider,
        "google": GoogleProvider
    }
    
    @classmethod
    def create_provider(cls, config_path: str = "config.yaml") -> BaseLLMProvider:
        """Create an LLM provider based on configuration"""
        
        # Load configuration
        with open(config_path, 'r') as f:
            config = yaml.safe_load(f)
        
        provider_name = config["model_provider"]
        if provider_name not in cls.PROVIDERS:
            raise ValueError(f"Unknown provider: {provider_name}")
        
        model_config = config["models"][provider_name]
        
        # Get API key from environment
        api_key = os.getenv(model_config["api_key_env"])
        if not api_key:
            raise ValueError(f"API key not found in environment: {model_config['api_key_env']}")
        
        # Create model configuration
        model_cfg = ModelConfig(
            provider=provider_name,
            model_name=model_config["model_name"],
            api_key=api_key,
            max_tokens=model_config.get("max_tokens", 4000),
            temperature=model_config.get("temperature", 0.3)
        )
        
        # Create and return provider instance
        provider_class = cls.PROVIDERS[provider_name]
        return provider_class(model_cfg)
    
    @classmethod
    def create_custom_provider(
        self, 
        provider_name: str, 
        model_name: str, 
        api_key: str,
        **kwargs
    ) -> BaseLLMProvider:
        """Create a provider with custom configuration"""
        
        if provider_name not in self.PROVIDERS:
            raise ValueError(f"Unknown provider: {provider_name}")
        
        model_cfg = ModelConfig(
            provider=provider_name,
            model_name=model_name,
            api_key=api_key,
            **kwargs
        )
        
        provider_class = self.PROVIDERS[provider_name]
        return provider_class(model_cfg)