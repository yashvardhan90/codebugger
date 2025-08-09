"""
Adaptive Pipeline Orchestrator V2.0 - Intelligently coordinates all V2.0 components
"""
import asyncio
import uuid
from typing import List, Dict, Any, Optional
from datetime import datetime
from dataclasses import dataclass
from pathlib import Path

import sys
sys.path.append(str(Path(__file__).parent.parent))

from core.data_structures import Issue, DebugSession, Hypothesis, CodeFix
from storage.session_storage import SessionStorage
from agents.issue_reader import IssueReader
from agents.planning_agent import PlanningAgent  
from agents.data_collector import DataCollector
from agents.code_generator import CodeGenerationAgent

# V2.0 Components
from v2.triage import IssueTriage, ComplexityLevel
from v2.model_tiering import ModelTieringSystem
from v2.smart_cache import SmartCache, CacheableDataProcessor
from v2.progressive_disclosure import ProgressiveAnalyzer
from v2.optimized_tournament import OptimizedTournament
from v2.hybrid_intelligence import HybridIntelligenceEngine


@dataclass
class PipelineConfig:
    """Configuration for adaptive pipeline"""
    budget_limit: float = 5.0
    target_confidence: float = 0.8
    enable_caching: bool = True
    enable_progressive_analysis: bool = True
    enable_hybrid_intelligence: bool = True
    max_files_to_analyze: int = 15
    cache_size_mb: int = 200


@dataclass
class PipelineMetrics:
    """Metrics from pipeline execution"""
    total_cost: float
    processing_time: float
    cache_hit_rate: float
    complexity_level: ComplexityLevel
    pipeline_type: str
    optimization_savings: float
    components_used: List[str]
    confidence_achieved: float


