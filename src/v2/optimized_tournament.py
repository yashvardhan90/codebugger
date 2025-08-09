"""
Optimized Tournament System V2.0 - Cost-efficient hypothesis evaluation
"""
import json
import asyncio
import statistics
from typing import List, Dict, Any, Optional, Tuple
from datetime import datetime
from enum import Enum
from dataclasses import dataclass

import sys
from pathlib import Path
sys.path.append(str(Path(__file__).parent.parent))

from core.data_structures import Issue, Hypothesis, HypothesisStatus
from v2.triage import ComplexityLevel
from v2.model_tiering import ModelTieringSystem, TieredModelFactory, TaskType
from v2.smart_cache import SmartCache, CacheableDataProcessor


class TournamentType(Enum):
    """Types of tournament formats"""
    SKIP = "skip"                    # No tournament needed
    STATISTICAL = "statistical"     # Statistical ranking only
    MINI_DEBATE = "mini_debate"      # Quick 2-turn debates
    FULL_TOURNAMENT = "full_tournament"  # Complete multi-turn tournament


@dataclass
class HypothesisScore:
    """Comprehensive scoring for hypothesis"""
    confidence: float
    evidence_strength: float
    pattern_match: float
    consistency: float
    specificity: float
    feasibility: float
    composite_score: float


@dataclass
class TournamentResult:
    """Result from optimized tournament"""
    winner: Hypothesis
    rankings: List[Tuple[Hypothesis, float]]  # (hypothesis, final_score)
    tournament_type: TournamentType
    total_cost: float
    debates_conducted: int
    statistical_pre_filtering: bool
    optimization_savings: float
    metadata: Dict[str, Any]


