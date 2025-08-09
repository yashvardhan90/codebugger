"""
Model providers for multi-agent debugging system
"""
from .base_model import BaseLLMProvider, ModelResponse, ModelConfig

# Conditional imports to handle missing dependencies
ClaudeProvider = None
OpenAIProvider = None
GoogleProvider = None
ModelFactory = None

try:
    from .claude_provider import ClaudeProvider
except ImportError:
    pass

try:
    from .openai_provider import OpenAIProvider
except ImportError:
    pass

try:
    from .google_provider import GoogleProvider
except ImportError:
    pass

try:
    from .model_factory import ModelFactory
except ImportError:
    pass

__all__ = [
    "BaseLLMProvider",
    "ModelResponse", 
    "ModelConfig",
    "ClaudeProvider",
    "OpenAIProvider",
    "GoogleProvider",
    "ModelFactory"
]