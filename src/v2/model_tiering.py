"""
Model Tiering System V2.0 - Intelligent model selection for cost optimization
"""
import asyncio
from typing import Dict, List, Optional, Any, Union
from enum import Enum
from dataclasses import dataclass
from abc import ABC, abstractmethod

import sys
from pathlib import Path
sys.path.append(str(Path(__file__).parent.parent))

from models.base_model import BaseLLMProvider, ModelResponse

# Conditional imports to handle missing API dependencies
ClaudeProvider = None
OpenAIProvider = None
GoogleProvider = None

try:
    from models.claude_provider import ClaudeProvider
except ImportError:
    pass

try:
    from models.openai_provider import OpenAIProvider
except ImportError:
    pass

try:
    from models.google_provider import GoogleProvider
except ImportError:
    pass
from v2.triage import ComplexityLevel


class ModelTier(Enum):
    """Model tiers for different complexity levels"""
    LOCAL = "local"           # Free/nearly free local models
    FAST = "fast"            # Fast, cheap models (Haiku, GPT-3.5)
    STANDARD = "standard"    # Balanced models (Sonnet, GPT-4)
    PREMIUM = "premium"      # Most capable models (Opus, GPT-4-turbo)


class TaskType(Enum):
    """Different types of tasks requiring different model capabilities"""
    PREPROCESSING = "preprocessing"         # File ranking, simple classification
    ANALYSIS = "analysis"                   # Code analysis, pattern matching
    REASONING = "reasoning"                 # Complex hypothesis generation
    VALIDATION = "validation"               # Quality assessment, review
    GENERATION = "generation"               # Code generation, fixes
    DEBATE = "debate"                      # Tournament debates


@dataclass
class ModelConfig:
    """Configuration for a specific model"""
    provider: str
    model_name: str
    cost_per_1k_tokens: float
    max_tokens: int
    capabilities: List[str]
    use_cases: List[TaskType]


@dataclass
class TaskRequest:
    """Request for model processing"""
    task_type: TaskType
    complexity: ComplexityLevel
    prompt: str
    system_prompt: str = ""
    schema: Optional[Dict] = None
    priority: int = 1  # 1=low, 5=high
    budget_limit: Optional[float] = None
    required_capabilities: List[str] = None


