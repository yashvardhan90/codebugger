"""
Hybrid Intelligence System V2.0 - Combines deterministic rules with AI
"""
import re
import json
from typing import Dict, List, Any, Optional, Tuple, Union, Set
from dataclasses import dataclass, field
from pathlib import Path
from enum import Enum
from datetime import datetime

import sys
sys.path.append(str(Path(__file__).parent.parent))

from core.data_structures import Issue, Hypothesis, SourceFile, ExternalSource, IssueType
from v2.triage import ComplexityLevel
from v2.model_tiering import ModelTieringSystem, TieredModelFactory, TaskType


class IntelligenceType(Enum):
    """Types of intelligence approaches"""
    DETERMINISTIC = "deterministic"     # Rule-based, pattern matching
    HEURISTIC = "heuristic"            # Statistical, probabilistic
    AI_ASSISTED = "ai_assisted"        # LLM with structured guidance
    HYBRID = "hybrid"                  # Combination of approaches


@dataclass
class RuleResult:
    """Result from deterministic rule application"""
    rule_name: str
    confidence: float
    findings: List[str]
    metadata: Dict[str, Any] = field(default_factory=dict)
    cost: float = 0.0


@dataclass
class IntelligenceResult:
    """Combined result from hybrid intelligence"""
    approach: IntelligenceType
    confidence: float
    primary_findings: List[str]
    supporting_evidence: List[str]
    cost_estimate: float
    processing_time: float
    rule_contributions: List[RuleResult] = field(default_factory=list)
    ai_contribution: Optional[Dict[str, Any]] = None


