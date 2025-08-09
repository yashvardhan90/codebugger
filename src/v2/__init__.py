"""
V2.0 Cost-Optimized Multi-Agent Debugging System

Key improvements in V2.0:
- Intelligent triage system for complexity classification
- Model tiering (Haiku/Sonnet/Local) based on task complexity
- Smart caching system to reduce API calls
- Progressive disclosure for incremental analysis
- Optimized tournament system with statistical pre-filtering
- Hybrid intelligence combining deterministic and AI approaches
- Adaptive pipeline orchestrator for intelligent component coordination
"""

# Core V2.0 Components
from .triage import IssueTriage, ComplexityLevel, TriageResult
from .model_tiering import ModelTieringSystem, TieredModelFactory, ModelTier, TaskType
from .smart_cache import SmartCache, CacheableDataProcessor, CacheType
from .progressive_disclosure import ProgressiveAnalyzer, AnalysisLevel, AnalysisResult
from .optimized_tournament import OptimizedTournament, TournamentType, TournamentResult
from .hybrid_intelligence import HybridIntelligenceEngine, IntelligenceType, IntelligenceResult
from .adaptive_orchestrator import AdaptiveOrchestrator, PipelineConfig, PipelineMetrics

__all__ = [
    # Triage System
    "IssueTriage",
    "ComplexityLevel", 
    "TriageResult",
    
    # Model Tiering
    "ModelTieringSystem",
    "TieredModelFactory", 
    "ModelTier",
    "TaskType",
    
    # Smart Caching
    "SmartCache",
    "CacheableDataProcessor",
    "CacheType",
    
    # Progressive Disclosure
    "ProgressiveAnalyzer",
    "AnalysisLevel",
    "AnalysisResult",
    
    # Optimized Tournament
    "OptimizedTournament", 
    "TournamentType",
    "TournamentResult",
    
    # Hybrid Intelligence
    "HybridIntelligenceEngine",
    "IntelligenceType",
    "IntelligenceResult",
    
    # Adaptive Orchestrator
    "AdaptiveOrchestrator",
    "PipelineConfig", 
    "PipelineMetrics"
]