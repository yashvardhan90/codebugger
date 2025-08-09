"""
OpenAI provider implementation
"""
import json
from typing import Dict, Any, Optional
import openai
from .base_model import BaseLLMProvider, ModelResponse, ModelConfig


class OpenAIProvider(BaseLLMProvider):
    """OpenAI LLM provider"""
    
    def __init__(self, config: ModelConfig):
        super().__init__(config)
        self.client = openai.AsyncOpenAI(api_key=config.api_key)
    
    def validate_config(self) -> None:
        """Validate OpenAI-specific configuration"""
        if not self.config.api_key:
            raise ValueError("OpenAI API key is required")
        
        valid_models = ["gpt-4", "gpt-4o", "gpt-4-turbo", "gpt-3.5-turbo"]
        if not any(self.config.model_name.startswith(model) for model in valid_models):
            raise ValueError(f"Invalid OpenAI model: {self.config.model_name}")
    
    async def generate(
        self, 
        prompt: str, 
        system_prompt: Optional[str] = None,
        **kwargs
    ) -> ModelResponse:
        """Generate response using OpenAI"""
        try:
            messages = self._prepare_messages(prompt, system_prompt)
            
            response = await self.client.chat.completions.create(
                model=self.config.model_name,
                messages=messages,
                max_tokens=self.config.max_tokens,
                temperature=self.config.temperature,
                **kwargs
            )
            
            return ModelResponse(
                content=response.choices[0].message.content,
                usage={
                    "input_tokens": response.usage.prompt_tokens,
                    "output_tokens": response.usage.completion_tokens,
                    "total_tokens": response.usage.total_tokens
                },
                model=response.model,
                finish_reason=response.choices[0].finish_reason
            )
            
        except Exception as e:
            raise RuntimeError(f"OpenAI API error: {str(e)}")
    
    async def generate_structured(
        self,
        prompt: str,
        schema: Dict[str, Any],
        system_prompt: Optional[str] = None,
        **kwargs
    ) -> ModelResponse:
        """Generate structured response with JSON schema"""
        try:
            messages = self._prepare_messages(prompt, system_prompt)
            
            # Use OpenAI's structured output feature if available
            response = await self.client.chat.completions.create(
                model=self.config.model_name,
                messages=messages,
                max_tokens=self.config.max_tokens,
                temperature=self.config.temperature,
                response_format={"type": "json_object"},
                **kwargs
            )
            
            return ModelResponse(
                content=response.choices[0].message.content,
                usage={
                    "input_tokens": response.usage.prompt_tokens,
                    "output_tokens": response.usage.completion_tokens,
                    "total_tokens": response.usage.total_tokens
                },
                model=response.model,
                finish_reason=response.choices[0].finish_reason
            )
            
        except Exception as e:
            # Fallback to regular generation with schema in prompt
            structured_prompt = f"""
{prompt}

Please respond with valid JSON that follows this schema:
{json.dumps(schema, indent=2)}

Ensure your response is valid JSON and nothing else.
"""
            return await self.generate(structured_prompt, system_prompt, **kwargs)