class DeterministicRuleEngine:
    """Rule-based intelligence for common debugging patterns"""
    
    def __init__(self):
        self.rules = self._load_rules()
        self.pattern_cache = {}
    
    def apply_rules(self, issue: Issue, source_files: List[SourceFile] = None) -> List[RuleResult]:
        """Apply deterministic rules to issue and source files"""
        results = []
        
        # Apply issue-based rules
        for rule_name, rule_func in self.rules.items():
            try:
                result = rule_func(issue, source_files or [])
                if result and result.confidence > 0.1:
                    results.append(result)
            except Exception as e:
                print(f"Warning: Rule {rule_name} failed: {e}")
        
        return sorted(results, key=lambda x: x.confidence, reverse=True)
    
    def _load_rules(self) -> Dict[str, callable]:
        """Load deterministic rules for common debugging scenarios"""
        return {
            'syntax_error_detection': self._rule_syntax_error,
            'import_error_detection': self._rule_import_error,
            'null_reference_detection': self._rule_null_reference,
            'database_connection_issues': self._rule_database_issues,
            'api_timeout_issues': self._rule_api_timeout,
            'memory_leak_detection': self._rule_memory_leak,
            'authentication_issues': self._rule_authentication,
            'configuration_problems': self._rule_configuration,
            'dependency_conflicts': self._rule_dependency_conflicts,
            'performance_bottlenecks': self._rule_performance_issues
        }
    
    def _rule_syntax_error(self, issue: Issue, source_files: List[SourceFile]) -> Optional[RuleResult]:
        """Detect syntax error patterns"""
        confidence = 0.0
        findings = []
        metadata = {}
        
        error_msg = (issue.error_message or "").lower()
        title = issue.title.lower()
        description = issue.description.lower()
        
        # Syntax error indicators
        syntax_patterns = [
            (r'syntaxerror|syntax error', 0.9, "Direct syntax error"),
            (r'invalid syntax', 0.85, "Invalid syntax error"),
            (r'unexpected token|unexpected character', 0.8, "Token/character error"),
            (r'missing.*[;,\)\]\}]', 0.7, "Missing delimiter"),
            (r'unterminated.*string|unclosed.*quote', 0.8, "String termination error")
        ]
        
        for pattern, weight, description in syntax_patterns:
            if re.search(pattern, error_msg + title + description):
                confidence += weight
                findings.append(description)
                metadata['pattern_matched'] = pattern
        
        # Stack trace analysis
        if issue.stack_trace:
            if 'line' in issue.stack_trace.lower():
                line_matches = re.findall(r'line (\d+)', issue.stack_trace.lower())
                if line_matches:
                    confidence += 0.3
                    findings.append(f"Error at line {line_matches[0]}")
                    metadata['error_line'] = line_matches[0]
        
        if confidence > 0.5:
            return RuleResult(
                rule_name="syntax_error_detection",
                confidence=min(confidence, 1.0),
                findings=findings,
                metadata=metadata,
                cost=0.0
            )
        
        return None
    
    def _rule_import_error(self, issue: Issue, source_files: List[SourceFile]) -> Optional[RuleResult]:
        """Detect import/dependency error patterns"""
        confidence = 0.0
        findings = []
        metadata = {}
        
        text = f"{issue.title} {issue.description} {issue.error_message or ''}".lower()
        
        import_patterns = [
            (r'importerror|import error', 0.9, "Import error detected"),
            (r'modulenotfounderror|module.*not.*found', 0.9, "Module not found"),
            (r'cannot import|failed to import', 0.8, "Import failure"),
            (r'no module named', 0.85, "Missing module"),
            (r'package.*not.*found', 0.7, "Package missing"),
            (r'dependency.*not.*satisfied', 0.7, "Dependency issue")
        ]
        
        for pattern, weight, description in import_patterns:
            if re.search(pattern, text):
                confidence += weight
                findings.append(description)
                metadata['import_pattern'] = pattern
        
        # Check for specific missing modules in stack trace
        if issue.stack_trace:
            module_matches = re.findall(r"no module named '([^']+)'", issue.stack_trace.lower())
            if module_matches:
                confidence += 0.4
                findings.append(f"Missing module: {module_matches[0]}")
                metadata['missing_modules'] = module_matches
        
        if confidence > 0.6:
            return RuleResult(
                rule_name="import_error_detection",
                confidence=min(confidence, 1.0),
                findings=findings,
                metadata=metadata,
                cost=0.0
            )
        
        return None
    
    def _rule_null_reference(self, issue: Issue, source_files: List[SourceFile]) -> Optional[RuleResult]:
        """Detect null reference/pointer errors"""
        confidence = 0.0
        findings = []
        metadata = {}
        
        text = f"{issue.title} {issue.description} {issue.error_message or ''}".lower()
        
        null_patterns = [
            (r'nullpointerexception|null pointer', 0.95, "Null pointer exception"),
            (r'nonetype.*has no attribute', 0.9, "NoneType attribute error"),
            (r'cannot read.*null|cannot access.*null', 0.85, "Null access error"),
            (r'undefined.*variable|variable.*not.*defined', 0.8, "Undefined variable"),
            (r'reference.*null|null.*reference', 0.8, "Null reference")
        ]
        
        for pattern, weight, description in null_patterns:
            if re.search(pattern, text):
                confidence += weight
                findings.append(description)
                metadata['null_pattern'] = pattern
        
        # Source code analysis for null checks
        null_check_count = 0
        for source_file in source_files[:5]:  # Check top 5 files
            content = source_file.content.lower()
            
            # Count existing null checks
            null_checks = len(re.findall(r'if.*null|null.*check|is.*none', content))
            null_check_count += null_checks
        
        if null_check_count > 0:
            metadata['existing_null_checks'] = null_check_count
            if null_check_count < 3:  # Few null checks might indicate missing validation
                confidence += 0.2
                findings.append("Few null checks found in codebase")
        
        if confidence > 0.7:
            return RuleResult(
                rule_name="null_reference_detection",
                confidence=min(confidence, 1.0),
                findings=findings,
                metadata=metadata,
                cost=0.0
            )
        
        return None
    
    def _rule_database_issues(self, issue: Issue, source_files: List[SourceFile]) -> Optional[RuleResult]:
        """Detect database-related problems"""
        confidence = 0.0
        findings = []
        metadata = {}
        
        text = f"{issue.title} {issue.description} {issue.error_message or ''}".lower()
        
        db_patterns = [
            (r'connection.*timeout|database.*timeout', 0.9, "Database connection timeout"),
            (r'connection.*refused|database.*refused', 0.85, "Database connection refused"),
            (r'sql.*error|database.*error', 0.8, "SQL/Database error"),
            (r'deadlock|lock.*timeout', 0.85, "Database locking issue"),
            (r'too many connections', 0.9, "Connection pool exhaustion"),
            (r'table.*not.*found|relation.*not.*exist', 0.8, "Missing table/relation")
        ]
        
        for pattern, weight, description in db_patterns:
            if re.search(pattern, text):
                confidence += weight
                findings.append(description)
                metadata['db_pattern'] = pattern
        
        # Check for database-related files
        db_file_count = 0
        for source_file in source_files:
            file_path = source_file.file_path.lower()
            if any(keyword in file_path for keyword in ['db', 'database', 'sql', 'model', 'migration']):
                db_file_count += 1
        
        if db_file_count > 0 and 'database' in text:
            confidence += 0.3
            findings.append(f"Found {db_file_count} database-related files")
            metadata['db_files_found'] = db_file_count
        
        if confidence > 0.6:
            return RuleResult(
                rule_name="database_connection_issues",
                confidence=min(confidence, 1.0),
                findings=findings,
                metadata=metadata,
                cost=0.0
            )
        
        return None
    
    def _rule_api_timeout(self, issue: Issue, source_files: List[SourceFile]) -> Optional[RuleResult]:
        """Detect API timeout and connection issues"""
        confidence = 0.0
        findings = []
        metadata = {}
        
        text = f"{issue.title} {issue.description} {issue.error_message or ''}".lower()
        
        timeout_patterns = [
            (r'timeout|timed out', 0.8, "Timeout detected"),
            (r'connection.*timeout', 0.9, "Connection timeout"),
            (r'read.*timeout', 0.85, "Read timeout"),
            (r'request.*timeout', 0.85, "Request timeout"),
            (r'http.*timeout|api.*timeout', 0.9, "HTTP/API timeout"),
            (r'socket.*timeout', 0.85, "Socket timeout")
        ]
        
        for pattern, weight, description in timeout_patterns:
            if re.search(pattern, text):
                confidence += weight
                findings.append(description)
                metadata['timeout_pattern'] = pattern
        
        # Look for HTTP status codes
        status_codes = re.findall(r'status.*code.*(\d{3})|(\d{3}).*status', text)
        if status_codes:
            codes = [code[0] or code[1] for code in status_codes]
            metadata['status_codes'] = codes
            
            if any(code.startswith('5') for code in codes):  # 5xx errors
                confidence += 0.3
                findings.append(f"Server error codes found: {codes}")
        
        if confidence > 0.6:
            return RuleResult(
                rule_name="api_timeout_issues",
                confidence=min(confidence, 1.0),
                findings=findings,
                metadata=metadata,
                cost=0.0
            )
        
        return None
    
    def _rule_memory_leak(self, issue: Issue, source_files: List[SourceFile]) -> Optional[RuleResult]:
        """Detect memory leak patterns"""
        confidence = 0.0
        findings = []
        metadata = {}
        
        text = f"{issue.title} {issue.description} {issue.error_message or ''}".lower()
        
        memory_patterns = [
            (r'memory leak|leak.*memory', 0.9, "Memory leak mentioned"),
            (r'outofmemoryerror|out of memory', 0.95, "Out of memory error"),
            (r'memory.*usage.*high|high.*memory', 0.8, "High memory usage"),
            (r'heap.*space|heap.*memory', 0.8, "Heap memory issue"),
            (r'garbage.*collection|gc.*pressure', 0.7, "GC pressure")
        ]
        
        for pattern, weight, description in memory_patterns:
            if re.search(pattern, text):
                confidence += weight
                findings.append(description)
                metadata['memory_pattern'] = pattern
        
        # Check for common memory leak sources in code
        leak_indicators = 0
        for source_file in source_files[:5]:
            content = source_file.content.lower()
            
            # Look for potential leak sources
            if 'new' in content and 'delete' not in content:  # C++/Java
                leak_indicators += 1
            if 'malloc' in content and 'free' not in content:  # C
                leak_indicators += 1
            if 'addEventListener' in content and 'removeEventListener' not in content:  # JS
                leak_indicators += 1
        
        if leak_indicators > 0:
            confidence += 0.2
            findings.append(f"Found {leak_indicators} potential leak sources")
            metadata['leak_indicators'] = leak_indicators
        
        if confidence > 0.7:
            return RuleResult(
                rule_name="memory_leak_detection",
                confidence=min(confidence, 1.0),
                findings=findings,
                metadata=metadata,
                cost=0.0
            )
        
        return None
    
    def _rule_authentication(self, issue: Issue, source_files: List[SourceFile]) -> Optional[RuleResult]:
        """Detect authentication/authorization issues"""
        confidence = 0.0
        findings = []
        metadata = {}
        
        text = f"{issue.title} {issue.description} {issue.error_message or ''}".lower()
        
        auth_patterns = [
            (r'authentication.*failed|auth.*failed', 0.9, "Authentication failure"),
            (r'unauthorized|401.*error', 0.85, "Unauthorized access"),
            (r'forbidden|403.*error', 0.85, "Forbidden access"),
            (r'access.*denied|permission.*denied', 0.8, "Access denied"),
            (r'invalid.*token|token.*expired', 0.8, "Token issue"),
            (r'login.*failed|signin.*failed', 0.85, "Login failure")
        ]
        
        for pattern, weight, description in auth_patterns:
            if re.search(pattern, text):
                confidence += weight
                findings.append(description)
                metadata['auth_pattern'] = pattern
        
        # Check for auth-related files
        auth_files = 0
        for source_file in source_files:
            file_path = source_file.file_path.lower()
            if any(keyword in file_path for keyword in ['auth', 'login', 'security', 'token', 'session']):
                auth_files += 1
        
        if auth_files > 0:
            confidence += 0.2
            findings.append(f"Found {auth_files} authentication-related files")
            metadata['auth_files'] = auth_files
        
        if confidence > 0.6:
            return RuleResult(
                rule_name="authentication_issues",
                confidence=min(confidence, 1.0),
                findings=findings,
                metadata=metadata,
                cost=0.0
            )
        
        return None
    
    def _rule_configuration(self, issue: Issue, source_files: List[SourceFile]) -> Optional[RuleResult]:
        """Detect configuration problems"""
        confidence = 0.0
        findings = []
        metadata = {}
        
        text = f"{issue.title} {issue.description} {issue.error_message or ''}".lower()
        
        config_patterns = [
            (r'configuration.*error|config.*error', 0.85, "Configuration error"),
            (r'property.*not.*found|setting.*not.*found', 0.8, "Missing property/setting"),
            (r'invalid.*configuration|bad.*config', 0.8, "Invalid configuration"),
            (r'environment.*variable|env.*var', 0.7, "Environment variable issue"),
            (r'missing.*config|config.*missing', 0.8, "Missing configuration")
        ]
        
        for pattern, weight, description in config_patterns:
            if re.search(pattern, text):
                confidence += weight
                findings.append(description)
                metadata['config_pattern'] = pattern
        
        # Check for config files
        config_extensions = ['.yaml', '.yml', '.json', '.xml', '.ini', '.conf', '.properties', '.env']
        config_files = 0
        
        for source_file in source_files:
            if any(source_file.file_path.endswith(ext) for ext in config_extensions):
                config_files += 1
        
        if config_files > 0:
            confidence += 0.15
            findings.append(f"Found {config_files} configuration files")
            metadata['config_files'] = config_files
        
        if confidence > 0.6:
            return RuleResult(
                rule_name="configuration_problems",
                confidence=min(confidence, 1.0),
                findings=findings,
                metadata=metadata,
                cost=0.0
            )
        
        return None
    
    def _rule_dependency_conflicts(self, issue: Issue, source_files: List[SourceFile]) -> Optional[RuleResult]:
        """Detect dependency conflict issues"""
        confidence = 0.0
        findings = []
        metadata = {}
        
        text = f"{issue.title} {issue.description} {issue.error_message or ''}".lower()
        
        dependency_patterns = [
            (r'version.*conflict|conflict.*version', 0.85, "Version conflict"),
            (r'dependency.*conflict', 0.9, "Dependency conflict"),
            (r'incompatible.*version', 0.8, "Incompatible version"),
            (r'classpath.*conflict|jar.*conflict', 0.8, "Classpath/JAR conflict"),
            (r'multiple.*versions', 0.7, "Multiple versions detected")
        ]
        
        for pattern, weight, description in dependency_patterns:
            if re.search(pattern, text):
                confidence += weight
                findings.append(description)
                metadata['dependency_pattern'] = pattern
        
        if confidence > 0.6:
            return RuleResult(
                rule_name="dependency_conflicts",
                confidence=min(confidence, 1.0),
                findings=findings,
                metadata=metadata,
                cost=0.0
            )
        
        return None
    
    def _rule_performance_issues(self, issue: Issue, source_files: List[SourceFile]) -> Optional[RuleResult]:
        """Detect performance bottleneck patterns"""
        confidence = 0.0
        findings = []
        metadata = {}
        
        text = f"{issue.title} {issue.description} {issue.error_message or ''}".lower()
        
        perf_patterns = [
            (r'slow|performance|bottleneck', 0.7, "Performance issue indicated"),
            (r'high.*cpu|cpu.*usage', 0.8, "High CPU usage"),
            (r'response.*time|latency', 0.75, "Response time issue"),
            (r'query.*slow|slow.*query', 0.8, "Slow database query"),
            (r'load.*time|loading.*slow', 0.7, "Slow loading")
        ]
        
        for pattern, weight, description in perf_patterns:
            if re.search(pattern, text):
                confidence += weight
                findings.append(description)
                metadata['perf_pattern'] = pattern
        
        if confidence > 0.6:
            return RuleResult(
                rule_name="performance_bottlenecks",
                confidence=min(confidence, 1.0),
                findings=findings,
                metadata=metadata,
                cost=0.0
            )
        
        return None