class ModelTieringSystem:
    """Intelligent model selection and routing system"""
    
    def __init__(self, config_path: str = "config.yaml"):
        self.model_configs = self._load_model_configs()
        self.providers = {}
        self.usage_stats = {}
        self.performance_history = {}
        
        # Initialize providers
        self._initialize_providers()
        
        # Task-to-tier mappings
        self.task_tier_mapping = self._define_task_mappings()
        
    def _load_model_configs(self) -> Dict[ModelTier, List[ModelConfig]]:
        """Load model configurations for each tier"""
        return {
            ModelTier.LOCAL: [
                ModelConfig(
                    provider="local",
                    model_name="local_classifier",
                    cost_per_1k_tokens=0.0,
                    max_tokens=4096,
                    capabilities=["classification", "pattern_matching", "simple_analysis"],
                    use_cases=[TaskType.PREPROCESSING]
                )
            ],
            ModelTier.FAST: [
                ModelConfig(
                    provider="claude",
                    model_name="claude-3-haiku-20240307",
                    cost_per_1k_tokens=0.25,
                    max_tokens=200000,
                    capabilities=["analysis", "classification", "simple_reasoning"],
                    use_cases=[TaskType.PREPROCESSING, TaskType.ANALYSIS, TaskType.VALIDATION]
                ),
                ModelConfig(
                    provider="openai", 
                    model_name="gpt-3.5-turbo",
                    cost_per_1k_tokens=1.0,
                    max_tokens=16385,
                    capabilities=["analysis", "classification", "generation"],
                    use_cases=[TaskType.PREPROCESSING, TaskType.ANALYSIS, TaskType.GENERATION]
                )
            ],
            ModelTier.STANDARD: [
                ModelConfig(
                    provider="claude",
                    model_name="claude-3-5-sonnet-20241022",
                    cost_per_1k_tokens=3.0,
                    max_tokens=200000,
                    capabilities=["reasoning", "analysis", "generation", "complex_tasks"],
                    use_cases=[TaskType.REASONING, TaskType.GENERATION, TaskType.DEBATE]
                ),
                ModelConfig(
                    provider="openai",
                    model_name="gpt-4",
                    cost_per_1k_tokens=15.0,
                    max_tokens=8192,
                    capabilities=["reasoning", "complex_analysis", "generation"],
                    use_cases=[TaskType.REASONING, TaskType.GENERATION, TaskType.DEBATE]
                )
            ],
            ModelTier.PREMIUM: [
                ModelConfig(
                    provider="openai",
                    model_name="gpt-4-turbo",
                    cost_per_1k_tokens=20.0,
                    max_tokens=128000,
                    capabilities=["advanced_reasoning", "complex_generation", "multi_modal"],
                    use_cases=[TaskType.REASONING, TaskType.GENERATION, TaskType.DEBATE]
                )
            ]
        }
    
    def _initialize_providers(self):
        """Initialize model providers"""
        if ClaudeProvider:
            try:
                self.providers["claude"] = ClaudeProvider()
            except Exception as e:
                print(f"Warning: Could not initialize Claude provider: {e}")
        
        if OpenAIProvider:
            try:
                self.providers["openai"] = OpenAIProvider()
            except Exception as e:
                print(f"Warning: Could not initialize OpenAI provider: {e}")
        
        if GoogleProvider:
            try:
                self.providers["google"] = GoogleProvider()
            except Exception as e:
                print(f"Warning: Could not initialize Google provider: {e}")
        
        if not self.providers:
            print("Warning: No providers initialized. Model selection will work but processing will be limited.")
    
    def _define_task_mappings(self) -> Dict[TaskType, Dict[ComplexityLevel, ModelTier]]:
        """Define which model tier to use for each task type and complexity"""
        return {
            TaskType.PREPROCESSING: {
                ComplexityLevel.SIMPLE: ModelTier.LOCAL,
                ComplexityLevel.MODERATE: ModelTier.FAST,
                ComplexityLevel.COMPLEX: ModelTier.FAST
            },
            TaskType.ANALYSIS: {
                ComplexityLevel.SIMPLE: ModelTier.FAST,
                ComplexityLevel.MODERATE: ModelTier.FAST,
                ComplexityLevel.COMPLEX: ModelTier.STANDARD
            },
            TaskType.REASONING: {
                ComplexityLevel.SIMPLE: ModelTier.FAST,
                ComplexityLevel.MODERATE: ModelTier.STANDARD,
                ComplexityLevel.COMPLEX: ModelTier.STANDARD
            },
            TaskType.GENERATION: {
                ComplexityLevel.SIMPLE: ModelTier.FAST,
                ComplexityLevel.MODERATE: ModelTier.STANDARD,
                ComplexityLevel.COMPLEX: ModelTier.STANDARD
            },
            TaskType.VALIDATION: {
                ComplexityLevel.SIMPLE: ModelTier.FAST,
                ComplexityLevel.MODERATE: ModelTier.FAST,
                ComplexityLevel.COMPLEX: ModelTier.STANDARD
            },
            TaskType.DEBATE: {
                ComplexityLevel.SIMPLE: ModelTier.FAST,
                ComplexityLevel.MODERATE: ModelTier.STANDARD,
                ComplexityLevel.COMPLEX: ModelTier.STANDARD
            }
        }
    
    async def process_request(self, request: TaskRequest) -> ModelResponse:
        """Process a task request using appropriate model tier"""
        
        # Select appropriate model
        model_config = self._select_model(request)
        
        if not model_config:
            raise ValueError(f"No suitable model found for task: {request.task_type}")
        
        # Handle local processing
        if model_config.provider == "local":
            return await self._process_local_task(request)
        
        # Get provider
        provider = self.providers.get(model_config.provider)
        if not provider:
            # Fallback to available provider
            provider = next(iter(self.providers.values()))
            print(f"Warning: Falling back to {provider.__class__.__name__}")
        
        # Update provider configuration
        provider.model_name = model_config.model_name
        
        # Process request
        try:
            if request.schema:
                response = await provider.generate_structured(
                    request.prompt, 
                    request.schema, 
                    request.system_prompt
                )
            else:
                response = await provider.generate(request.prompt, request.system_prompt)
            
            # Track usage
            self._track_usage(model_config, request, response)
            
            return response
            
        except Exception as e:
            # Fallback to higher tier model
            return await self._fallback_processing(request, e)
    
    def _select_model(self, request: TaskRequest) -> Optional[ModelConfig]:
        """Select the most appropriate model for the request"""
        
        # Get recommended tier based on task type and complexity
        recommended_tier = self.task_tier_mapping.get(
            request.task_type, {}
        ).get(request.complexity, ModelTier.STANDARD)
        
        # Apply priority adjustments
        if request.priority >= 4:  # High priority
            recommended_tier = self._upgrade_tier(recommended_tier)
        elif request.priority <= 2:  # Low priority
            recommended_tier = self._downgrade_tier(recommended_tier)
        
        # Get available models for tier
        available_models = self.model_configs.get(recommended_tier, [])
        
        # Filter by capabilities if specified
        if request.required_capabilities:
            available_models = [
                model for model in available_models
                if all(cap in model.capabilities for cap in request.required_capabilities)
            ]
        
        # Filter by use case
        available_models = [
            model for model in available_models
            if request.task_type in model.use_cases
        ]
        
        if not available_models:
            # Fallback to higher tier
            return self._select_fallback_model(request)
        
        # Select best model based on cost and performance
        return self._select_best_model(available_models, request)
    
    def _select_best_model(self, models: List[ModelConfig], request: TaskRequest) -> ModelConfig:
        """Select the best model from available options"""
        
        if len(models) == 1:
            return models[0]
        
        # Score models based on cost, performance, and suitability
        scored_models = []
        
        for model in models:
            score = 0.0
            
            # Cost factor (lower cost = higher score)
            cost_score = 1.0 / (1.0 + model.cost_per_1k_tokens)
            score += cost_score * 0.4
            
            # Performance history factor
            perf_key = f"{model.provider}:{model.model_name}:{request.task_type.value}"
            perf_history = self.performance_history.get(perf_key, {"success_rate": 0.8, "avg_quality": 0.7})
            score += perf_history["success_rate"] * 0.3
            score += perf_history["avg_quality"] * 0.3
            
            scored_models.append((score, model))
        
        # Return highest scoring model
        return max(scored_models, key=lambda x: x[0])[1]
    
    def _upgrade_tier(self, tier: ModelTier) -> ModelTier:
        """Upgrade to a higher tier for priority tasks"""
        tier_order = [ModelTier.LOCAL, ModelTier.FAST, ModelTier.STANDARD, ModelTier.PREMIUM]
        current_index = tier_order.index(tier)
        
        if current_index < len(tier_order) - 1:
            return tier_order[current_index + 1]
        return tier
    
    def _downgrade_tier(self, tier: ModelTier) -> ModelTier:
        """Downgrade to a lower tier for low-priority tasks"""
        tier_order = [ModelTier.LOCAL, ModelTier.FAST, ModelTier.STANDARD, ModelTier.PREMIUM]
        current_index = tier_order.index(tier)
        
        if current_index > 0:
            return tier_order[current_index - 1]
        return tier
    
    def _select_fallback_model(self, request: TaskRequest) -> Optional[ModelConfig]:
        """Select a fallback model when preferred tier is unavailable"""
        
        # Try higher tiers first
        tier_order = [ModelTier.PREMIUM, ModelTier.STANDARD, ModelTier.FAST, ModelTier.LOCAL]
        
        for tier in tier_order:
            models = self.model_configs.get(tier, [])
            suitable_models = [
                model for model in models
                if request.task_type in model.use_cases
            ]
            
            if suitable_models:
                return suitable_models[0]  # Take first available
        
        return None
    
    async def _process_local_task(self, request: TaskRequest) -> ModelResponse:
        """Process tasks using local/deterministic methods"""
        
        if request.task_type == TaskType.PREPROCESSING:
            # Local preprocessing logic
            result = await self._local_preprocessing(request)
            return ModelResponse(content=result, usage={"tokens": 0, "cost": 0.0})
        
        # For now, fallback to fast tier for other local tasks
        fast_models = self.model_configs.get(ModelTier.FAST, [])
        if fast_models:
            fallback_request = TaskRequest(
                task_type=request.task_type,
                complexity=request.complexity,
                prompt=request.prompt,
                system_prompt=request.system_prompt,
                schema=request.schema,
                priority=request.priority
            )
            
            model_config = fast_models[0]
            provider = self.providers.get(model_config.provider)
            if provider:
                provider.model_name = model_config.model_name
                if request.schema:
                    return await provider.generate_structured(
                        request.prompt, request.schema, request.system_prompt
                    )
                else:
                    return await provider.generate(request.prompt, request.system_prompt)
        
        raise ValueError("No fallback available for local processing")
    
    async def _local_preprocessing(self, request: TaskRequest) -> str:
        """Local preprocessing using deterministic methods"""
        
        # Simple pattern-based classification
        prompt_lower = request.prompt.lower()
        
        patterns = {
            "simple_error": ["syntaxerror", "nameerror", "undefined", "missing"],
            "database_issue": ["database", "sql", "connection", "timeout"],
            "api_issue": ["api", "http", "request", "response", "endpoint"],
            "authentication": ["auth", "login", "token", "permission", "access"]
        }
        
        detected_patterns = []
        for category, keywords in patterns.items():
            if any(keyword in prompt_lower for keyword in keywords):
                detected_patterns.append(category)
        
        result = {
            "detected_patterns": detected_patterns,
            "confidence": len(detected_patterns) * 0.2,
            "processing_method": "local_pattern_matching"
        }
        
        return str(result)
    
    async def _fallback_processing(self, request: TaskRequest, error: Exception) -> ModelResponse:
        """Handle fallback when primary model fails"""
        
        print(f"Primary model failed: {error}. Attempting fallback...")
        
        # Try next higher tier
        current_tier = self.task_tier_mapping.get(
            request.task_type, {}
        ).get(request.complexity, ModelTier.STANDARD)
        
        fallback_tier = self._upgrade_tier(current_tier)
        fallback_models = self.model_configs.get(fallback_tier, [])
        
        for model in fallback_models:
            if request.task_type in model.use_cases:
                try:
                    provider = self.providers.get(model.provider)
                    if provider:
                        provider.model_name = model.model_name
                        
                        if request.schema:
                            return await provider.generate_structured(
                                request.prompt, request.schema, request.system_prompt
                            )
                        else:
                            return await provider.generate(request.prompt, request.system_prompt)
                
                except Exception as e:
                    print(f"Fallback model {model.model_name} also failed: {e}")
                    continue
        
        raise Exception(f"All fallback attempts failed. Original error: {error}")
    
    def _track_usage(self, model_config: ModelConfig, request: TaskRequest, response: ModelResponse):
        """Track usage statistics and performance"""
        
        usage_key = f"{model_config.provider}:{model_config.model_name}"
        
        if usage_key not in self.usage_stats:
            self.usage_stats[usage_key] = {
                "total_requests": 0,
                "total_tokens": 0,
                "total_cost": 0.0,
                "task_breakdown": {}
            }
        
        stats = self.usage_stats[usage_key]
        stats["total_requests"] += 1
        
        if hasattr(response, 'usage') and response.usage:
            tokens = response.usage.get("total_tokens", 0)
            stats["total_tokens"] += tokens
            stats["total_cost"] += (tokens / 1000) * model_config.cost_per_1k_tokens
        
        # Track by task type
        task_key = request.task_type.value
        if task_key not in stats["task_breakdown"]:
            stats["task_breakdown"][task_key] = 0
        stats["task_breakdown"][task_key] += 1
    
    def get_usage_summary(self) -> Dict[str, Any]:
        """Get usage summary and cost breakdown"""
        
        total_cost = 0.0
        total_requests = 0
        
        summary = {
            "models": {},
            "totals": {},
            "cost_breakdown": {},
            "efficiency_metrics": {}
        }
        
        for model_key, stats in self.usage_stats.items():
            summary["models"][model_key] = stats.copy()
            total_cost += stats["total_cost"]
            total_requests += stats["total_requests"]
        
        summary["totals"] = {
            "total_cost": total_cost,
            "total_requests": total_requests,
            "average_cost_per_request": total_cost / max(total_requests, 1)
        }
        
        # Cost breakdown by tier
        for tier, models in self.model_configs.items():
            tier_cost = sum(
                self.usage_stats.get(f"{m.provider}:{m.model_name}", {}).get("total_cost", 0.0)
                for m in models
            )
            summary["cost_breakdown"][tier.value] = tier_cost
        
        return summary
    
    def optimize_tier_mappings(self, performance_data: Dict[str, Any]):
        """Optimize tier mappings based on performance data"""
        
        # This would analyze performance data and adjust mappings
        # For now, we'll implement a simple optimization
        
        for task_type in TaskType:
            for complexity in ComplexityLevel:
                key = f"{task_type.value}:{complexity.value}"
                
                if key in performance_data:
                    perf = performance_data[key]
                    current_tier = self.task_tier_mapping[task_type][complexity]
                    
                    # If success rate is low, consider upgrading tier
                    if perf.get("success_rate", 1.0) < 0.7:
                        self.task_tier_mapping[task_type][complexity] = self._upgrade_tier(current_tier)
                    
                    # If cost is too high but quality is good, consider downgrading
                    elif perf.get("avg_cost", 0.0) > 2.0 and perf.get("quality_score", 0.5) > 0.8:
                        self.task_tier_mapping[task_type][complexity] = self._downgrade_tier(current_tier)


