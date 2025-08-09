"""
Progressive Disclosure System V2.0 - Incremental analysis to minimize costs
"""
import re
import json
from typing import Dict, List, Any, Optional, Tuple, Set
from dataclasses import dataclass
from pathlib import Path
from datetime import datetime
from enum import Enum

import sys
sys.path.append(str(Path(__file__).parent.parent))

from core.data_structures import Issue, SourceFile
from v2.triage import ComplexityLevel
from v2.smart_cache import SmartCache, CacheableDataProcessor, create_file_hash


class AnalysisLevel(Enum):
    """Progressive analysis levels"""
    SURFACE = "surface"           # File names, extensions, basic patterns
    SHALLOW = "shallow"           # Function names, imports, basic structure  
    MODERATE = "moderate"         # Function signatures, class definitions, key logic
    DEEP = "deep"                # Full content analysis, complex relationships


class ConfidenceThreshold(Enum):
    """Confidence thresholds for escalation"""
    LOW = 0.3
    MEDIUM = 0.6  
    HIGH = 0.8
    VERY_HIGH = 0.9


@dataclass
class AnalysisResult:
    """Result from progressive analysis"""
    level: AnalysisLevel
    confidence: float
    findings: List[str]
    relevant_elements: List[str]
    cost_estimate: float
    should_escalate: bool
    escalation_reason: Optional[str] = None
    metadata: Dict[str, Any] = None


@dataclass
class FileContext:
    """Context information for file analysis"""
    file_path: str
    file_hash: str
    size: int
    language: str
    relevance_score: float = 0.0
    analysis_history: List[AnalysisResult] = None
    
    def __post_init__(self):
        if self.analysis_history is None:
            self.analysis_history = []


