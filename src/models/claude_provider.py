"""
Anthropic Claude provider implementation
"""
import json
from typing import Dict, Any, Optional
import anthropic
from .base_model import BaseLLMProvider, ModelResponse, ModelConfig


class ClaudeProvider(BaseLLMProvider):
    """Anthropic Claude LLM provider"""
    
    def __init__(self, config: ModelConfig):
        super().__init__(config)
        self.client = anthropic.Anthropic(api_key=config.api_key)
    
    def validate_config(self) -> None:
        """Validate Claude-specific configuration"""
        if not self.config.api_key:
            raise ValueError("Anthropic API key is required")
        
        if not self.config.model_name.startswith("claude-"):
            raise ValueError(f"Invalid Claude model: {self.config.model_name}")
    
    async def generate(
        self, 
        prompt: str, 
        system_prompt: Optional[str] = None,
        **kwargs
    ) -> ModelResponse:
        """Generate response using Claude"""
        try:
            messages = [{"role": "user", "content": prompt}]
            
            response = self.client.messages.create(
                model=self.config.model_name,
                max_tokens=self.config.max_tokens,
                temperature=self.config.temperature,
                system=system_prompt or "",
                messages=messages,
                **kwargs
            )
            
            return ModelResponse(
                content=response.content[0].text,
                usage={
                    "input_tokens": response.usage.input_tokens,
                    "output_tokens": response.usage.output_tokens
                },
                model=response.model,
                finish_reason=response.stop_reason
            )
            
        except Exception as e:
            raise RuntimeError(f"Claude API error: {str(e)}")
    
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