class TieredModelFactory:
    """Factory for creating tiered model requests"""
    
    @staticmethod
    def create_preprocessing_request(
        prompt: str,
        complexity: ComplexityLevel = ComplexityLevel.SIMPLE,
        priority: int = 1
    ) -> TaskRequest:
        """Create a preprocessing task request"""
        return TaskRequest(
            task_type=TaskType.PREPROCESSING,
            complexity=complexity,
            prompt=prompt,
            priority=priority
        )
    
    @staticmethod
    def create_analysis_request(
        prompt: str,
        system_prompt: str = "",
        complexity: ComplexityLevel = ComplexityLevel.MODERATE,
        schema: Optional[Dict] = None
    ) -> TaskRequest:
        """Create an analysis task request"""
        return TaskRequest(
            task_type=TaskType.ANALYSIS,
            complexity=complexity,
            prompt=prompt,
            system_prompt=system_prompt,
            schema=schema
        )
    
    @staticmethod
    def create_reasoning_request(
        prompt: str,
        system_prompt: str = "",
        complexity: ComplexityLevel = ComplexityLevel.COMPLEX,
        schema: Optional[Dict] = None,
        priority: int = 3
    ) -> TaskRequest:
        """Create a reasoning task request"""
        return TaskRequest(
            task_type=TaskType.REASONING,
            complexity=complexity,
            prompt=prompt,
            system_prompt=system_prompt,
            schema=schema,
            priority=priority
        )
    
    @staticmethod
    def create_generation_request(
        prompt: str,
        system_prompt: str = "",
        complexity: ComplexityLevel = ComplexityLevel.MODERATE,
        schema: Optional[Dict] = None,
        priority: int = 2
    ) -> TaskRequest:
        """Create a code generation task request"""
        return TaskRequest(
            task_type=TaskType.GENERATION,
            complexity=complexity,
            prompt=prompt,
            system_prompt=system_prompt,
            schema=schema,
            priority=priority
        )
    
    @staticmethod
    def create_debate_request(
        prompt: str,
        system_prompt: str = "",
        complexity: ComplexityLevel = ComplexityLevel.COMPLEX,
        schema: Optional[Dict] = None
    ) -> TaskRequest:
        """Create a debate/tournament task request"""
        return TaskRequest(
            task_type=TaskType.DEBATE,
            complexity=complexity,
            prompt=prompt,
            system_prompt=system_prompt,
            schema=schema,
            priority=3
        )