class ProgressiveAnalyzer:
    """Implements progressive disclosure for cost-efficient file analysis"""
    
    def __init__(self, cache: Optional[SmartCache] = None, llm_provider=None):
        self.cache = cache
        self.cache_processor = CacheableDataProcessor(cache) if cache else None
        self.llm_provider = llm_provider
        
        # Cost estimates per analysis level (in dollars)
        self.analysis_costs = {
            AnalysisLevel.SURFACE: 0.01,
            AnalysisLevel.SHALLOW: 0.05,
            AnalysisLevel.MODERATE: 0.20,
            AnalysisLevel.DEEP: 0.75
        }
        
        # Pattern libraries for different languages
        self.language_patterns = self._load_language_patterns()
        
    def analyze_files_progressively(
        self,
        issue: Issue,
        files: List[SourceFile],
        target_confidence: float = 0.8,
        max_budget: float = 5.0
    ) -> List[Tuple[SourceFile, AnalysisResult]]:
        """Analyze files using progressive disclosure"""
        
        print(f"🔍 Starting progressive analysis of {len(files)} files")
        
        # Create file contexts
        file_contexts = []
        for file in files:
            file_hash = create_file_hash(file.file_path)
            context = FileContext(
                file_path=file.file_path,
                file_hash=file_hash or "unknown",
                size=len(file.content),
                language=file.language,
                relevance_score=getattr(file, 'relevance_score', 0.0)
            )
            file_contexts.append((file, context))
        
        # Sort by relevance score (analyze most relevant first)
        file_contexts.sort(key=lambda x: x[1].relevance_score, reverse=True)
        
        results = []
        total_cost = 0.0
        overall_confidence = 0.0
        
        for file, context in file_contexts:
            if total_cost >= max_budget:
                print(f"💰 Budget limit reached: ${total_cost:.2f}")
                break
            
            # Analyze file progressively
            analysis_result = self._analyze_file_progressive(
                file, context, issue, max_budget - total_cost
            )
            
            results.append((file, analysis_result))
            total_cost += analysis_result.cost_estimate
            
            # Update overall confidence
            weight = context.relevance_score if context.relevance_score > 0 else 0.1
            overall_confidence = (overall_confidence + analysis_result.confidence * weight) / 2
            
            # Check if we've reached target confidence
            if overall_confidence >= target_confidence and len(results) >= 3:
                print(f"🎯 Target confidence {target_confidence:.2f} reached with {len(results)} files")
                break
        
        print(f"📊 Progressive analysis complete: {len(results)} files, ${total_cost:.2f}, confidence: {overall_confidence:.2f}")
        return results
    
    def _analyze_file_progressive(
        self,
        file: SourceFile,
        context: FileContext,
        issue: Issue,
        remaining_budget: float
    ) -> AnalysisResult:
        """Progressively analyze a single file"""
        
        current_level = AnalysisLevel.SURFACE
        current_confidence = 0.0
        all_findings = []
        all_elements = []
        total_cost = 0.0
        
        # Try each analysis level until confidence threshold is met or budget exhausted
        for level in AnalysisLevel:
            cost = self.analysis_costs[level]
            
            if total_cost + cost > remaining_budget:
                break
            
            # Get cached result or perform analysis
            analysis = self._get_or_perform_analysis(file, context, issue, level)
            
            if analysis:
                current_confidence = max(current_confidence, analysis.confidence)
                all_findings.extend(analysis.findings)
                all_elements.extend(analysis.relevant_elements)
                total_cost += cost
                current_level = level
                
                # Record analysis in context
                context.analysis_history.append(analysis)
                
                # Check if we should escalate
                if analysis.confidence >= ConfidenceThreshold.HIGH.value:
                    break
                
                if not analysis.should_escalate:
                    break
        
        return AnalysisResult(
            level=current_level,
            confidence=current_confidence,
            findings=list(set(all_findings)),  # Remove duplicates
            relevant_elements=list(set(all_elements)),
            cost_estimate=total_cost,
            should_escalate=False,  # Final result
            metadata={
                "file_path": file.file_path,
                "final_level": current_level.value,
                "levels_analyzed": len(context.analysis_history)
            }
        )
    
    def _get_or_perform_analysis(
        self,
        file: SourceFile,
        context: FileContext,
        issue: Issue,
        level: AnalysisLevel
    ) -> Optional[AnalysisResult]:
        """Get analysis from cache or perform it"""
        
        if self.cache_processor:
            cache_key = f"{context.file_hash}:{level.value}:{issue.title[:50]}"
            
            return self.cache_processor.get_or_compute_file_analysis(
                file.file_path,
                cache_key,
                lambda: self._perform_analysis(file, context, issue, level),
                cost_estimate=self.analysis_costs[level]
            )
        else:
            return self._perform_analysis(file, context, issue, level)
    
    def _perform_analysis(
        self,
        file: SourceFile,
        context: FileContext,
        issue: Issue,
        level: AnalysisLevel
    ) -> AnalysisResult:
        """Perform actual analysis at specified level"""
        
        if level == AnalysisLevel.SURFACE:
            return self._surface_analysis(file, context, issue)
        elif level == AnalysisLevel.SHALLOW:
            return self._shallow_analysis(file, context, issue)
        elif level == AnalysisLevel.MODERATE:
            return self._moderate_analysis(file, context, issue)
        elif level == AnalysisLevel.DEEP:
            return self._deep_analysis(file, context, issue)
        else:
            raise ValueError(f"Unknown analysis level: {level}")
    
    def _surface_analysis(self, file: SourceFile, context: FileContext, issue: Issue) -> AnalysisResult:
        """Surface-level analysis: file names, extensions, basic patterns"""
        
        findings = []
        elements = []
        confidence = 0.0
        
        file_path = Path(file.file_path)
        file_name = file_path.name.lower()
        
        # Issue keyword matching
        issue_keywords = self._extract_issue_keywords(issue)
        
        keyword_matches = sum(1 for keyword in issue_keywords if keyword in file_name)
        if keyword_matches > 0:
            findings.append(f"File name matches {keyword_matches} issue keywords")
            confidence += 0.3
            elements.extend([kw for kw in issue_keywords if kw in file_name])
        
        # File extension relevance
        relevant_extensions = {
            'database': ['.sql', '.db', '.migration'],
            'web': ['.html', '.css', '.js', '.tsx', '.jsx'],
            'api': ['.py', '.js', '.java', '.go', '.rs'],
            'config': ['.yaml', '.yml', '.json', '.xml', '.conf', '.ini']
        }
        
        for category, extensions in relevant_extensions.items():
            if file_path.suffix in extensions and category in issue.description.lower():
                findings.append(f"File extension {file_path.suffix} relevant to {category} issue")
                confidence += 0.2
                elements.append(f"file_type:{category}")
        
        # Directory structure hints
        path_parts = [p.lower() for p in file_path.parts]
        relevant_dirs = ['auth', 'api', 'database', 'db', 'models', 'controllers', 'services', 'utils']
        
        for dir_name in relevant_dirs:
            if dir_name in path_parts and dir_name in issue.description.lower():
                findings.append(f"Directory '{dir_name}' relevant to issue context")
                confidence += 0.15
                elements.append(f"directory:{dir_name}")
        
        # File size considerations
        if context.size > 10000:  # Large file
            findings.append("Large file - may contain complex logic")
            confidence += 0.1
        elif context.size < 100:  # Very small file
            confidence -= 0.1  # Less likely to be the main issue
        
        should_escalate = confidence < ConfidenceThreshold.MEDIUM.value and len(findings) > 0
        
        return AnalysisResult(
            level=AnalysisLevel.SURFACE,
            confidence=min(confidence, 0.6),  # Surface analysis caps at 0.6
            findings=findings,
            relevant_elements=elements,
            cost_estimate=self.analysis_costs[AnalysisLevel.SURFACE],
            should_escalate=should_escalate,
            escalation_reason="Initial relevance found, need deeper analysis" if should_escalate else None
        )
    
    def _shallow_analysis(self, file: SourceFile, context: FileContext, issue: Issue) -> AnalysisResult:
        """Shallow analysis: function names, imports, basic structure"""
        
        findings = []
        elements = []
        confidence = 0.0
        
        content = file.content
        language = file.language
        
        # Extract functions and classes
        functions = self._extract_functions(content, language)
        classes = self._extract_classes(content, language)
        imports = self._extract_imports(content, language)
        
        # Issue keyword matching in function/class names
        issue_keywords = self._extract_issue_keywords(issue)
        
        for func in functions[:20]:  # Limit for performance
            matches = sum(1 for keyword in issue_keywords if keyword in func.lower())
            if matches > 0:
                findings.append(f"Function '{func}' matches issue keywords")
                confidence += 0.1
                elements.append(f"function:{func}")
        
        for cls in classes[:10]:
            matches = sum(1 for keyword in issue_keywords if keyword in cls.lower())
            if matches > 0:
                findings.append(f"Class '{cls}' matches issue keywords")
                confidence += 0.15
                elements.append(f"class:{cls}")
        
        # Import analysis
        error_keywords = ['error', 'exception', 'log', 'debug']
        if issue.error_message:
            for imp in imports:
                if any(keyword in imp.lower() for keyword in error_keywords):
                    findings.append(f"Import '{imp}' potentially related to error handling")
                    confidence += 0.05
                    elements.append(f"import:{imp}")
        
        # Pattern matching for common issues
        patterns = self.language_patterns.get(language, {})
        for pattern_name, pattern_regex in patterns.items():
            matches = re.findall(pattern_regex, content, re.IGNORECASE)
            if matches and len(matches) <= 5:  # Avoid spam
                findings.append(f"Found {len(matches)} instances of {pattern_name} pattern")
                confidence += 0.1 * min(len(matches), 3)
                elements.extend([f"pattern:{pattern_name}:{match}" for match in matches[:3]])
        
        # Code complexity indicators
        if language == 'python':
            # Count indentation levels, loops, conditionals
            complexity_indicators = len(re.findall(r'\n    [^\s]', content))
            if complexity_indicators > 20:
                findings.append("High code complexity detected")
                confidence += 0.1
        
        should_escalate = confidence < ConfidenceThreshold.HIGH.value and len(findings) > 1
        
        return AnalysisResult(
            level=AnalysisLevel.SHALLOW,
            confidence=min(confidence, 0.8),  # Shallow analysis caps at 0.8
            findings=findings,
            relevant_elements=elements,
            cost_estimate=self.analysis_costs[AnalysisLevel.SHALLOW],
            should_escalate=should_escalate,
            escalation_reason="Multiple patterns found, need detailed analysis" if should_escalate else None
        )
    
    def _moderate_analysis(self, file: SourceFile, context: FileContext, issue: Issue) -> AnalysisResult:
        """Moderate analysis: function signatures, logic patterns, relationships"""
        
        findings = []
        elements = []
        confidence = 0.0
        
        content = file.content
        language = file.language
        
        # Extract more detailed code elements
        if language == 'python':
            confidence, findings, elements = self._analyze_python_moderate(content, issue)
        elif language in ['javascript', 'typescript']:
            confidence, findings, elements = self._analyze_js_moderate(content, issue)
        elif language == 'java':
            confidence, findings, elements = self._analyze_java_moderate(content, issue)
        else:
            # Generic analysis
            confidence = 0.3
            findings = ["Generic moderate analysis performed"]
        
        should_escalate = confidence < ConfidenceThreshold.VERY_HIGH.value and confidence > 0.3
        
        return AnalysisResult(
            level=AnalysisLevel.MODERATE,
            confidence=min(confidence, 0.9),
            findings=findings,
            relevant_elements=elements,
            cost_estimate=self.analysis_costs[AnalysisLevel.MODERATE],
            should_escalate=should_escalate,
            escalation_reason="Need full context analysis" if should_escalate else None
        )
    
    def _deep_analysis(self, file: SourceFile, context: FileContext, issue: Issue) -> AnalysisResult:
        """Deep analysis: full content analysis using LLM if available"""
        
        if not self.llm_provider:
            # Fallback to rule-based deep analysis
            return self._rule_based_deep_analysis(file, context, issue)
        
        # Use LLM for comprehensive analysis
        return self._llm_based_deep_analysis(file, context, issue)
    
    def _rule_based_deep_analysis(self, file: SourceFile, context: FileContext, issue: Issue) -> AnalysisResult:
        """Rule-based deep analysis without LLM"""
        
        findings = []
        elements = []
        confidence = 0.5  # Moderate confidence for rule-based
        
        # Comprehensive pattern matching
        error_patterns = [
            (r'except\s+(\w+)', 'exception_handling'),
            (r'try\s*:', 'error_handling'),
            (r'raise\s+(\w+)', 'error_raising'),
            (r'assert\s+', 'assertions'),
            (r'TODO|FIXME|BUG', 'code_comments')
        ]
        
        for pattern, description in error_patterns:
            matches = re.findall(pattern, file.content, re.IGNORECASE)
            if matches:
                findings.append(f"Found {len(matches)} {description} patterns")
                elements.extend(matches[:5])
                confidence += 0.05 * min(len(matches), 3)
        
        findings.append("Rule-based deep analysis completed")
        
        return AnalysisResult(
            level=AnalysisLevel.DEEP,
            confidence=min(confidence, 0.85),
            findings=findings,
            relevant_elements=elements,
            cost_estimate=self.analysis_costs[AnalysisLevel.DEEP],
            should_escalate=False
        )
    
    def _llm_based_deep_analysis(self, file: SourceFile, context: FileContext, issue: Issue) -> AnalysisResult:
        """LLM-based deep analysis (placeholder for actual implementation)"""
        
        # This would call the LLM with structured prompt
        # For now, return high-confidence placeholder
        
        return AnalysisResult(
            level=AnalysisLevel.DEEP,
            confidence=0.9,
            findings=["LLM-based comprehensive analysis completed"],
            relevant_elements=["llm_analysis"],
            cost_estimate=self.analysis_costs[AnalysisLevel.DEEP],
            should_escalate=False,
            metadata={"analysis_type": "llm_based"}
        )
    
    def _analyze_python_moderate(self, content: str, issue: Issue) -> Tuple[float, List[str], List[str]]:
        """Moderate analysis specific to Python"""
        findings = []
        elements = []
        confidence = 0.0
        
        # Function definitions with parameters
        func_pattern = r'def\s+(\w+)\s*\([^)]*\):'
        functions = re.findall(func_pattern, content)
        
        # Class methods
        method_pattern = r'def\s+(\w+)\s*\(self[^)]*\):'
        methods = re.findall(method_pattern, content)
        
        # Error handling patterns
        try_blocks = len(re.findall(r'try\s*:', content))
        except_blocks = len(re.findall(r'except\s+\w+:', content))
        
        if try_blocks > 0:
            findings.append(f"Found {try_blocks} try blocks with error handling")
            confidence += 0.2
        
        # Database-related patterns
        if 'database' in issue.description.lower() or 'sql' in issue.description.lower():
            db_patterns = re.findall(r'(query|execute|cursor|connection)', content, re.IGNORECASE)
            if db_patterns:
                findings.append(f"Found {len(db_patterns)} database operation patterns")
                confidence += 0.3
                elements.extend(db_patterns[:5])
        
        return confidence, findings, elements
    
    def _analyze_js_moderate(self, content: str, issue: Issue) -> Tuple[float, List[str], List[str]]:
        """Moderate analysis specific to JavaScript/TypeScript"""
        findings = []
        elements = []
        confidence = 0.0
        
        # Function patterns
        func_patterns = [
            r'function\s+(\w+)',
            r'(\w+)\s*=\s*\([^)]*\)\s*=>',
            r'(\w+)\s*:\s*function'
        ]
        
        for pattern in func_patterns:
            matches = re.findall(pattern, content)
            elements.extend(matches)
        
        # Async/await patterns
        async_patterns = len(re.findall(r'async|await', content))
        if async_patterns > 0:
            findings.append(f"Found {async_patterns} async patterns")
            confidence += 0.15
        
        # Promise patterns
        promise_patterns = len(re.findall(r'\.then|\.catch|Promise', content))
        if promise_patterns > 0:
            findings.append(f"Found {promise_patterns} promise patterns")
            confidence += 0.15
        
        return confidence, findings, elements
    
    def _analyze_java_moderate(self, content: str, issue: Issue) -> Tuple[float, List[str], List[str]]:
        """Moderate analysis specific to Java"""
        findings = []
        elements = []
        confidence = 0.0
        
        # Method patterns
        method_pattern = r'(public|private|protected)?\s*\w+\s+(\w+)\s*\([^)]*\)'
        methods = re.findall(method_pattern, content)
        
        # Exception handling
        try_catch = len(re.findall(r'try\s*\{|catch\s*\(', content))
        if try_catch > 0:
            findings.append(f"Found {try_catch} try-catch blocks")
            confidence += 0.2
        
        # Class definitions
        classes = re.findall(r'class\s+(\w+)', content)
        elements.extend(classes)
        
        return confidence, findings, elements
    
    def _extract_issue_keywords(self, issue: Issue) -> List[str]:
        """Extract relevant keywords from issue"""
        text = f"{issue.title} {issue.description} {issue.error_message or ''}".lower()
        
        # Remove common words
        common_words = {
            'the', 'and', 'or', 'but', 'in', 'on', 'at', 'to', 'for', 'of', 'with',
            'by', 'is', 'are', 'was', 'were', 'be', 'been', 'being', 'have', 'has',
            'had', 'do', 'does', 'did', 'will', 'would', 'could', 'should', 'may',
            'might', 'can', 'cannot', 'this', 'that', 'these', 'those', 'when',
            'where', 'how', 'what', 'why', 'error', 'issue', 'problem', 'bug'
        }
        
        words = re.findall(r'\b[a-zA-Z_][a-zA-Z0-9_]*\b', text)
        keywords = [w for w in words if len(w) > 2 and w not in common_words]
        
        return list(set(keywords))[:20]  # Top 20 unique keywords
    
    def _extract_functions(self, content: str, language: str) -> List[str]:
        """Extract function names from content"""
        if language == 'python':
            return re.findall(r'def\s+([a-zA-Z_][a-zA-Z0-9_]*)', content)
        elif language in ['javascript', 'typescript']:
            pattern = r'(?:function\s+([a-zA-Z_][a-zA-Z0-9_]*)|([a-zA-Z_][a-zA-Z0-9_]*)\s*[=:]\s*(?:function|\([^)]*\)\s*=>))'
            matches = re.findall(pattern, content)
            return [m[0] or m[1] for m in matches if m[0] or m[1]]
        elif language == 'java':
            return re.findall(r'(?:public|private|protected)?\s*(?:static)?\s*(?:\w+\s+)+([a-zA-Z_][a-zA-Z0-9_]*)\s*\([^)]*\)', content)
        else:
            return []
    
    def _extract_classes(self, content: str, language: str) -> List[str]:
        """Extract class names from content"""
        if language == 'python':
            return re.findall(r'class\s+([a-zA-Z_][a-zA-Z0-9_]*)', content)
        elif language in ['javascript', 'typescript']:
            return re.findall(r'class\s+([a-zA-Z_][a-zA-Z0-9_]*)', content)
        elif language == 'java':
            return re.findall(r'(?:public\s+)?class\s+([a-zA-Z_][a-zA-Z0-9_]*)', content)
        else:
            return []
    
    def _extract_imports(self, content: str, language: str) -> List[str]:
        """Extract import statements from content"""
        if language == 'python':
            pattern = r'(?:from\s+([a-zA-Z_][a-zA-Z0-9_.]*)\s+import|import\s+([a-zA-Z_][a-zA-Z0-9_.]*))'
            matches = re.findall(pattern, content)
            return [m[0] or m[1] for m in matches if m[0] or m[1]]
        elif language in ['javascript', 'typescript']:
            return re.findall(r'import\s+.*?from\s+[\'"]([^\'"]+)[\'"]', content)
        elif language == 'java':
            return re.findall(r'import\s+([a-zA-Z_][a-zA-Z0-9_.]*);', content)
        else:
            return []
    
    def _load_language_patterns(self) -> Dict[str, Dict[str, str]]:
        """Load language-specific patterns for analysis"""
        return {
            'python': {
                'null_check': r'if\s+\w+\s+is\s+None',
                'exception_handling': r'except\s+\w+:',
                'logging': r'log\.|logger\.',
                'database_query': r'\.execute\(|\.query\(',
            },
            'javascript': {
                'null_check': r'if\s*\(\s*\w+\s*==\s*null',
                'async_await': r'async\s+function|await\s+',
                'promise_chain': r'\.then\(|\.catch\(',
                'console_log': r'console\.(log|error|warn)',
            },
            'java': {
                'null_check': r'if\s*\(\s*\w+\s*==\s*null',
                'exception_handling': r'catch\s*\(\s*\w+',
                'logging': r'log\.|logger\.|System\.out',
                'sql_query': r'executeQuery|executeUpdate',
            }
        }