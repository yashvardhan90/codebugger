"""
Google Gemini provider implementation
"""
import json
from typing import Dict, Any, Optional
import google.generativeai as genai
from .base_model import BaseLLMProvider, ModelResponse, ModelConfig


class GoogleProvider(BaseLLMProvider):
    """Google Gemini LLM provider"""
    
    def __init__(self, config: ModelConfig):
        super().__init__(config)
        genai.configure(api_key=config.api_key)
        self.model = genai.GenerativeModel(config.model_name)
    
    def validate_config(self) -> None:
        """Validate Google-specific configuration"""
        if not self.config.api_key:
            raise ValueError("Google API key is required")
        
        valid_models = ["gemini-1.5-pro", "gemini-1.5-flash", "gemini-2.0-flash"]
        if not any(self.config.model_name.startswith(model) for model in valid_models):
            raise ValueError(f"Invalid Google model: {self.config.model_name}")
    
    async def generate(
        self, 
        prompt: str, 
        system_prompt: Optional[str] = None,
        **kwargs
    ) -> ModelResponse:
        """Generate response using Google Gemini"""
        try:
            # Combine system prompt with user prompt
            full_prompt = prompt
            if system_prompt:
                full_prompt = f"{system_prompt}\n\n{prompt}"
            
            response = self.model.generate_content(
                full_prompt,
                generation_config=genai.types.GenerationConfig(
                    max_output_tokens=self.config.max_tokens,
                    temperature=self.config.temperature,
                    **kwargs
                )
            )
            
            return ModelResponse(
                content=response.text,
                usage={
                    "input_tokens": response.usage_metadata.prompt_token_count if hasattr(response, 'usage_metadata') else None,
                    "output_tokens": response.usage_metadata.candidates_token_count if hasattr(response, 'usage_metadata') else None,
                },
                model=self.config.model_name,
                finish_reason=response.candidates[0].finish_reason.name if response.candidates else None
            )
            
        except Exception as e:
            raise RuntimeError(f"Google API error: {str(e)}")
    
    async def generate_structured(
        self,
        prompt: str,
        schema: Dict[str, Any],
        system_prompt: Optional[str] = None,
        **kwargs
    ) -> ModelResponse:
        """Generate structured response with JSON schema"""
        structured_prompt = f"""
{prompt}

Please respond with valid JSON that follows this schema:
{json.dumps(schema, indent=2)}

Ensure your response is valid JSON and nothing else.
"""
        
        response = await self.generate(
            structured_prompt, 
            system_prompt,
            **kwargs
        )
        
        # Validate JSON response
        try:
            json.loads(response.content)
        except json.JSONDecodeError:
            # Try to extract JSON from the response
            import re
            json_match = re.search(r'\{.*\}', response.content, re.DOTALL)
            if json_match:
                response.content = json_match.group()
            else:
                raise ValueError("Could not parse structured response as JSON")
        
        return response