class AdaptiveOrchestrator:
    """V2.0 Orchestrator that adaptively uses components based on issue complexity and budget"""
    
    def __init__(self, config_path: str = "config.yaml", config: Optional[PipelineConfig] = None):
        self.config = config or PipelineConfig()
        
        # Initialize V2.0 components
        self.cache = SmartCache(max_size_mb=self.config.cache_size_mb) if self.config.enable_caching else None
        self.model_tiering = ModelTieringSystem(config_path)
        self.triage = IssueTriage()
        self.progressive_analyzer = ProgressiveAnalyzer(self.cache, self.model_tiering)
        self.tournament = OptimizedTournament(self.model_tiering, self.cache)
        self.hybrid_intelligence = HybridIntelligenceEngine(self.model_tiering) if self.config.enable_hybrid_intelligence else None
        
        # Initialize V1.0 components (for compatibility)
        self.issue_reader = IssueReader(self.model_tiering)
        self.planning_agent = PlanningAgent(self.model_tiering)
        self.data_collector = DataCollector(self.model_tiering)
        self.code_generator = CodeGenerationAgent(self.model_tiering)
        
        # Storage
        self.storage = SessionStorage()
        
        # Metrics tracking
        self.session_metrics = {}
        
    async def debug_issue_adaptive(
        self,
        issue_input: str,
        codebase_path: str,
        developer_context: Optional[str] = None,
        session_id: Optional[str] = None
    ) -> DebugSession:
        """Main adaptive debugging pipeline"""
        
        start_time = datetime.now()
        
        print("🚀 Starting V2.0 Adaptive Debugging Pipeline...")
        
        # Step 1: Parse issue
        print("📖 Parsing issue...")
        issue = await self.issue_reader.parse_issue(issue_input, developer_context)
        
        # Create session
        if not session_id:
            session_id = str(uuid.uuid4())
        
        session_id = self.storage.create_session(issue, session_id)
        session = DebugSession(session_id=session_id, issue=issue)
        session.add_log("V2.0 Adaptive debugging session started")
        
        total_cost = 0.0
        components_used = ["issue_reader"]
        
        try:
            # Step 2: Triage complexity
            print("🎯 Analyzing issue complexity...")
            triage_result = self.triage.classify_issue(issue, codebase_path)
            complexity = triage_result.complexity
            estimated_cost = triage_result.estimated_cost
            
            session.add_log(f"Issue classified as {complexity.value} (estimated cost: ${estimated_cost:.2f})")
            print(f"   Complexity: {complexity.value}, Estimated cost: ${estimated_cost:.2f}")
            
            # Step 3: Select appropriate pipeline
            pipeline_type = self._select_pipeline(complexity, estimated_cost, self.config.budget_limit)
            print(f"   Selected pipeline: {pipeline_type}")
            
            if pipeline_type == "fast_track":
                return await self._fast_track_pipeline(session, issue, codebase_path, total_cost, components_used)
            elif pipeline_type == "balanced":
                return await self._balanced_pipeline(session, issue, codebase_path, complexity, total_cost, components_used)
            else:
                return await self._comprehensive_pipeline(session, issue, codebase_path, complexity, total_cost, components_used)
                
        except Exception as e:
            session.add_log(f"Error in adaptive pipeline: {str(e)}")
            session.completed_at = datetime.now()
            self.storage.save_session(session)
            raise
        
    async def _fast_track_pipeline(
        self,
        session: DebugSession,
        issue: Issue,
        codebase_path: str,
        total_cost: float,
        components_used: List[str]
    ) -> DebugSession:
        """Fast track pipeline for simple issues"""
        
        print("⚡ Running fast track pipeline...")
        session.add_log("Using fast track pipeline for simple issue")
        
        # Use hybrid intelligence for quick analysis
        if self.hybrid_intelligence:
            print("🧠 Applying hybrid intelligence...")
            intel_result = await self.hybrid_intelligence.analyze_issue(
                issue, [], ComplexityLevel.SIMPLE, budget_limit=1.0
            )
            total_cost += intel_result.cost_estimate
            components_used.append("hybrid_intelligence")
            
            # Generate simple hypothesis from intelligence result
            if intel_result.primary_findings:
                hypothesis = Hypothesis(
                    id=str(uuid.uuid4()),
                    title=f"Fast track analysis: {intel_result.primary_findings[0]}",
                    description=" | ".join(intel_result.primary_findings[:3]),
                    root_cause=intel_result.primary_findings[0] if intel_result.primary_findings else "Pattern-based analysis",
                    proposed_solution="Apply standard fix for detected pattern",
                    confidence=intel_result.confidence,
                    created_by="fast_track_hybrid"
                )
                
                session.hypotheses = [hypothesis]
                session.winning_hypothesis = hypothesis
                
                session.add_log(f"Generated fast track hypothesis with {intel_result.confidence:.2f} confidence")
        
        # Complete session
        session.completed_at = datetime.now()
        session.add_log(f"Fast track pipeline completed - Cost: ${total_cost:.2f}")
        
        # Record metrics
        metrics = PipelineMetrics(
            total_cost=total_cost,
            processing_time=(session.completed_at - session.created_at).total_seconds(),
            cache_hit_rate=0.0,
            complexity_level=ComplexityLevel.SIMPLE,
            pipeline_type="fast_track",
            optimization_savings=5.5,  # vs V1.0 full pipeline
            components_used=components_used,
            confidence_achieved=intel_result.confidence if 'intel_result' in locals() else 0.7
        )
        
        self.session_metrics[session.session_id] = metrics
        self.storage.save_session(session)
        
        return session
    
    async def _balanced_pipeline(
        self,
        session: DebugSession,
        issue: Issue,
        codebase_path: str,
        complexity: ComplexityLevel,
        total_cost: float,
        components_used: List[str]
    ) -> DebugSession:
        """Balanced pipeline for moderate complexity issues"""
        
        print("⚖️ Running balanced pipeline...")
        session.add_log("Using balanced pipeline for moderate complexity issue")
        
        # Step 1: Progressive file analysis
        print("📁 Progressive file analysis...")
        if self.config.enable_progressive_analysis:
            # Quick file collection
            files = await self._collect_files_efficiently(issue, codebase_path, max_files=8)
            components_used.append("data_collector")
            
            # Progressive analysis
            analyzed_files = self.progressive_analyzer.analyze_files_progressively(
                issue, files, target_confidence=0.7, max_budget=1.5
            )
            total_cost += 1.0  # Estimated cost for progressive analysis
            components_used.append("progressive_analyzer")
            
            session.source_files = [f for f, _ in analyzed_files]
            session.add_log(f"Analyzed {len(analyzed_files)} files progressively")
        
        # Step 2: Hybrid hypothesis generation
        print("💡 Generating hypotheses...")
        if self.hybrid_intelligence:
            intel_result = await self.hybrid_intelligence.analyze_issue(
                issue, session.source_files, complexity, budget_limit=1.0
            )
            total_cost += intel_result.cost_estimate
            components_used.append("hybrid_intelligence")
            
            # Create hypotheses from intelligence
            hypotheses = []
            for i, finding in enumerate(intel_result.primary_findings[:3]):
                hypothesis = Hypothesis(
                    id=str(uuid.uuid4()),
                    title=f"Hypothesis {i+1}: {finding[:50]}",
                    description=finding,
                    root_cause=finding,
                    proposed_solution="Investigate and fix identified issue",
                    confidence=intel_result.confidence * (1 - i * 0.1),  # Decrease confidence for subsequent findings
                    created_by="balanced_hybrid"
                )
                hypotheses.append(hypothesis)
            
            session.hypotheses = hypotheses
            session.add_log(f"Generated {len(hypotheses)} hypotheses from hybrid intelligence")
        
        # Step 3: Optimized tournament (if multiple hypotheses)
        if len(session.hypotheses) > 1:
            print("🏆 Running optimized tournament...")
            tournament_result = await self.tournament.run_optimized_tournament(
                session.hypotheses, issue, complexity, budget_limit=1.0
            )
            
            session.winning_hypothesis = tournament_result.winner
            total_cost += tournament_result.total_cost
            components_used.append("optimized_tournament")
            
            session.add_log(f"Tournament completed: {tournament_result.tournament_type.value}, cost: ${tournament_result.total_cost:.2f}")
        else:
            session.winning_hypothesis = session.hypotheses[0] if session.hypotheses else None
        
        # Complete session
        session.completed_at = datetime.now()
        session.add_log(f"Balanced pipeline completed - Total cost: ${total_cost:.2f}")
        
        # Record metrics
        cache_stats = self.cache.get_stats() if self.cache else {"hit_rate": 0.0}
        
        metrics = PipelineMetrics(
            total_cost=total_cost,
            processing_time=(session.completed_at - session.created_at).total_seconds(),
            cache_hit_rate=cache_stats.get("hit_rate", 0.0),
            complexity_level=complexity,
            pipeline_type="balanced",
            optimization_savings=3.5,  # vs V1.0 full pipeline
            components_used=components_used,
            confidence_achieved=session.winning_hypothesis.confidence if session.winning_hypothesis else 0.6
        )
        
        self.session_metrics[session.session_id] = metrics
        self.storage.save_session(session)
        
        return session
    
    async def _comprehensive_pipeline(
        self,
        session: DebugSession,
        issue: Issue,
        codebase_path: str,
        complexity: ComplexityLevel,
        total_cost: float,
        components_used: List[str]
    ) -> DebugSession:
        """Comprehensive pipeline for complex issues"""
        
        print("🔬 Running comprehensive pipeline...")
        session.add_log("Using comprehensive pipeline for complex issue")
        
        # Step 1: Create debugging plan
        print("📋 Creating debugging plan...")
        session.plan = await self.planning_agent.create_debugging_plan(issue)
        components_used.append("planning_agent")
        session.add_log("Debugging plan created")
        
        # Step 2: Comprehensive data collection
        print("🔍 Comprehensive data collection...")
        data_results = await self.data_collector.collect_all_data(
            issue, codebase_path, include_external=True, max_files=self.config.max_files_to_analyze
        )
        
        session.source_files = data_results['source_files']
        session.external_sources = data_results['external_sources']
        components_used.append("data_collector")
        total_cost += 1.5  # Estimated cost for comprehensive collection
        
        session.add_log(f"Collected {len(session.source_files)} files and {len(session.external_sources)} external sources")
        
        # Step 3: Progressive file analysis on collected files
        if self.config.enable_progressive_analysis and session.source_files:
            print("📊 Progressive analysis of collected files...")
            analyzed_files = self.progressive_analyzer.analyze_files_progressively(
                issue, session.source_files, target_confidence=0.8, max_budget=2.0
            )
            total_cost += 1.5
            components_used.append("progressive_analyzer")
            
            session.add_log(f"Progressive analysis completed on {len(analyzed_files)} files")
        
        # Step 4: Hybrid hypothesis generation
        print("🧠 Advanced hypothesis generation...")
        if self.hybrid_intelligence:
            intel_result = await self.hybrid_intelligence.analyze_issue(
                issue, session.source_files, complexity, budget_limit=1.5
            )
            total_cost += intel_result.cost_estimate
            components_used.append("hybrid_intelligence")
            
            # Create detailed hypotheses
            hypotheses = []
            for i, finding in enumerate(intel_result.primary_findings[:4]):
                hypothesis = Hypothesis(
                    id=str(uuid.uuid4()),
                    title=f"Complex analysis {i+1}: {finding[:60]}",
                    description=finding,
                    root_cause=finding,
                    proposed_solution=f"Detailed investigation and resolution of: {finding}",
                    confidence=intel_result.confidence * (1 - i * 0.05),
                    evidence=intel_result.supporting_evidence[:3],
                    created_by="comprehensive_hybrid"
                )
                hypotheses.append(hypothesis)
            
            session.hypotheses = hypotheses
            session.add_log(f"Generated {len(hypotheses)} detailed hypotheses")
        
        # Step 5: Full optimized tournament
        if len(session.hypotheses) > 1:
            print("🏆 Comprehensive tournament evaluation...")
            tournament_result = await self.tournament.run_optimized_tournament(
                session.hypotheses, issue, complexity, budget_limit=2.0
            )
            
            session.winning_hypothesis = tournament_result.winner
            total_cost += tournament_result.total_cost
            components_used.append("optimized_tournament")
            
            session.add_log(f"Comprehensive tournament: {tournament_result.tournament_type.value}, savings: ${tournament_result.optimization_savings:.2f}")
        else:
            session.winning_hypothesis = session.hypotheses[0] if session.hypotheses else None
        
        # Step 6: Code generation (if winner found)
        if session.winning_hypothesis and self.config.budget_limit > total_cost + 0.8:
            print("🔧 Generating code fix...")
            try:
                code_fix = await self.code_generator.generate_code_fix(
                    session.winning_hypothesis, issue, session.source_files
                )
                session.generated_fixes = [code_fix]
                total_cost += 0.8
                components_used.append("code_generator")
                session.add_log("Code fix generated")
            except Exception as e:
                session.add_log(f"Code generation failed: {e}")
        
        # Complete session
        session.completed_at = datetime.now()
        session.add_log(f"Comprehensive pipeline completed - Total cost: ${total_cost:.2f}")
        
        # Record metrics
        cache_stats = self.cache.get_stats() if self.cache else {"hit_rate": 0.0}
        
        metrics = PipelineMetrics(
            total_cost=total_cost,
            processing_time=(session.completed_at - session.created_at).total_seconds(),
            cache_hit_rate=cache_stats.get("hit_rate", 0.0),
            complexity_level=complexity,
            pipeline_type="comprehensive",
            optimization_savings=2.5,  # vs V1.0 full pipeline
            components_used=components_used,
            confidence_achieved=session.winning_hypothesis.confidence if session.winning_hypothesis else 0.7
        )
        
        self.session_metrics[session.session_id] = metrics
        self.storage.save_session(session)
        
        return session
    
    def _select_pipeline(self, complexity: ComplexityLevel, estimated_cost: float, budget_limit: float) -> str:
        """Select appropriate pipeline based on complexity and budget"""
        
        if complexity == ComplexityLevel.SIMPLE:
            return "fast_track"
        elif complexity == ComplexityLevel.MODERATE:
            return "balanced"
        elif complexity == ComplexityLevel.COMPLEX:
            if budget_limit >= 4.0:
                return "comprehensive"
            else:
                return "balanced"  # Budget-constrained fallback
        else:
            return "balanced"  # Default
    
    async def _collect_files_efficiently(self, issue: Issue, codebase_path: str, max_files: int = 10) -> List:
        """Efficiently collect most relevant files"""
        
        # Use cached file collection if available
        if self.cache:
            cache_processor = CacheableDataProcessor(self.cache)
            return cache_processor.get_or_compute_file_analysis(
                codebase_path,
                str(hash(issue.title + issue.description)),
                lambda: asyncio.create_task(
                    self.data_collector.collect_source_code(issue, codebase_path, max_files)
                ).result(),
                cost_estimate=0.3
            )
        else:
            return await self.data_collector.collect_source_code(issue, codebase_path, max_files)
    
    def get_pipeline_summary(self, session_id: str) -> Dict[str, Any]:
        """Get comprehensive pipeline execution summary"""
        
        metrics = self.session_metrics.get(session_id)
        if not metrics:
            return {"error": "Session metrics not found"}
        
        cache_stats = self.cache.get_stats() if self.cache else {}
        
        return {
            "session_id": session_id,
            "pipeline_type": metrics.pipeline_type,
            "complexity": metrics.complexity_level.value,
            "execution_time": f"{metrics.processing_time:.2f}s",
            "total_cost": f"${metrics.total_cost:.2f}",
            "optimization_savings": f"${metrics.optimization_savings:.2f}",
            "confidence_achieved": f"{metrics.confidence_achieved:.1%}",
            "components_used": metrics.components_used,
            "cache_performance": {
                "hit_rate": f"{metrics.cache_hit_rate:.1%}",
                "entries": cache_stats.get("entries", 0),
                "size_mb": f"{cache_stats.get('size_mb', 0):.1f}MB",
                "cost_saved": f"${cache_stats.get('cost_saved', 0):.2f}"
            } if self.cache else {"disabled": True}
        }
    
    def get_system_efficiency_report(self) -> Dict[str, Any]:
        """Generate comprehensive efficiency report"""
        
        if not self.session_metrics:
            return {"error": "No sessions completed yet"}
        
        metrics_list = list(self.session_metrics.values())
        
        # Cost analysis
        avg_cost = sum(m.total_cost for m in metrics_list) / len(metrics_list)
        total_savings = sum(m.optimization_savings for m in metrics_list)
        
        # Pipeline distribution
        pipeline_distribution = {}
        for m in metrics_list:
            pipeline_distribution[m.pipeline_type] = pipeline_distribution.get(m.pipeline_type, 0) + 1
        
        # Component usage
        component_usage = {}
        for m in metrics_list:
            for component in m.components_used:
                component_usage[component] = component_usage.get(component, 0) + 1
        
        # Cache performance
        cache_stats = self.cache.get_stats() if self.cache else {}
        
        return {
            "sessions_analyzed": len(metrics_list),
            "cost_analysis": {
                "average_cost_per_session": f"${avg_cost:.2f}",
                "total_optimization_savings": f"${total_savings:.2f}",
                "efficiency_improvement": f"{(total_savings / (avg_cost * len(metrics_list) + total_savings)) * 100:.1f}%"
            },
            "pipeline_distribution": pipeline_distribution,
            "component_usage": component_usage,
            "cache_performance": {
                "total_hits": cache_stats.get("hits", 0),
                "total_misses": cache_stats.get("misses", 0),
                "hit_rate": f"{cache_stats.get('hit_rate', 0):.1%}",
                "total_cost_saved": f"${cache_stats.get('cost_saved', 0):.2f}",
                "api_calls_avoided": cache_stats.get("api_calls_avoided", 0)
            } if self.cache else {"disabled": True},
            "average_confidence": f"{sum(m.confidence_achieved for m in metrics_list) / len(metrics_list):.1%}",
            "average_processing_time": f"{sum(m.processing_time for m in metrics_list) / len(metrics_list):.2f}s"
        }