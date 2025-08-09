"""
Intelligent Triage System V2.0 - Classifies issue complexity for cost optimization
"""
import re
import json
from typing import Dict, List, Tuple, Optional
from enum import Enum
from dataclasses import dataclass
from pathlib import Path

import sys
from pathlib import Path

# Add parent directory to path for imports
sys.path.append(str(Path(__file__).parent.parent))

from core.data_structures import Issue, IssueType


class ComplexityLevel(Enum):
    SIMPLE = "simple"           # Pattern-based fixes, cost: ~$0.50
    MODERATE = "moderate"       # Light analysis, cost: ~$2.00  
    COMPLEX = "complex"         # Full systematic approach, cost: ~$4.00


@dataclass
class TriageResult:
    """Result of issue triage analysis"""
    complexity: ComplexityLevel
    confidence: float
    reasoning: str
    estimated_cost: float
    recommended_pipeline: str
    detected_patterns: List[str]
    risk_factors: List[str]


class IssueTriage:
    """Intelligent triage system for classifying debugging complexity"""
    
    def __init__(self):
        self.complexity_patterns = self._load_complexity_patterns()
        self.cost_estimates = {
            ComplexityLevel.SIMPLE: 0.50,
            ComplexityLevel.MODERATE: 2.00,
            ComplexityLevel.COMPLEX: 4.00
        }
    
    def classify_issue(self, issue: Issue, codebase_path: Optional[str] = None) -> TriageResult:
        """Classify issue complexity using multiple heuristics"""
        
        # Run all classification methods
        text_analysis = self._analyze_issue_text(issue)
        pattern_analysis = self._analyze_error_patterns(issue)
        context_analysis = self._analyze_context_complexity(issue, codebase_path)
        stack_trace_analysis = self._analyze_stack_trace_complexity(issue)
        
        # Combine results
        complexity_scores = {
            ComplexityLevel.SIMPLE: 0.0,
            ComplexityLevel.MODERATE: 0.0,
            ComplexityLevel.COMPLEX: 0.0
        }
        
        reasoning_parts = []
        detected_patterns = []
        risk_factors = []
        
        # Weight and combine analyses
        analyses = [
            (text_analysis, 0.25),
            (pattern_analysis, 0.35),
            (context_analysis, 0.25),
            (stack_trace_analysis, 0.15)
        ]
        
        for analysis, weight in analyses:
            for complexity, score in analysis['scores'].items():
                complexity_scores[complexity] += score * weight
            reasoning_parts.extend(analysis['reasoning'])
            detected_patterns.extend(analysis['patterns'])
            risk_factors.extend(analysis['risk_factors'])
        
        # Determine final complexity
        final_complexity = max(complexity_scores, key=complexity_scores.get)
        confidence = complexity_scores[final_complexity]
        
        # Apply safety thresholds
        if confidence < 0.6:
            # Low confidence - bump up one level for safety
            if final_complexity == ComplexityLevel.SIMPLE:
                final_complexity = ComplexityLevel.MODERATE
            elif final_complexity == ComplexityLevel.MODERATE:
                final_complexity = ComplexityLevel.COMPLEX
            confidence = 0.6  # Conservative confidence
        
        return TriageResult(
            complexity=final_complexity,
            confidence=confidence,
            reasoning="; ".join(reasoning_parts),
            estimated_cost=self.cost_estimates[final_complexity],
            recommended_pipeline=self._get_recommended_pipeline(final_complexity),
            detected_patterns=list(set(detected_patterns)),
            risk_factors=list(set(risk_factors))
        )
    
    def _analyze_issue_text(self, issue: Issue) -> Dict:
        """Analyze issue text for complexity indicators"""
        text = f"{issue.title} {issue.description}".lower()
        
        scores = {ComplexityLevel.SIMPLE: 0.0, ComplexityLevel.MODERATE: 0.0, ComplexityLevel.COMPLEX: 0.0}
        reasoning = []
        patterns = []
        risk_factors = []
        
        # Simple indicators
        simple_patterns = [
            r'\b(typo|spelling|syntax error|missing semicolon|undefined variable)\b',
            r'\b(null pointer|nullpointerexception|null reference)\b',
            r'\b(import error|module not found|package not found)\b',
            r'\b(indentation|spacing|formatting)\b'
        ]
        
        simple_matches = sum(1 for pattern in simple_patterns if re.search(pattern, text))
        if simple_matches > 0:
            scores[ComplexityLevel.SIMPLE] += 0.8
            reasoning.append(f"Found {simple_matches} simple error indicators")
            patterns.append("simple_syntax_error")
        
        # Moderate indicators
        moderate_patterns = [
            r'\b(authentication|authorization|login|session)\b',
            r'\b(database|sql|query|connection)\b',
            r'\b(api|rest|http|request|response)\b',
            r'\b(configuration|config|settings|environment)\b',
            r'\b(performance|slow|timeout|memory)\b'
        ]
        
        moderate_matches = sum(1 for pattern in moderate_patterns if re.search(pattern, text))
        if moderate_matches > 0:
            scores[ComplexityLevel.MODERATE] += 0.7
            reasoning.append(f"Found {moderate_matches} moderate complexity indicators")
            patterns.append("system_integration_issue")
        
        # Complex indicators
        complex_patterns = [
            r'\b(race condition|deadlock|concurrency|thread|async)\b',
            r'\b(distributed|microservice|cluster|scale)\b',
            r'\b(intermittent|random|sometimes|occasionally)\b',
            r'\b(production only|environment specific|works locally)\b',
            r'\b(memory leak|garbage collection|resource)\b',
            r'\b(security|vulnerability|exploit|injection)\b'
        ]
        
        complex_matches = sum(1 for pattern in complex_patterns if re.search(pattern, text))
        if complex_matches > 0:
            scores[ComplexityLevel.COMPLEX] += 0.9
            reasoning.append(f"Found {complex_matches} complex issue indicators")
            patterns.append("complex_system_issue")
            risk_factors.append("high_complexity_domain")
        
        # Text length analysis
        word_count = len(text.split())
        if word_count < 20:
            scores[ComplexityLevel.SIMPLE] += 0.3
            reasoning.append("Brief description suggests simple issue")
        elif word_count > 100:
            scores[ComplexityLevel.COMPLEX] += 0.4
            reasoning.append("Detailed description suggests complex issue")
            risk_factors.append("extensive_context_needed")
        
        return {
            'scores': scores,
            'reasoning': reasoning,
            'patterns': patterns,
            'risk_factors': risk_factors
        }
    
    def _analyze_error_patterns(self, issue: Issue) -> Dict:
        """Analyze error messages and types for complexity patterns"""
        scores = {ComplexityLevel.SIMPLE: 0.0, ComplexityLevel.MODERATE: 0.0, ComplexityLevel.COMPLEX: 0.0}
        reasoning = []
        patterns = []
        risk_factors = []
        
        error_msg = issue.error_message or ""
        
        if not error_msg:
            scores[ComplexityLevel.MODERATE] += 0.3
            reasoning.append("No specific error message increases complexity")
            risk_factors.append("vague_error_description")
            return {'scores': scores, 'reasoning': reasoning, 'patterns': patterns, 'risk_factors': risk_factors}
        
        error_lower = error_msg.lower()
        
        # Simple error patterns
        simple_errors = [
            'syntaxerror', 'nameerror', 'typeerror', 'attributeerror',
            'importerror', 'modulenotfounderror', 'indentationerror'
        ]
        
        if any(err in error_lower for err in simple_errors):
            scores[ComplexityLevel.SIMPLE] += 0.9
            reasoning.append("Standard language error suggests simple fix")
            patterns.append("language_syntax_error")
        
        # Moderate error patterns  
        moderate_errors = [
            'connectionerror', 'timeouterror', 'httperror', 'databaseerror',
            'authenticationerror', 'permissionerror', 'configurationerror'
        ]
        
        if any(err in error_lower for err in moderate_errors):
            scores[ComplexityLevel.MODERATE] += 0.8
            reasoning.append("System/integration error requires moderate analysis")
            patterns.append("integration_error")
        
        # Complex error patterns
        complex_errors = [
            'segmentation fault', 'memory', 'deadlock', 'race condition',
            'stackoverflow', 'heap', 'garbage collection', 'thread'
        ]
        
        if any(err in error_lower for err in complex_errors):
            scores[ComplexityLevel.COMPLEX] += 0.9
            reasoning.append("System-level error indicates high complexity")
            patterns.append("system_level_error")
            risk_factors.append("requires_deep_analysis")
        
        # Error message clarity
        if len(error_msg.split()) < 5:
            scores[ComplexityLevel.SIMPLE] += 0.2
            reasoning.append("Short error message suggests focused issue")
        elif 'unknown' in error_lower or 'unexpected' in error_lower:
            scores[ComplexityLevel.COMPLEX] += 0.4
            reasoning.append("Vague error terms increase complexity")
            risk_factors.append("unclear_root_cause")
        
        return {
            'scores': scores,
            'reasoning': reasoning,
            'patterns': patterns,
            'risk_factors': risk_factors
        }
    
    def _analyze_stack_trace_complexity(self, issue: Issue) -> Dict:
        """Analyze stack trace for complexity indicators"""
        scores = {ComplexityLevel.SIMPLE: 0.0, ComplexityLevel.MODERATE: 0.0, ComplexityLevel.COMPLEX: 0.0}
        reasoning = []
        patterns = []
        risk_factors = []
        
        stack_trace = issue.stack_trace or ""
        
        if not stack_trace:
            scores[ComplexityLevel.SIMPLE] += 0.2
            reasoning.append("No stack trace suggests simple issue or needs investigation")
            return {'scores': scores, 'reasoning': reasoning, 'patterns': patterns, 'risk_factors': risk_factors}
        
        # Count stack frames
        lines = stack_trace.split('\n')
        frame_count = len([line for line in lines if re.search(r'at |File "|  line', line)])
        
        if frame_count <= 3:
            scores[ComplexityLevel.SIMPLE] += 0.7
            reasoning.append(f"Short stack trace ({frame_count} frames) suggests focused issue")
            patterns.append("shallow_call_stack")
        elif frame_count <= 10:
            scores[ComplexityLevel.MODERATE] += 0.6
            reasoning.append(f"Medium stack trace ({frame_count} frames) suggests moderate complexity")
            patterns.append("medium_call_stack")
        else:
            scores[ComplexityLevel.COMPLEX] += 0.8
            reasoning.append(f"Deep stack trace ({frame_count} frames) suggests complex call flow")
            patterns.append("deep_call_stack")
            risk_factors.append("complex_execution_path")
        
        # Analyze stack trace content
        trace_lower = stack_trace.lower()
        
        # External library involvement
        external_libs = ['node_modules', 'site-packages', 'lib/', 'vendor/', 'third_party']
        external_count = sum(1 for lib in external_libs if lib in trace_lower)
        
        if external_count > 0:
            scores[ComplexityLevel.MODERATE] += 0.5
            reasoning.append(f"External library involvement ({external_count} detected)")
            patterns.append("external_dependency_involved")
        
        # Framework complexity
        frameworks = ['spring', 'django', 'rails', 'express', 'react', 'angular']
        framework_count = sum(1 for fw in frameworks if fw in trace_lower)
        
        if framework_count > 1:
            scores[ComplexityLevel.COMPLEX] += 0.6
            reasoning.append("Multiple frameworks in stack trace")
            risk_factors.append("framework_interaction_complexity")
        elif framework_count == 1:
            scores[ComplexityLevel.MODERATE] += 0.3
            reasoning.append("Framework-related issue")
        
        return {
            'scores': scores,
            'reasoning': reasoning,
            'patterns': patterns,
            'risk_factors': risk_factors
        }
    
    def _analyze_context_complexity(self, issue: Issue, codebase_path: Optional[str]) -> Dict:
        """Analyze contextual factors for complexity"""
        scores = {ComplexityLevel.SIMPLE: 0.0, ComplexityLevel.MODERATE: 0.0, ComplexityLevel.COMPLEX: 0.0}
        reasoning = []
        patterns = []
        risk_factors = []
        
        # Issue type analysis
        if issue.issue_type == IssueType.STACK_TRACE:
            scores[ComplexityLevel.SIMPLE] += 0.6
            reasoning.append("Stack trace provides clear error location")
            patterns.append("traceable_error")
        elif issue.issue_type == IssueType.BUG_REPORT:
            scores[ComplexityLevel.MODERATE] += 0.5
            reasoning.append("Bug report requires investigation")
        elif issue.issue_type == IssueType.BUILD_FAILURE:
            scores[ComplexityLevel.MODERATE] += 0.4
            reasoning.append("Build failure typically has clear resolution path")
        
        # Priority analysis
        if issue.priority.value >= 4:  # CRITICAL
            scores[ComplexityLevel.COMPLEX] += 0.3
            reasoning.append("Critical priority suggests complex impact")
            risk_factors.append("high_business_impact")
        
        # Reproduction steps analysis
        if issue.steps_to_reproduce:
            step_count = len(issue.steps_to_reproduce)
            if step_count <= 3:
                scores[ComplexityLevel.SIMPLE] += 0.4
                reasoning.append(f"Simple reproduction ({step_count} steps)")
                patterns.append("easily_reproducible")
            elif step_count <= 8:
                scores[ComplexityLevel.MODERATE] += 0.3
                reasoning.append(f"Moderate reproduction complexity ({step_count} steps)")
            else:
                scores[ComplexityLevel.COMPLEX] += 0.5
                reasoning.append(f"Complex reproduction process ({step_count} steps)")
                risk_factors.append("complex_reproduction")
        else:
            scores[ComplexityLevel.COMPLEX] += 0.3
            reasoning.append("No reproduction steps increases uncertainty")
            risk_factors.append("unclear_reproduction")
        
        # Environment context
        if issue.environment:
            env_complexity = len(issue.environment)
            if env_complexity > 5:
                scores[ComplexityLevel.COMPLEX] += 0.4
                reasoning.append("Complex environment setup")
                risk_factors.append("environment_dependent")
        
        # Codebase analysis (if path provided)
        if codebase_path and Path(codebase_path).exists():
            codebase_stats = self._analyze_codebase_complexity(codebase_path)
            if codebase_stats['file_count'] > 100:
                scores[ComplexityLevel.COMPLEX] += 0.2
                reasoning.append("Large codebase increases search complexity")
                risk_factors.append("large_codebase")
            elif codebase_stats['file_count'] < 10:
                scores[ComplexityLevel.SIMPLE] += 0.2
                reasoning.append("Small codebase simplifies debugging")
        
        return {
            'scores': scores,
            'reasoning': reasoning,
            'patterns': patterns,
            'risk_factors': risk_factors
        }
    
    def _analyze_codebase_complexity(self, codebase_path: str) -> Dict:
        """Quick analysis of codebase complexity"""
        path = Path(codebase_path)
        
        # Count source files
        extensions = ['.py', '.js', '.ts', '.java', '.cpp', '.c', '.cs', '.rb', '.php', '.go']
        file_count = sum(1 for ext in extensions for _ in path.rglob(f'*{ext}'))
        
        # Count directories
        dir_count = sum(1 for _ in path.rglob('*') if _.is_dir())
        
        # Check for complexity indicators
        complexity_files = ['docker-compose.yml', 'kubernetes/', 'microservices/', '.github/workflows/']
        complexity_indicators = sum(1 for indicator in complexity_files 
                                  if (path / indicator).exists() or list(path.rglob(indicator)))
        
        return {
            'file_count': file_count,
            'dir_count': dir_count,
            'complexity_indicators': complexity_indicators
        }
    
    def _get_recommended_pipeline(self, complexity: ComplexityLevel) -> str:
        """Get recommended processing pipeline for complexity level"""
        pipeline_map = {
            ComplexityLevel.SIMPLE: "fast_track",
            ComplexityLevel.MODERATE: "balanced",
            ComplexityLevel.COMPLEX: "full_systematic"
        }
        return pipeline_map[complexity]
    
    def _load_complexity_patterns(self) -> Dict:
        """Load pre-defined complexity patterns"""
        # This would typically load from a configuration file
        # For now, we'll define inline
        return {
            'simple_patterns': [
                'syntax_error', 'import_error', 'typo', 'missing_semicolon',
                'undefined_variable', 'null_reference'
            ],
            'moderate_patterns': [
                'database_connection', 'api_error', 'authentication_failed',
                'configuration_issue', 'permission_denied'
            ],
            'complex_patterns': [
                'race_condition', 'memory_leak', 'distributed_system',
                'concurrency_issue', 'performance_degradation'
            ]
        }
    
    def get_complexity_distribution(self, issues: List[Issue]) -> Dict[ComplexityLevel, int]:
        """Analyze complexity distribution across multiple issues"""
        distribution = {level: 0 for level in ComplexityLevel}
        
        for issue in issues:
            result = self.classify_issue(issue)
            distribution[result.complexity] += 1
        
        return distribution
    
    def estimate_batch_cost(self, issues: List[Issue]) -> float:
        """Estimate total cost for processing a batch of issues"""
        total_cost = 0.0
        
        for issue in issues:
            result = self.classify_issue(issue)
            total_cost += result.estimated_cost
        
        return total_cost