class OptimizedTournament:
    """Cost-optimized tournament system with statistical pre-filtering"""
    
    def __init__(
        self, 
        model_tiering: ModelTieringSystem,
        cache: Optional[SmartCache] = None
    ):
        self.model_tiering = model_tiering
        self.cache = cache
        self.cache_processor = CacheableDataProcessor(cache) if cache else None
        
        # Cost thresholds for different tournament types
        self.tournament_thresholds = {
            TournamentType.SKIP: (0, 1),           # 0-1 hypotheses
            TournamentType.STATISTICAL: (2, 3),    # 2-3 hypotheses
            TournamentType.MINI_DEBATE: (4, 6),    # 4-6 hypotheses
            TournamentType.FULL_TOURNAMENT: (7, float('inf'))  # 7+ hypotheses
        }
        
        # Scoring weights for statistical analysis
        self.scoring_weights = {
            'confidence': 0.25,
            'evidence_strength': 0.20,
            'pattern_match': 0.15,
            'consistency': 0.15,
            'specificity': 0.15,
            'feasibility': 0.10
        }
    
    async def run_optimized_tournament(
        self,
        hypotheses: List[Hypothesis],
        issue: Issue,
        complexity: ComplexityLevel,
        budget_limit: float = 5.0
    ) -> TournamentResult:
        """Run cost-optimized tournament based on hypothesis count and complexity"""
        
        if not hypotheses:
            raise ValueError("No hypotheses provided for tournament")
        
        # Determine tournament type
        tournament_type = self._determine_tournament_type(hypotheses, complexity, budget_limit)
        
        print(f"🏆 Running {tournament_type.value} tournament with {len(hypotheses)} hypotheses")
        
        # Apply statistical pre-filtering for larger sets
        pre_filtered = False
        if len(hypotheses) > 6:
            hypotheses = await self._statistical_pre_filter(hypotheses, issue, max_hypotheses=6)
            pre_filtered = True
            print(f"📊 Pre-filtered to top {len(hypotheses)} hypotheses")
        
        # Run appropriate tournament
        if tournament_type == TournamentType.SKIP:
            return self._skip_tournament(hypotheses[0] if hypotheses else None, tournament_type)
        elif tournament_type == TournamentType.STATISTICAL:
            return await self._statistical_tournament(hypotheses, issue, complexity)
        elif tournament_type == TournamentType.MINI_DEBATE:
            return await self._mini_debate_tournament(hypotheses, issue, complexity)
        else:
            return await self._full_tournament(hypotheses, issue, complexity, budget_limit)
    
    def _determine_tournament_type(
        self, 
        hypotheses: List[Hypothesis], 
        complexity: ComplexityLevel,
        budget_limit: float
    ) -> TournamentType:
        """Determine the most appropriate tournament type"""
        
        num_hypotheses = len(hypotheses)
        
        # Check each tournament type threshold
        for tournament_type, (min_h, max_h) in self.tournament_thresholds.items():
            if min_h <= num_hypotheses <= max_h:
                # Additional checks based on complexity and budget
                if tournament_type == TournamentType.FULL_TOURNAMENT:
                    if complexity == ComplexityLevel.SIMPLE or budget_limit < 3.0:
                        return TournamentType.MINI_DEBATE  # Downgrade
                elif tournament_type == TournamentType.MINI_DEBATE:
                    if complexity == ComplexityLevel.COMPLEX and budget_limit > 4.0:
                        return TournamentType.FULL_TOURNAMENT  # Upgrade
                
                return tournament_type
        
        # Default fallback
        return TournamentType.MINI_DEBATE
    
    async def _statistical_pre_filter(
        self, 
        hypotheses: List[Hypothesis], 
        issue: Issue,
        max_hypotheses: int = 6
    ) -> List[Hypothesis]:
        """Use statistical analysis to pre-filter hypotheses"""
        
        scored_hypotheses = []
        
        for hypothesis in hypotheses:
            score = await self._calculate_statistical_score(hypothesis, issue)
            scored_hypotheses.append((hypothesis, score))
        
        # Sort by composite score and take top N
        scored_hypotheses.sort(key=lambda x: x[1].composite_score, reverse=True)
        
        return [h for h, _ in scored_hypotheses[:max_hypotheses]]
    
    async def _calculate_statistical_score(
        self, 
        hypothesis: Hypothesis, 
        issue: Issue
    ) -> HypothesisScore:
        """Calculate comprehensive statistical score for hypothesis"""
        
        # Use cached score if available
        if self.cache_processor:
            cache_key = f"stat_score:{hypothesis.id}:{issue.title[:50]}"
            cached_score = self.cache_processor.cache.get('HYPOTHESIS_SCORE', cache_key)
            if cached_score:
                return cached_score
        
        # Calculate individual scores
        confidence = hypothesis.confidence
        
        # Evidence strength (based on evidence count and quality indicators)
        evidence_strength = min(len(hypothesis.evidence) * 0.2, 1.0)
        if any('stack trace' in e.lower() for e in hypothesis.evidence):
            evidence_strength += 0.2
        if any('error message' in e.lower() for e in hypothesis.evidence):
            evidence_strength += 0.15
        
        # Pattern matching with issue
        pattern_match = self._calculate_pattern_match(hypothesis, issue)
        
        # Consistency (based on alignment between title, description, root cause)
        consistency = self._calculate_consistency_score(hypothesis)
        
        # Specificity (more specific hypotheses score higher)
        specificity = self._calculate_specificity_score(hypothesis)
        
        # Feasibility (based on solution complexity and test plan)
        feasibility = self._calculate_feasibility_score(hypothesis)
        
        # Composite score
        composite_score = (
            confidence * self.scoring_weights['confidence'] +
            evidence_strength * self.scoring_weights['evidence_strength'] +
            pattern_match * self.scoring_weights['pattern_match'] +
            consistency * self.scoring_weights['consistency'] +
            specificity * self.scoring_weights['specificity'] +
            feasibility * self.scoring_weights['feasibility']
        )
        
        score = HypothesisScore(
            confidence=confidence,
            evidence_strength=evidence_strength,
            pattern_match=pattern_match,
            consistency=consistency,
            specificity=specificity,
            feasibility=feasibility,
            composite_score=composite_score
        )
        
        # Cache the score
        if self.cache_processor:
            self.cache_processor.cache.set('HYPOTHESIS_SCORE', cache_key, score, cost_saved=0.1)
        
        return score
    
    def _calculate_pattern_match(self, hypothesis: Hypothesis, issue: Issue) -> float:
        """Calculate how well hypothesis matches issue patterns"""
        score = 0.0
        
        issue_text = f"{issue.title} {issue.description} {issue.error_message or ''}".lower()
        hypothesis_text = f"{hypothesis.title} {hypothesis.description} {hypothesis.root_cause}".lower()
        
        # Word overlap
        issue_words = set(issue_text.split())
        hypothesis_words = set(hypothesis_text.split())
        
        if issue_words:
            overlap = len(issue_words.intersection(hypothesis_words))
            score += min(overlap / len(issue_words), 0.5)
        
        # Specific pattern matches
        if issue.error_message and issue.error_message.lower() in hypothesis_text:
            score += 0.3
        
        # Issue type alignment
        issue_type_keywords = {
            'bug_report': ['bug', 'error', 'issue', 'problem'],
            'stack_trace': ['exception', 'trace', 'stack', 'error'],
            'build_failure': ['build', 'compile', 'dependency', 'import']
        }
        
        keywords = issue_type_keywords.get(issue.issue_type.value, [])
        for keyword in keywords:
            if keyword in hypothesis_text:
                score += 0.1
        
        return min(score, 1.0)
    
    def _calculate_consistency_score(self, hypothesis: Hypothesis) -> float:
        """Calculate internal consistency of hypothesis"""
        score = 0.7  # Base consistency score
        
        # Check if root cause aligns with proposed solution
        root_cause_lower = hypothesis.root_cause.lower()
        solution_lower = hypothesis.proposed_solution.lower()
        
        # Simple heuristics for consistency
        problem_words = ['null', 'undefined', 'missing', 'invalid', 'timeout', 'connection', 'memory']
        solution_words = ['check', 'validate', 'fix', 'handle', 'increase', 'configure', 'optimize']
        
        has_problem_word = any(word in root_cause_lower for word in problem_words)
        has_solution_word = any(word in solution_lower for word in solution_words)
        
        if has_problem_word and has_solution_word:
            score += 0.2
        
        # Length consistency (not too brief, not too verbose)
        total_length = len(hypothesis.title) + len(hypothesis.description) + len(hypothesis.root_cause)
        if 100 < total_length < 1000:  # Reasonable length
            score += 0.1
        
        return min(score, 1.0)
    
    def _calculate_specificity_score(self, hypothesis: Hypothesis) -> float:
        """Calculate specificity of hypothesis (more specific = better)"""
        score = 0.0
        
        # Specific technical terms
        technical_terms = [
            'function', 'method', 'class', 'variable', 'parameter',
            'database', 'query', 'table', 'connection', 'transaction',
            'api', 'endpoint', 'request', 'response', 'status',
            'memory', 'cpu', 'thread', 'process', 'resource'
        ]
        
        text = f"{hypothesis.description} {hypothesis.root_cause} {hypothesis.proposed_solution}".lower()
        
        term_count = sum(1 for term in technical_terms if term in text)
        score += min(term_count * 0.1, 0.5)
        
        # Specific file mentions
        if any(keyword in text for keyword in ['.py', '.js', '.java', '.sql', 'line', 'file']):
            score += 0.2
        
        # Code examples or specific commands
        if any(char in text for char in ['()', '{}', '[]', '=', '->', '=>']):
            score += 0.15
        
        # Test plan specificity
        if hypothesis.test_plan:
            avg_step_length = statistics.mean(len(step) for step in hypothesis.test_plan)
            if avg_step_length > 20:  # Detailed test steps
                score += 0.15
        
        return min(score, 1.0)
    
    def _calculate_feasibility_score(self, hypothesis: Hypothesis) -> float:
        """Calculate feasibility of implementing the hypothesis"""
        score = 0.6  # Base feasibility
        
        solution_lower = hypothesis.proposed_solution.lower()
        
        # Feasible action words
        feasible_actions = ['fix', 'change', 'update', 'add', 'remove', 'configure', 'check']
        if any(action in solution_lower for action in feasible_actions):
            score += 0.2
        
        # Unfeasible indicators
        unfeasible_words = ['rewrite', 'replace entire', 'complete redesign', 'major refactor']
        if any(word in solution_lower for word in unfeasible_words):
            score -= 0.3
        
        # Test plan existence
        if hypothesis.test_plan and len(hypothesis.test_plan) > 0:
            score += 0.15
        
        # Supporting files mentioned
        if hypothesis.supporting_files:
            score += 0.05
        
        return max(min(score, 1.0), 0.1)  # Ensure minimum score
    
    async def _statistical_tournament(
        self, 
        hypotheses: List[Hypothesis], 
        issue: Issue, 
        complexity: ComplexityLevel
    ) -> TournamentResult:
        """Run statistical-only tournament"""
        
        scored_hypotheses = []
        
        for hypothesis in hypotheses:
            score = await self._calculate_statistical_score(hypothesis, issue)
            scored_hypotheses.append((hypothesis, score.composite_score))
        
        # Sort by score
        scored_hypotheses.sort(key=lambda x: x[1], reverse=True)
        
        # Update hypothesis statuses
        winner = scored_hypotheses[0][0]
        winner.status = HypothesisStatus.WINNER
        winner.tournament_score = scored_hypotheses[0][1] * 1000  # Scale for compatibility
        
        for hypothesis, score in scored_hypotheses[1:]:
            hypothesis.tournament_score = score * 1000
            if hypothesis.status == HypothesisStatus.PENDING:
                hypothesis.status = HypothesisStatus.ACTIVE
        
        return TournamentResult(
            winner=winner,
            rankings=scored_hypotheses,
            tournament_type=TournamentType.STATISTICAL,
            total_cost=0.1,  # Minimal cost for statistical analysis
            debates_conducted=0,
            statistical_pre_filtering=False,
            optimization_savings=2.5,  # Compared to full tournament
            metadata={"scoring_method": "statistical_analysis"}
        )
    
    async def _mini_debate_tournament(
        self, 
        hypotheses: List[Hypothesis], 
        issue: Issue, 
        complexity: ComplexityLevel
    ) -> TournamentResult:
        """Run mini tournament with 2-turn debates"""
        
        print(f"🥊 Mini debate tournament: {len(hypotheses)} hypotheses")
        
        # Pre-rank using statistical analysis
        scored_hypotheses = []
        for hypothesis in hypotheses:
            score = await self._calculate_statistical_score(hypothesis, issue)
            scored_hypotheses.append((hypothesis, score))
        
        scored_hypotheses.sort(key=lambda x: x[1].composite_score, reverse=True)
        
        # Run debates between top contenders only
        top_contenders = [h for h, _ in scored_hypotheses[:4]]  # Top 4 only
        
        debates_conducted = 0
        total_cost = 0.5  # Base cost for mini tournament
        
        if len(top_contenders) >= 2:
            # Quick pairwise comparison of top 2
            winner = await self._quick_debate(
                top_contenders[0], 
                top_contenders[1], 
                issue, 
                complexity
            )
            debates_conducted = 1
            total_cost += 0.8
        else:
            winner = top_contenders[0] if top_contenders else hypotheses[0]
        
        # Update statuses
        winner.status = HypothesisStatus.WINNER
        
        # Maintain rankings from statistical analysis
        rankings = [(h, score.composite_score) for h, score in scored_hypotheses]
        
        return TournamentResult(
            winner=winner,
            rankings=rankings,
            tournament_type=TournamentType.MINI_DEBATE,
            total_cost=total_cost,
            debates_conducted=debates_conducted,
            statistical_pre_filtering=len(hypotheses) > 4,
            optimization_savings=1.8,  # Significant savings vs full tournament
            metadata={"debate_turns": 2, "top_contenders": len(top_contenders)}
        )
    
    async def _quick_debate(
        self, 
        hypothesis1: Hypothesis, 
        hypothesis2: Hypothesis, 
        issue: Issue,
        complexity: ComplexityLevel
    ) -> Hypothesis:
        """Run a quick 2-turn debate between hypotheses"""
        
        # Create debate request
        request = TieredModelFactory.create_debate_request(
            prompt=f"""
            Quick debate between two debugging hypotheses:
            
            ISSUE: {issue.title}
            {issue.description[:200]}...
            
            HYPOTHESIS A: {hypothesis1.title}
            Root Cause: {hypothesis1.root_cause}
            Solution: {hypothesis1.proposed_solution}
            
            HYPOTHESIS B: {hypothesis2.title}  
            Root Cause: {hypothesis2.root_cause}
            Solution: {hypothesis2.proposed_solution}
            
            Conduct a quick 2-turn analysis. Which hypothesis is stronger and why?
            """,
            system_prompt="You are moderating a quick scientific debate. Be concise but thorough.",
            complexity=complexity,
            schema={
                "type": "object",
                "properties": {
                    "winner": {"type": "string", "enum": ["hypothesis_a", "hypothesis_b"]},
                    "reasoning": {"type": "string"},
                    "confidence": {"type": "number", "minimum": 0.0, "maximum": 1.0}
                },
                "required": ["winner", "reasoning", "confidence"]
            }
        )
        
        try:
            response = await self.model_tiering.process_request(request)
            result = json.loads(response.content)
            
            return hypothesis1 if result["winner"] == "hypothesis_a" else hypothesis2
            
        except Exception as e:
            print(f"Quick debate failed: {e}")
            # Fallback to statistical comparison
            score1 = await self._calculate_statistical_score(hypothesis1, issue)
            score2 = await self._calculate_statistical_score(hypothesis2, issue)
            
            return hypothesis1 if score1.composite_score > score2.composite_score else hypothesis2
    
    async def _full_tournament(
        self, 
        hypotheses: List[Hypothesis], 
        issue: Issue, 
        complexity: ComplexityLevel,
        budget_limit: float
    ) -> TournamentResult:
        """Run full tournament for complex scenarios"""
        
        # This would implement a full tournament similar to V1.0 but with optimizations
        # For now, fall back to mini tournament to save costs
        print("⚠️ Full tournament requested, falling back to optimized mini tournament")
        
        return await self._mini_debate_tournament(hypotheses, issue, complexity)
    
    def _skip_tournament(self, winner: Optional[Hypothesis], tournament_type: TournamentType) -> TournamentResult:
        """Handle case where no tournament is needed"""
        
        if winner:
            winner.status = HypothesisStatus.WINNER
            winner.tournament_score = 1000  # Default high score
        
        return TournamentResult(
            winner=winner,
            rankings=[(winner, 1.0)] if winner else [],
            tournament_type=tournament_type,
            total_cost=0.0,
            debates_conducted=0,
            statistical_pre_filtering=False,
            optimization_savings=3.0,  # Maximum savings
            metadata={"reason": "single_hypothesis_or_none"}
        )
    
    def get_tournament_cost_estimate(
        self, 
        hypotheses: List[Hypothesis], 
        complexity: ComplexityLevel
    ) -> Dict[TournamentType, float]:
        """Estimate costs for different tournament types"""
        
        num_hypotheses = len(hypotheses)
        
        return {
            TournamentType.SKIP: 0.0,
            TournamentType.STATISTICAL: 0.1,
            TournamentType.MINI_DEBATE: 0.5 + (num_hypotheses * 0.2),
            TournamentType.FULL_TOURNAMENT: 2.0 + (num_hypotheses * 0.5)
        }
    
    def analyze_optimization_impact(
        self, 
        results: List[TournamentResult]
    ) -> Dict[str, Any]:
        """Analyze the impact of tournament optimizations"""
        
        if not results:
            return {}
        
        total_savings = sum(r.optimization_savings for r in results)
        avg_cost = statistics.mean(r.total_cost for r in results)
        
        tournament_type_distribution = {}
        for result in results:
            t_type = result.tournament_type.value
            tournament_type_distribution[t_type] = tournament_type_distribution.get(t_type, 0) + 1
        
        return {
            "total_tournaments": len(results),
            "total_cost_savings": total_savings,
            "average_cost_per_tournament": avg_cost,
            "tournament_type_distribution": tournament_type_distribution,
            "statistical_pre_filtering_usage": sum(1 for r in results if r.statistical_pre_filtering),
            "average_debates_per_tournament": statistics.mean(r.debates_conducted for r in results),
            "efficiency_score": total_savings / len(results) if results else 0
        }