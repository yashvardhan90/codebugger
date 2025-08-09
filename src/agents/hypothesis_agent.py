"""
Hypothesis Generation Agent - Generates debugging hypotheses
"""
import json
import uuid
from typing import List, Dict, Any, Optional
from datetime import datetime

from ..models.base_model import BaseLLMProvider
from ..core.data_structures import Issue, Hypothesis, SourceFile, ExternalSource, DebuggingPlan, HypothesisStatus


class HypothesisAgent:
    """Agent responsible for generating debugging hypotheses"""
    
    def __init__(self, llm_provider: BaseLLMProvider):
        self.llm = llm_provider
    
    async def generate_hypotheses(
        self,
        issue: Issue,
        source_files: List[SourceFile],
        external_sources: List[ExternalSource],
        debugging_plan: Optional[DebuggingPlan] = None,
        max_hypotheses: int = 5
    ) -> List[Hypothesis]:
        """Generate multiple debugging hypotheses based on available information"""
        
        # Generate different types of hypotheses using various strategies
        hypotheses = []
        
        # Strategy 1: Code analysis based hypotheses
        code_hypotheses = await self._generate_code_based_hypotheses(
            issue, source_files, max_hypotheses // 2
        )
        hypotheses.extend(code_hypotheses)
        
        # Strategy 2: External source based hypotheses
        if external_sources:
            external_hypotheses = await self._generate_external_based_hypotheses(
                issue, external_sources, max_hypotheses // 3
            )
            hypotheses.extend(external_hypotheses)
        
        # Strategy 3: Pattern-based hypotheses from issue analysis
        pattern_hypotheses = await self._generate_pattern_based_hypotheses(
            issue, max_hypotheses // 3
        )
        hypotheses.extend(pattern_hypotheses)
        
        # Strategy 4: Root cause analysis hypotheses
        root_cause_hypotheses = await self._generate_root_cause_hypotheses(
            issue, source_files, debugging_plan
        )
        hypotheses.extend(root_cause_hypotheses)
        
        # Rank and filter hypotheses
        ranked_hypotheses = await self._rank_hypotheses(issue, hypotheses)
        
        return ranked_hypotheses[:max_hypotheses]
    
    async def _generate_code_based_hypotheses(
        self,
        issue: Issue,
        source_files: List[SourceFile],
        max_count: int
    ) -> List[Hypothesis]:
        """Generate hypotheses based on source code analysis"""
        
        if not source_files:
            return []
        
        system_prompt = """You are a senior software engineer analyzing code to generate debugging hypotheses.
Focus on likely root causes based on the code structure, patterns, and the reported issue."""
        
        # Prepare source code context
        code_context = []
        for sf in source_files[:10]:  # Limit to top 10 most relevant files
            code_context.append({
                "file_path": sf.file_path,
                "language": sf.language,
                "functions": sf.relevant_functions[:10],
                "classes": sf.classes[:5],
                "imports": sf.imports[:10],
                "snippet": sf.content[:1000] if len(sf.content) > 1000 else sf.content
            })
        
        prompt = f"""
Analyze this software issue and the available source code to generate debugging hypotheses:

ISSUE:
Title: {issue.title}
Description: {issue.description}
Type: {issue.issue_type.value}
Error Message: {issue.error_message or 'None'}
Stack Trace: {issue.stack_trace[:500] if issue.stack_trace else 'None'}

AVAILABLE SOURCE CODE:
{json.dumps(code_context, indent=2)}

Generate {max_count} specific debugging hypotheses based on code analysis. For each hypothesis:
1. Identify the most likely root cause
2. Explain the reasoning based on code evidence
3. Propose a specific solution approach
4. Estimate confidence level (0.0 to 1.0)
5. Identify which files are most relevant

Focus on common bug patterns like:
- Logic errors in conditional statements
- Null/undefined reference errors
- Type mismatches
- Race conditions
- Resource leaks
- Configuration issues
- API usage errors
- Data validation problems
"""
        
        schema = {
            "type": "object",
            "properties": {
                "hypotheses": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "title": {"type": "string", "description": "Brief hypothesis title"},
                            "description": {"type": "string", "description": "Detailed hypothesis description"},
                            "root_cause": {"type": "string", "description": "Identified root cause"},
                            "proposed_solution": {"type": "string", "description": "Proposed solution approach"},
                            "confidence": {"type": "number", "minimum": 0.0, "maximum": 1.0},
                            "evidence": {
                                "type": "array",
                                "items": {"type": "string"},
                                "description": "Evidence supporting this hypothesis"
                            },
                            "supporting_files": {
                                "type": "array",
                                "items": {"type": "string"},
                                "description": "Files that support this hypothesis"
                            },
                            "test_plan": {
                                "type": "array",
                                "items": {"type": "string"},
                                "description": "Steps to test this hypothesis"
                            }
                        },
                        "required": ["title", "description", "root_cause", "proposed_solution", "confidence"]
                    }
                }
            },
            "required": ["hypotheses"]
        }
        
        response = await self.llm.generate_structured(prompt, schema, system_prompt)
        data = json.loads(response.content)
        
        hypotheses = []
        for h in data["hypotheses"]:
            hypothesis = Hypothesis(
                id=str(uuid.uuid4()),
                title=h["title"],
                description=h["description"],
                root_cause=h["root_cause"],
                proposed_solution=h["proposed_solution"],
                confidence=h["confidence"],
                evidence=h.get("evidence", []),
                supporting_files=h.get("supporting_files", []),
                test_plan=h.get("test_plan", []),
                created_by="code_analysis"
            )
            hypotheses.append(hypothesis)
        
        return hypotheses
    
    async def _generate_external_based_hypotheses(
        self,
        issue: Issue,
        external_sources: List[ExternalSource],
        max_count: int
    ) -> List[Hypothesis]:
        """Generate hypotheses based on external sources like StackOverflow"""
        
        system_prompt = """You are analyzing external sources to generate debugging hypotheses.
Use information from StackOverflow and other sources to identify likely solutions."""
        
        # Prepare external context
        external_context = []
        for source in external_sources[:5]:  # Top 5 most relevant sources
            external_context.append({
                "source_type": source.source_type,
                "title": source.title,
                "url": source.url,
                "content_snippet": source.content[:500],
                "relevance_score": source.relevance_score
            })
        
        prompt = f"""
Generate debugging hypotheses based on this issue and external sources:

ISSUE:
Title: {issue.title}
Description: {issue.description}
Error Message: {issue.error_message or 'None'}

EXTERNAL SOURCES:
{json.dumps(external_context, indent=2)}

Generate {max_count} hypotheses inspired by these external sources. Each hypothesis should:
1. Draw insights from the external sources
2. Adapt the solution to the specific issue context
3. Provide clear reasoning for why this approach might work
4. Include confidence based on source quality and relevance

Focus on proven solutions and common patterns found in the community.
"""
        
        schema = {
            "type": "object",
            "properties": {
                "hypotheses": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "title": {"type": "string"},
                            "description": {"type": "string"},
                            "root_cause": {"type": "string"},
                            "proposed_solution": {"type": "string"},
                            "confidence": {"type": "number", "minimum": 0.0, "maximum": 1.0},
                            "source_inspiration": {"type": "string", "description": "Which external source inspired this"},
                            "adaptation_reasoning": {"type": "string", "description": "How the external solution was adapted"},
                            "evidence": {"type": "array", "items": {"type": "string"}},
                            "test_plan": {"type": "array", "items": {"type": "string"}}
                        },
                        "required": ["title", "description", "root_cause", "proposed_solution", "confidence"]
                    }
                }
            },
            "required": ["hypotheses"]
        }
        
        response = await self.llm.generate_structured(prompt, schema, system_prompt)
        data = json.loads(response.content)
        
        hypotheses = []
        for h in data["hypotheses"]:
            hypothesis = Hypothesis(
                id=str(uuid.uuid4()),
                title=h["title"],
                description=h["description"],
                root_cause=h["root_cause"],
                proposed_solution=h["proposed_solution"],
                confidence=h["confidence"],
                evidence=h.get("evidence", []),
                test_plan=h.get("test_plan", []),
                created_by="external_sources"
            )
            
            # Add external source metadata
            hypothesis.metadata = {
                "source_inspiration": h.get("source_inspiration"),
                "adaptation_reasoning": h.get("adaptation_reasoning"),
                "external_sources_used": [s["url"] for s in external_context]
            }
            
            hypotheses.append(hypothesis)
        
        return hypotheses
    
    async def _generate_pattern_based_hypotheses(
        self,
        issue: Issue,
        max_count: int
    ) -> List[Hypothesis]:
        """Generate hypotheses based on common bug patterns and issue analysis"""
        
        system_prompt = """You are identifying common software bug patterns that could explain this issue.
Focus on well-known categories of bugs and their typical manifestations."""
        
        prompt = f"""
Analyze this issue to identify possible bug patterns:

ISSUE:
Title: {issue.title}
Description: {issue.description}
Type: {issue.issue_type.value}
Error Message: {issue.error_message or 'None'}
Stack Trace: {issue.stack_trace[:300] if issue.stack_trace else 'None'}
Tags: {', '.join(issue.tags)}

Steps to Reproduce: {chr(10).join(f'{i+1}. {step}' for i, step in enumerate(issue.steps_to_reproduce)) if issue.steps_to_reproduce else 'Not provided'}

Expected Behavior: {issue.expected_behavior or 'Not specified'}
Actual Behavior: {issue.actual_behavior or 'Not specified'}

Generate {max_count} hypotheses based on common bug patterns:
- Concurrency issues (race conditions, deadlocks)
- Memory management (leaks, dangling pointers)
- Input validation failures
- Configuration errors
- Environment dependencies
- Integration/API issues
- Performance bottlenecks
- Security vulnerabilities
- Logic errors
- State management issues

For each hypothesis, explain the pattern and how it applies to this specific issue.
"""
        
        schema = {
            "type": "object",
            "properties": {
                "hypotheses": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "title": {"type": "string"},
                            "description": {"type": "string"},
                            "root_cause": {"type": "string"},
                            "proposed_solution": {"type": "string"},
                            "confidence": {"type": "number", "minimum": 0.0, "maximum": 1.0},
                            "bug_pattern": {"type": "string", "description": "The general bug pattern category"},
                            "pattern_explanation": {"type": "string", "description": "How this pattern applies to the issue"},
                            "evidence": {"type": "array", "items": {"type": "string"}},
                            "test_plan": {"type": "array", "items": {"type": "string"}},
                            "prevention_strategy": {"type": "string", "description": "How to prevent similar issues"}
                        },
                        "required": ["title", "description", "root_cause", "proposed_solution", "confidence", "bug_pattern"]
                    }
                }
            },
            "required": ["hypotheses"]
        }
        
        response = await self.llm.generate_structured(prompt, schema, system_prompt)
        data = json.loads(response.content)
        
        hypotheses = []
        for h in data["hypotheses"]:
            hypothesis = Hypothesis(
                id=str(uuid.uuid4()),
                title=h["title"],
                description=h["description"],
                root_cause=h["root_cause"],
                proposed_solution=h["proposed_solution"],
                confidence=h["confidence"],
                evidence=h.get("evidence", []),
                test_plan=h.get("test_plan", []),
                created_by="pattern_analysis"
            )
            
            # Add pattern metadata
            hypothesis.metadata = {
                "bug_pattern": h["bug_pattern"],
                "pattern_explanation": h.get("pattern_explanation"),
                "prevention_strategy": h.get("prevention_strategy")
            }
            
            hypotheses.append(hypothesis)
        
        return hypotheses
    
    async def _generate_root_cause_hypotheses(
        self,
        issue: Issue,
        source_files: List[SourceFile],
        debugging_plan: Optional[DebuggingPlan]
    ) -> List[Hypothesis]:
        """Generate hypotheses using structured root cause analysis"""
        
        system_prompt = """You are conducting a systematic root cause analysis.
Use the 5 Whys technique and other root cause analysis methods to generate hypotheses."""
        
        plan_context = ""
        if debugging_plan:
            plan_context = f"""
DEBUGGING PLAN:
Investigation Areas: {', '.join(debugging_plan.investigation_areas)}
Required Information: {', '.join(debugging_plan.required_information)}
"""
        
        file_context = ""
        if source_files:
            file_context = f"""
AVAILABLE FILES:
{chr(10).join(f'- {sf.file_path} ({sf.language})' for sf in source_files[:10])}
"""
        
        prompt = f"""
Conduct root cause analysis for this issue:

ISSUE:
Title: {issue.title}
Description: {issue.description}
Error Message: {issue.error_message or 'None'}
{plan_context}
{file_context}

Use systematic root cause analysis to generate 2-3 hypotheses:

1. Apply the 5 Whys technique:
   - What is the immediate symptom?
   - Why does this symptom occur?
   - Why does that cause occur?
   - Continue until you reach a root cause

2. Consider multiple dimensions:
   - Technical causes (code, configuration, environment)
   - Process causes (testing, deployment, change management)
   - Human causes (knowledge gaps, communication)

3. For each root cause hypothesis:
   - Explain the causal chain
   - Identify key assumptions
   - Propose verification methods
   - Suggest solutions that address the root cause

Focus on actionable root causes that can be verified and fixed.
"""
        
        schema = {
            "type": "object",
            "properties": {
                "hypotheses": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "title": {"type": "string"},
                            "description": {"type": "string"},
                            "root_cause": {"type": "string"},
                            "proposed_solution": {"type": "string"},
                            "confidence": {"type": "number", "minimum": 0.0, "maximum": 1.0},
                            "causal_chain": {
                                "type": "array",
                                "items": {"type": "string"},
                                "description": "Step-by-step causal chain (5 Whys)"
                            },
                            "key_assumptions": {
                                "type": "array",
                                "items": {"type": "string"},
                                "description": "Key assumptions that need verification"
                            },
                            "verification_methods": {
                                "type": "array",
                                "items": {"type": "string"},
                                "description": "How to verify this root cause"
                            },
                            "test_plan": {"type": "array", "items": {"type": "string"}}
                        },
                        "required": ["title", "description", "root_cause", "proposed_solution", "confidence"]
                    }
                }
            },
            "required": ["hypotheses"]
        }
        
        response = await self.llm.generate_structured(prompt, schema, system_prompt)
        data = json.loads(response.content)
        
        hypotheses = []
        for h in data["hypotheses"]:
            hypothesis = Hypothesis(
                id=str(uuid.uuid4()),
                title=h["title"],
                description=h["description"],
                root_cause=h["root_cause"],
                proposed_solution=h["proposed_solution"],
                confidence=h["confidence"],
                test_plan=h.get("test_plan", []),
                created_by="root_cause_analysis"
            )
            
            # Add root cause analysis metadata
            hypothesis.metadata = {
                "causal_chain": h.get("causal_chain", []),
                "key_assumptions": h.get("key_assumptions", []),
                "verification_methods": h.get("verification_methods", [])
            }
            
            hypotheses.append(hypothesis)
        
        return hypotheses
    
    async def _rank_hypotheses(
        self,
        issue: Issue,
        hypotheses: List[Hypothesis]
    ) -> List[Hypothesis]:
        """Rank hypotheses by their overall quality and likelihood"""
        
        if len(hypotheses) <= 1:
            return hypotheses
        
        system_prompt = """You are ranking debugging hypotheses by their quality and likelihood.
Consider factors like confidence, evidence strength, solution feasibility, and specificity."""
        
        hypothesis_summaries = []
        for h in hypotheses:
            hypothesis_summaries.append({
                "id": h.id,
                "title": h.title,
                "description": h.description[:200],  # Truncate for brevity
                "root_cause": h.root_cause[:200],
                "confidence": h.confidence,
                "evidence_count": len(h.evidence),
                "created_by": h.created_by
            })
        
        prompt = f"""
Rank these debugging hypotheses for this issue:

ISSUE: {issue.title}
TYPE: {issue.issue_type.value}

HYPOTHESES:
{json.dumps(hypothesis_summaries, indent=2)}

Rank them from best to worst based on:
1. Confidence level and supporting evidence
2. Specificity and actionability of the solution
3. Likelihood of being the actual root cause  
4. Feasibility of testing and validation
5. Quality of the analysis method used

Return the hypothesis IDs in ranked order (best first).
"""
        
        schema = {
            "type": "object",
            "properties": {
                "ranked_hypothesis_ids": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Hypothesis IDs in ranked order (best first)"
                },
                "ranking_rationale": {
                    "type": "string",
                    "description": "Explanation of the ranking criteria and decisions"
                }
            },
            "required": ["ranked_hypothesis_ids"]
        }
        
        try:
            response = await self.llm.generate_structured(prompt, schema, system_prompt)
            data = json.loads(response.content)
            
            # Reorder hypotheses based on ranking
            id_to_hypothesis = {h.id: h for h in hypotheses}
            ranked_hypotheses = []
            
            for hyp_id in data["ranked_hypothesis_ids"]:
                if hyp_id in id_to_hypothesis:
                    ranked_hypotheses.append(id_to_hypothesis[hyp_id])
            
            # Add any hypotheses that weren't ranked (shouldn't happen, but safety check)
            ranked_ids = set(data["ranked_hypothesis_ids"])
            for h in hypotheses:
                if h.id not in ranked_ids:
                    ranked_hypotheses.append(h)
            
            return ranked_hypotheses
            
        except Exception as e:
            print(f"Warning: Could not rank hypotheses: {e}")
            # Fallback: sort by confidence
            return sorted(hypotheses, key=lambda h: h.confidence, reverse=True)
    
    async def refine_hypothesis(
        self,
        hypothesis: Hypothesis,
        new_evidence: List[str],
        feedback: Optional[str] = None
    ) -> Hypothesis:
        """Refine an existing hypothesis based on new evidence or feedback"""
        
        system_prompt = """You are refining a debugging hypothesis based on new evidence or feedback.
Improve the hypothesis while maintaining its core insights."""
        
        prompt = f"""
Refine this debugging hypothesis based on new information:

CURRENT HYPOTHESIS:
Title: {hypothesis.title}
Description: {hypothesis.description}
Root Cause: {hypothesis.root_cause}
Proposed Solution: {hypothesis.proposed_solution}
Confidence: {hypothesis.confidence}
Current Evidence: {chr(10).join(f'- {e}' for e in hypothesis.evidence)}

NEW EVIDENCE:
{chr(10).join(f'- {e}' for e in new_evidence)}
"""
        
        if feedback:
            prompt += f"\nFEEDBACK:\n{feedback}\n"
        
        prompt += """
Provide a refined version that:
1. Incorporates the new evidence
2. Addresses any feedback provided
3. Updates confidence level appropriately
4. Improves solution specificity if possible
5. Maintains the core insight while improving accuracy

If the new evidence contradicts the hypothesis, adjust accordingly or recommend rejection.
"""
        
        schema = {
            "type": "object",
            "properties": {
                "refined_hypothesis": {
                    "type": "object",
                    "properties": {
                        "title": {"type": "string"},
                        "description": {"type": "string"},
                        "root_cause": {"type": "string"},
                        "proposed_solution": {"type": "string"},
                        "confidence": {"type": "number", "minimum": 0.0, "maximum": 1.0},
                        "evidence": {"type": "array", "items": {"type": "string"}},
                        "test_plan": {"type": "array", "items": {"type": "string"}}
                    },
                    "required": ["title", "description", "root_cause", "proposed_solution", "confidence"]
                },
                "changes_made": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Summary of changes made to the hypothesis"
                },
                "refinement_rationale": {
                    "type": "string",
                    "description": "Explanation of why these changes were made"
                }
            },
            "required": ["refined_hypothesis"]
        }
        
        response = await self.llm.generate_structured(prompt, schema, system_prompt)
        data = json.loads(response.content)
        
        refined_data = data["refined_hypothesis"]
        
        # Update the hypothesis with refined information
        hypothesis.title = refined_data["title"]
        hypothesis.description = refined_data["description"]
        hypothesis.root_cause = refined_data["root_cause"]
        hypothesis.proposed_solution = refined_data["proposed_solution"]
        hypothesis.confidence = refined_data["confidence"]
        hypothesis.evidence = refined_data.get("evidence", hypothesis.evidence)
        hypothesis.test_plan = refined_data.get("test_plan", hypothesis.test_plan)
        
        # Add refinement history
        if not hasattr(hypothesis, 'refinement_history'):
            hypothesis.refinement_history = []
        
        hypothesis.refinement_history.append({
            "timestamp": datetime.now().isoformat(),
            "new_evidence": new_evidence,
            "feedback": feedback,
            "changes_made": data.get("changes_made", []),
            "rationale": data.get("refinement_rationale", "")
        })
        
        return hypothesis