class HybridIntelligenceEngine:
    """Combines deterministic rules with AI assistance"""
    
    def __init__(self, model_tiering: Optional[ModelTieringSystem] = None):
        self.rule_engine = DeterministicRuleEngine()
        self.model_tiering = model_tiering
        
    async def analyze_issue(
        self, 
        issue: Issue, 
        source_files: List[SourceFile] = None,
        complexity: ComplexityLevel = ComplexityLevel.MODERATE,
        budget_limit: float = 2.0
    ) -> IntelligenceResult:
        """Perform hybrid analysis combining rules and AI"""
        
        start_time = datetime.now()
        source_files = source_files or []
        
        # Step 1: Apply deterministic rules (fast and free)
        rule_results = self.rule_engine.apply_rules(issue, source_files)
        
        # Calculate rule-based confidence
        rule_confidence = 0.0
        if rule_results:
            rule_confidence = max(result.confidence for result in rule_results)
        
        # Step 2: Decide if AI assistance is needed
        approach = self._determine_approach(rule_confidence, complexity, budget_limit)
        
        primary_findings = []
        supporting_evidence = []
        ai_contribution = None
        total_cost = 0.0
        
        # Collect rule findings
        for result in rule_results:
            primary_findings.extend(result.findings)
            supporting_evidence.append(f"Rule: {result.rule_name} (confidence: {result.confidence:.2f})")
        
        # Step 3: Apply AI if needed and budget allows
        if approach in [IntelligenceType.AI_ASSISTED, IntelligenceType.HYBRID] and budget_limit > 0.5:
            ai_result = await self._get_ai_assistance(issue, source_files, rule_results, complexity)
            if ai_result:
                ai_contribution = ai_result
                total_cost += ai_result.get('cost', 0.5)
                
                # Merge AI findings
                if 'findings' in ai_result:
                    primary_findings.extend(ai_result['findings'])
                    supporting_evidence.append(f"AI Analysis (confidence: {ai_result.get('confidence', 0.5):.2f})")
        
        # Step 4: Calculate final confidence
        if approach == IntelligenceType.HYBRID and ai_contribution:
            # Weighted combination of rule and AI confidence
            final_confidence = (rule_confidence * 0.6 + ai_contribution.get('confidence', 0.5) * 0.4)
        elif approach == IntelligenceType.AI_ASSISTED and ai_contribution:
            final_confidence = ai_contribution.get('confidence', 0.5)
        else:
            final_confidence = rule_confidence
        
        processing_time = (datetime.now() - start_time).total_seconds()
        
        return IntelligenceResult(
            approach=approach,
            confidence=final_confidence,
            primary_findings=list(set(primary_findings)),  # Remove duplicates
            supporting_evidence=supporting_evidence,
            cost_estimate=total_cost,
            processing_time=processing_time,
            rule_contributions=rule_results,
            ai_contribution=ai_contribution
        )
    
    def _determine_approach(
        self, 
        rule_confidence: float, 
        complexity: ComplexityLevel, 
        budget_limit: float
    ) -> IntelligenceType:
        """Determine which intelligence approach to use"""
        
        # High rule confidence - use deterministic approach
        if rule_confidence > 0.8:
            return IntelligenceType.DETERMINISTIC
        
        # Low budget - stick to rules and heuristics
        if budget_limit < 0.5:
            return IntelligenceType.HEURISTIC if rule_confidence > 0.4 else IntelligenceType.DETERMINISTIC
        
        # Complex issues with moderate rule confidence - use hybrid
        if complexity == ComplexityLevel.COMPLEX and 0.3 < rule_confidence < 0.8:
            return IntelligenceType.HYBRID
        
        # Simple issues with low rule confidence - try AI
        if complexity == ComplexityLevel.SIMPLE and rule_confidence < 0.5:
            return IntelligenceType.AI_ASSISTED
        
        # Default to hybrid for moderate complexity
        if complexity == ComplexityLevel.MODERATE:
            return IntelligenceType.HYBRID if rule_confidence < 0.7 else IntelligenceType.DETERMINISTIC
        
        return IntelligenceType.DETERMINISTIC
    
    async def _get_ai_assistance(
        self,
        issue: Issue,
        source_files: List[SourceFile],
        rule_results: List[RuleResult],
        complexity: ComplexityLevel
    ) -> Optional[Dict[str, Any]]:
        """Get AI assistance for issue analysis"""
        
        if not self.model_tiering:
            return None
        
        # Prepare context
        rule_summary = []
        for result in rule_results[:3]:  # Top 3 rule results
            rule_summary.append(f"- {result.rule_name}: {', '.join(result.findings[:2])}")
        
        file_context = []
        for source_file in source_files[:3]:  # Top 3 files
            file_context.append(f"- {source_file.file_path} ({source_file.language})")
        
        prompt = f"""
        Analyze this debugging issue with context from deterministic rules:
        
        ISSUE:
        Title: {issue.title}
        Description: {issue.description[:300]}...
        Error: {issue.error_message or 'None'}
        
        RULE-BASED FINDINGS:
        {chr(10).join(rule_summary) if rule_summary else 'No strong rule matches'}
        
        AVAILABLE FILES:
        {chr(10).join(file_context) if file_context else 'No source files'}
        
        Provide additional insights that complement the rule-based analysis.
        Focus on patterns or issues that rules might miss.
        """
        
        system_prompt = "You are assisting a rule-based debugging system. Provide insights that complement deterministic analysis."
        
        schema = {
            "type": "object",
            "properties": {
                "findings": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Additional findings from AI analysis"
                },
                "confidence": {
                    "type": "number",
                    "minimum": 0.0,
                    "maximum": 1.0,
                    "description": "Confidence in AI analysis"
                },
                "rule_agreement": {
                    "type": "number",
                    "minimum": 0.0,
                    "maximum": 1.0,
                    "description": "How much AI analysis agrees with rules"
                },
                "novel_insights": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "New insights not covered by rules"
                }
            },
            "required": ["findings", "confidence"]
        }
        
        try:
            request = TieredModelFactory.create_analysis_request(
                prompt=prompt,
                system_prompt=system_prompt,
                complexity=complexity,
                schema=schema
            )
            
            response = await self.model_tiering.process_request(request)
            result = json.loads(response.content)
            result['cost'] = 0.3  # Estimated cost for AI assistance
            
            return result
            
        except Exception as e:
            print(f"AI assistance failed: {e}")
            return None
    
    def get_intelligence_summary(self, result: IntelligenceResult) -> str:
        """Generate human-readable summary of hybrid intelligence result"""
        
        approach_desc = {
            IntelligenceType.DETERMINISTIC: "rule-based analysis",
            IntelligenceType.HEURISTIC: "statistical analysis", 
            IntelligenceType.AI_ASSISTED: "AI-powered analysis",
            IntelligenceType.HYBRID: "hybrid rule + AI analysis"
        }
        
        summary = f"Analysis completed using {approach_desc[result.approach]} "
        summary += f"with {result.confidence:.1%} confidence in {result.processing_time:.2f}s.\n\n"
        
        if result.primary_findings:
            summary += "Key Findings:\n"
            for finding in result.primary_findings[:5]:
                summary += f"• {finding}\n"
        
        if result.rule_contributions:
            summary += f"\nRule Contributions ({len(result.rule_contributions)} rules triggered):\n"
            for rule in result.rule_contributions[:3]:
                summary += f"• {rule.rule_name}: {rule.confidence:.1%} confidence\n"
        
        if result.ai_contribution:
            summary += f"\nAI Insights: {result.ai_contribution.get('confidence', 0):.1%} confidence"
            novel_insights = result.ai_contribution.get('novel_insights', [])
            if novel_insights:
                summary += f" ({len(novel_insights)} novel insights)"
        
        summary += f"\nTotal Cost: ${result.cost_estimate:.2f}"
        
        return summary