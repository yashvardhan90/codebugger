"""
Code Generation Agent - Generates code fixes based on winning hypotheses
"""
import json
import uuid
import re
from typing import List, Dict, Any, Optional
from datetime import datetime
from pathlib import Path

from ..models.base_model import BaseLLMProvider
from ..core.data_structures import Issue, Hypothesis, SourceFile, CodeFix


class CodeGenerationAgent:
    """Agent responsible for generating code fixes based on winning hypotheses"""
    
    def __init__(self, llm_provider: BaseLLMProvider):
        self.llm = llm_provider
        self.supported_languages = {
            'python', 'javascript', 'typescript', 'java', 'cpp', 'c', 
            'csharp', 'ruby', 'php', 'go', 'rust', 'swift'
        }
    
    async def generate_code_fix(
        self,
        hypothesis: Hypothesis,
        issue: Issue,
        source_files: List[SourceFile],
        target_file_path: Optional[str] = None
    ) -> CodeFix:
        """Generate a complete code fix based on the winning hypothesis"""
        
        # Identify the primary target file
        if target_file_path:
            target_file = next((sf for sf in source_files if sf.file_path == target_file_path), None)
        else:
            target_file = await self._identify_primary_target_file(hypothesis, source_files)
        
        if not target_file:
            raise ValueError("No suitable target file identified for code generation")
        
        # Generate the actual code fix
        fix_data = await self._generate_fix_implementation(hypothesis, issue, target_file, source_files)
        
        # Create CodeFix object
        code_fix = CodeFix(
            id=str(uuid.uuid4()),
            hypothesis_id=hypothesis.id,
            file_path=target_file.file_path,
            language=target_file.language,
            original_code=target_file.content,
            fixed_code=fix_data['fixed_code'],
            changes=fix_data['changes'],
            explanation=fix_data['explanation'],
            confidence=fix_data['confidence'],
            test_suggestions=fix_data.get('test_suggestions', []),
            rollback_instructions=fix_data.get('rollback_instructions', []),
            created_at=datetime.now()
        )
        
        return code_fix
    
    async def generate_multiple_fixes(
        self,
        hypothesis: Hypothesis,
        issue: Issue,
        source_files: List[SourceFile],
        max_fixes: int = 3
    ) -> List[CodeFix]:
        """Generate multiple code fixes for different files or approaches"""
        
        fixes = []
        
        # Get relevant files for this hypothesis
        relevant_files = await self._get_relevant_files_for_hypothesis(hypothesis, source_files)
        
        for i, target_file in enumerate(relevant_files[:max_fixes]):
            try:
                fix = await self.generate_code_fix(hypothesis, issue, source_files, target_file.file_path)
                fixes.append(fix)
            except Exception as e:
                print(f"Warning: Could not generate fix for {target_file.file_path}: {e}")
        
        return fixes
    
    async def _identify_primary_target_file(
        self, 
        hypothesis: Hypothesis, 
        source_files: List[SourceFile]
    ) -> Optional[SourceFile]:
        """Identify the primary file that should be modified"""
        
        # First, check if hypothesis specifically mentions files
        mentioned_files = []
        hypothesis_text = f"{hypothesis.description} {hypothesis.root_cause} {hypothesis.proposed_solution}".lower()
        
        for source_file in source_files:
            file_name = Path(source_file.file_path).name.lower()
            if file_name in hypothesis_text or source_file.file_path.lower() in hypothesis_text:
                mentioned_files.append(source_file)
        
        if mentioned_files:
            # Return the file with highest relevance score among mentioned files
            return max(mentioned_files, key=lambda f: getattr(f, 'relevance_score', 0.0))
        
        # If no specific files mentioned, use LLM to identify target
        system_prompt = """You are identifying the primary file that should be modified to fix a software issue.
        Analyze the hypothesis and available files to determine the best target for code changes."""
        
        file_summaries = []
        for sf in source_files[:10]:  # Top 10 most relevant files
            file_summaries.append({
                "file_path": sf.file_path,
                "language": sf.language,
                "size_lines": sf.content.count('\n') + 1,
                "functions": sf.relevant_functions[:5],
                "classes": sf.classes[:3],
                "relevance_score": getattr(sf, 'relevance_score', 0.0)
            })
        
        prompt = f"""
        Identify the primary file to modify for this fix:
        
        HYPOTHESIS:
        Title: {hypothesis.title}
        Root Cause: {hypothesis.root_cause}
        Proposed Solution: {hypothesis.proposed_solution}
        
        AVAILABLE FILES:
        {json.dumps(file_summaries, indent=2)}
        
        Which file is the best candidate for implementing the fix?
        Consider:
        1. Relevance to the root cause
        2. Likelihood of containing the bug
        3. Appropriate place for the proposed solution
        4. File size and complexity
        """
        
        schema = {
            "type": "object",
            "properties": {
                "selected_file_path": {
                    "type": "string",
                    "description": "Path of the file to modify"
                },
                "reasoning": {
                    "type": "string",
                    "description": "Why this file was selected"
                },
                "confidence": {
                    "type": "number",
                    "minimum": 0.0,
                    "maximum": 1.0,
                    "description": "Confidence in file selection"
                }
            },
            "required": ["selected_file_path", "reasoning"]
        }
        
        try:
            response = await self.llm.generate_structured(prompt, schema, system_prompt)
            data = json.loads(response.content)
            
            selected_path = data["selected_file_path"]
            return next((sf for sf in source_files if sf.file_path == selected_path), None)
            
        except Exception as e:
            print(f"Warning: Could not identify target file using LLM: {e}")
            # Fallback: return file with highest relevance score
            return max(source_files, key=lambda f: getattr(f, 'relevance_score', 0.0))
    
    async def _generate_fix_implementation(
        self,
        hypothesis: Hypothesis,
        issue: Issue,
        target_file: SourceFile,
        all_source_files: List[SourceFile]
    ) -> Dict[str, Any]:
        """Generate the actual code implementation for the fix"""
        
        system_prompt = f"""You are an expert software engineer implementing a bug fix.
        Generate production-ready code that fixes the issue while maintaining code quality and following best practices.
        
        Language: {target_file.language}
        Ensure your code follows {target_file.language} conventions and best practices."""
        
        # Prepare context about related files
        related_context = []
        for sf in all_source_files[:5]:
            if sf.file_path != target_file.file_path:
                related_context.append({
                    "file_path": sf.file_path,
                    "language": sf.language,
                    "key_functions": sf.relevant_functions[:3],
                    "key_classes": sf.classes[:2],
                    "imports": sf.imports[:5]
                })
        
        prompt = f"""
        Generate a complete code fix for this issue:
        
        ISSUE:
        Title: {issue.title}
        Description: {issue.description}
        Error Message: {issue.error_message or 'None'}
        
        WINNING HYPOTHESIS:
        Title: {hypothesis.title}
        Root Cause: {hypothesis.root_cause}
        Proposed Solution: {hypothesis.proposed_solution}
        Supporting Evidence: {chr(10).join(f'- {e}' for e in hypothesis.evidence[:5])}
        
        TARGET FILE TO MODIFY:
        File: {target_file.file_path}
        Language: {target_file.language}
        Current Content:
        ```{target_file.language}
        {target_file.content}
        ```
        
        RELATED FILES CONTEXT:
        {json.dumps(related_context, indent=2) if related_context else 'None'}
        
        Generate a complete fix that:
        1. Addresses the root cause identified in the hypothesis
        2. Implements the proposed solution
        3. Maintains code quality and follows language conventions
        4. Includes proper error handling where appropriate
        5. Preserves existing functionality
        6. Adds comments explaining the fix where helpful
        
        Provide the complete fixed file content, not just the changed parts.
        """
        
        schema = {
            "type": "object",
            "properties": {
                "fixed_code": {
                    "type": "string",
                    "description": "Complete fixed file content"
                },
                "changes": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "type": {
                                "type": "string",
                                "enum": ["addition", "deletion", "modification"],
                                "description": "Type of change"
                            },
                            "line_number": {
                                "type": "integer",
                                "description": "Approximate line number of change"
                            },
                            "description": {
                                "type": "string",
                                "description": "Description of the change"
                            },
                            "old_code": {
                                "type": "string",
                                "description": "Original code (for modifications/deletions)"
                            },
                            "new_code": {
                                "type": "string",
                                "description": "New code (for additions/modifications)"
                            }
                        },
                        "required": ["type", "description"]
                    },
                    "description": "List of changes made"
                },
                "explanation": {
                    "type": "string",
                    "description": "Detailed explanation of the fix and how it addresses the root cause"
                },
                "confidence": {
                    "type": "number",
                    "minimum": 0.0,
                    "maximum": 1.0,
                    "description": "Confidence that this fix will resolve the issue"
                },
                "test_suggestions": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Suggestions for testing the fix"
                },
                "rollback_instructions": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Instructions for rolling back the fix if needed"
                },
                "side_effects": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Potential side effects or considerations"
                }
            },
            "required": ["fixed_code", "changes", "explanation", "confidence"]
        }
        
        response = await self.llm.generate_structured(prompt, schema, system_prompt)
        return json.loads(response.content)
    
    async def _get_relevant_files_for_hypothesis(
        self,
        hypothesis: Hypothesis,
        source_files: List[SourceFile]
    ) -> List[SourceFile]:
        """Get files that are relevant for implementing this hypothesis"""
        
        # Start with files mentioned in hypothesis
        mentioned_files = []
        hypothesis_text = f"{hypothesis.description} {hypothesis.root_cause} {hypothesis.proposed_solution}".lower()
        
        for source_file in source_files:
            file_name = Path(source_file.file_path).name.lower()
            if file_name in hypothesis_text:
                mentioned_files.append(source_file)
        
        # Add files from supporting_files if available
        if hasattr(hypothesis, 'supporting_files') and hypothesis.supporting_files:
            for file_path in hypothesis.supporting_files:
                matching_file = next((sf for sf in source_files if file_path in sf.file_path), None)
                if matching_file and matching_file not in mentioned_files:
                    mentioned_files.append(matching_file)
        
        # If no specific files, return top files by relevance
        if not mentioned_files:
            return sorted(source_files, key=lambda f: getattr(f, 'relevance_score', 0.0), reverse=True)[:5]
        
        return mentioned_files
    
    async def validate_code_fix(
        self,
        code_fix: CodeFix,
        original_issue: Issue
    ) -> Dict[str, Any]:
        """Validate that the generated code fix is sound"""
        
        system_prompt = f"""You are reviewing a code fix for quality, correctness, and completeness.
        Analyze the fix critically and provide detailed feedback.
        
        Focus on {code_fix.language} language-specific best practices."""
        
        prompt = f"""
        Review this code fix for quality and correctness:
        
        ORIGINAL ISSUE:
        {original_issue.title}
        {original_issue.description}
        
        CODE FIX:
        File: {code_fix.file_path}
        Language: {code_fix.language}
        
        ORIGINAL CODE:
        ```{code_fix.language}
        {code_fix.original_code[:1000]}...
        ```
        
        FIXED CODE:
        ```{code_fix.language}
        {code_fix.fixed_code[:1000]}...
        ```
        
        EXPLANATION:
        {code_fix.explanation}
        
        CHANGES MADE:
        {json.dumps(code_fix.changes, indent=2)}
        
        Evaluate the fix on:
        1. Correctness - Does it actually fix the issue?
        2. Code quality - Follows language conventions and best practices?
        3. Completeness - Are all necessary changes included?
        4. Safety - Won't introduce new bugs or security issues?
        5. Maintainability - Is the code clean and understandable?
        
        Provide detailed feedback and a quality score.
        """
        
        schema = {
            "type": "object",
            "properties": {
                "quality_score": {
                    "type": "number",
                    "minimum": 0.0,
                    "maximum": 1.0,
                    "description": "Overall quality score"
                },
                "correctness_assessment": {
                    "type": "object",
                    "properties": {
                        "score": {"type": "number", "minimum": 0.0, "maximum": 1.0},
                        "feedback": {"type": "string"}
                    }
                },
                "code_quality_assessment": {
                    "type": "object",
                    "properties": {
                        "score": {"type": "number", "minimum": 0.0, "maximum": 1.0},
                        "feedback": {"type": "string"}
                    }
                },
                "completeness_assessment": {
                    "type": "object",
                    "properties": {
                        "score": {"type": "number", "minimum": 0.0, "maximum": 1.0},
                        "feedback": {"type": "string"}
                    }
                },
                "safety_assessment": {
                    "type": "object",
                    "properties": {
                        "score": {"type": "number", "minimum": 0.0, "maximum": 1.0},
                        "feedback": {"type": "string"}
                    }
                },
                "strengths": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Strengths of the fix"
                },
                "weaknesses": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Weaknesses or concerns"
                },
                "improvement_suggestions": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Suggestions for improvement"
                },
                "approval_recommendation": {
                    "type": "string",
                    "enum": ["approve", "approve_with_changes", "reject"],
                    "description": "Recommendation for this fix"
                }
            },
            "required": ["quality_score", "approval_recommendation"]
        }
        
        response = await self.llm.generate_structured(prompt, schema, system_prompt)
        return json.loads(response.content)
    
    async def generate_test_code(
        self,
        code_fix: CodeFix,
        issue: Issue,
        test_framework: Optional[str] = None
    ) -> str:
        """Generate test code to verify the fix works"""
        
        # Detect common test frameworks based on language
        if not test_framework:
            test_framework = self._detect_test_framework(code_fix.language)
        
        system_prompt = f"""You are generating test code to verify a bug fix.
        Create comprehensive tests using {test_framework} for {code_fix.language}.
        
        Generate tests that:
        1. Reproduce the original bug (should fail before fix)
        2. Verify the fix works (should pass after fix)
        3. Test edge cases
        4. Ensure no regressions"""
        
        prompt = f"""
        Generate test code for this bug fix:
        
        ORIGINAL ISSUE:
        {issue.title}
        {issue.description}
        Error: {issue.error_message or 'None'}
        
        CODE FIX:
        File: {code_fix.file_path}
        Language: {code_fix.language}
        Changes: {chr(10).join(f"- {change['description']}" for change in code_fix.changes)}
        
        FIXED CODE SNIPPET:
        ```{code_fix.language}
        {code_fix.fixed_code[:500]}...
        ```
        
        Test Framework: {test_framework}
        
        Create comprehensive tests including:
        1. A test that reproduces the original bug
        2. Tests that verify the fix works correctly
        3. Edge case tests
        4. Regression tests for related functionality
        
        Make tests clear, maintainable, and following {test_framework} best practices.
        """
        
        schema = {
            "type": "object",
            "properties": {
                "test_code": {
                    "type": "string",
                    "description": f"Complete test code using {test_framework}"
                },
                "test_description": {
                    "type": "string",
                    "description": "Description of what the tests cover"
                },
                "setup_instructions": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Instructions for setting up and running the tests"
                }
            },
            "required": ["test_code"]
        }
        
        response = await self.llm.generate_structured(prompt, schema, system_prompt)
        data = json.loads(response.content)
        return data["test_code"]
    
    def _detect_test_framework(self, language: str) -> str:
        """Detect appropriate test framework for the language"""
        frameworks = {
            'python': 'pytest',
            'javascript': 'Jest',
            'typescript': 'Jest',
            'java': 'JUnit',
            'cpp': 'Google Test',
            'c': 'Unity',
            'csharp': 'NUnit',
            'ruby': 'RSpec',
            'php': 'PHPUnit',
            'go': 'Go testing',
            'rust': 'Rust test',
            'swift': 'XCTest'
        }
        return frameworks.get(language, 'unit testing framework')
    
    async def create_deployment_package(
        self,
        code_fixes: List[CodeFix],
        issue: Issue,
        hypothesis: Hypothesis
    ) -> Dict[str, Any]:
        """Create a deployment package with all fixes and documentation"""
        
        package = {
            "deployment_id": str(uuid.uuid4()),
            "issue": {
                "title": issue.title,
                "description": issue.description,
                "id": getattr(issue, 'id', 'unknown')
            },
            "winning_hypothesis": {
                "id": hypothesis.id,
                "title": hypothesis.title,
                "confidence": hypothesis.confidence
            },
            "fixes": [],
            "deployment_notes": await self._generate_deployment_notes(code_fixes, issue),
            "created_at": datetime.now().isoformat()
        }
        
        for fix in code_fixes:
            package["fixes"].append({
                "file_path": fix.file_path,
                "language": fix.language,
                "confidence": fix.confidence,
                "changes_summary": [change["description"] for change in fix.changes],
                "backup_original": True,  # Always backup original files
                "test_suggestions": fix.test_suggestions
            })
        
        return package
    
    async def _generate_deployment_notes(
        self,
        code_fixes: List[CodeFix], 
        issue: Issue
    ) -> str:
        """Generate deployment notes and instructions"""
        
        system_prompt = """Generate clear deployment notes for code fixes.
        Include pre-deployment checks, deployment steps, post-deployment verification, and rollback procedures."""
        
        fix_summaries = []
        for fix in code_fixes:
            fix_summaries.append({
                "file": fix.file_path,
                "changes": len(fix.changes),
                "confidence": fix.confidence,
                "key_changes": [c["description"] for c in fix.changes[:3]]
            })
        
        prompt = f"""
        Generate deployment notes for these code fixes:
        
        ISSUE BEING FIXED:
        {issue.title}
        
        CODE FIXES:
        {json.dumps(fix_summaries, indent=2)}
        
        Create comprehensive deployment notes including:
        1. Pre-deployment checklist
        2. Deployment steps
        3. Post-deployment verification
        4. Rollback procedures
        5. Monitoring recommendations
        """
        
        schema = {
            "type": "object",
            "properties": {
                "deployment_notes": {
                    "type": "string",
                    "description": "Complete deployment notes in markdown format"
                }
            },
            "required": ["deployment_notes"]
        }
        
        response = await self.llm.generate_structured(prompt, schema, system_prompt)
        data = json.loads(response.content)
        return data["deployment_notes"]