"""
Planning Agent - Creates systematic debugging plans
"""
import json
import uuid
from typing import List, Dict, Any, Optional
from datetime import datetime

from ..models.base_model import BaseLLMProvider
from ..core.data_structures import Issue, DebuggingPlan, SourceFile


class PlanningAgent:
    """Agent responsible for creating systematic debugging plans"""
    
    def __init__(self, llm_provider: BaseLLMProvider):
        self.llm = llm_provider
    
    async def create_debugging_plan(
        self, 
        issue: Issue, 
        available_files: Optional[List[str]] = None,
        context: Optional[str] = None
    ) -> DebuggingPlan:
        """Create a comprehensive debugging plan for the given issue"""
        
        system_prompt = """You are a senior software engineer and debugging expert.
Create a systematic, step-by-step debugging plan for software issues.
Focus on methodical investigation, evidence gathering, and hypothesis-driven debugging."""
        
        prompt = f"""
Create a comprehensive debugging plan for this software issue:

Title: {issue.title}
Description: {issue.description}
Issue Type: {issue.issue_type.value}
Priority: {issue.priority.value}
Error Message: {issue.error_message or 'None'}
Stack Trace: {issue.stack_trace or 'None'}
Tags: {', '.join(issue.tags) if issue.tags else 'None'}

Environment: {json.dumps(issue.environment, indent=2) if issue.environment else 'Not specified'}

Steps to Reproduce: {chr(10).join(f'{i+1}. {step}' for i, step in enumerate(issue.steps_to_reproduce)) if issue.steps_to_reproduce else 'Not provided'}

Expected Behavior: {issue.expected_behavior or 'Not specified'}
Actual Behavior: {issue.actual_behavior or 'Not specified'}

Additional Context: {context or 'None'}

Available Files: {', '.join(available_files) if available_files else 'Will be determined during investigation'}

Create a systematic debugging plan that includes:
1. Initial assessment and triage
2. Information gathering steps
3. Hypothesis generation strategy
4. Investigation methodology
5. Testing and validation approach
6. Resolution and verification steps

The plan should be practical, methodical, and focused on root cause analysis.
"""

        schema = {
            "type": "object",
            "properties": {
                "plan_overview": {
                    "type": "string",
                    "description": "High-level overview of the debugging approach"
                },
                "steps": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Detailed step-by-step debugging plan"
                },
                "investigation_areas": {
                    "type": "array", 
                    "items": {"type": "string"},
                    "description": "Key areas to investigate"
                },
                "required_information": {
                    "type": "array",
                    "items": {"type": "string"}, 
                    "description": "Information needed for debugging"
                },
                "data_collection_strategy": {
                    "type": "string",
                    "description": "How to collect relevant data and code"
                },
                "hypothesis_generation_approach": {
                    "type": "string",
                    "description": "Approach for generating debugging hypotheses"
                },
                "testing_strategy": {
                    "type": "string",
                    "description": "How to test hypotheses and solutions"
                },
                "estimated_effort": {
                    "type": "string",
                    "enum": ["low", "medium", "high", "very_high"],
                    "description": "Estimated effort level"
                },
                "confidence": {
                    "type": "number",
                    "minimum": 0.0,
                    "maximum": 1.0,
                    "description": "Confidence in the debugging plan"
                },
                "risk_factors": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Potential risks and challenges"
                },
                "success_criteria": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Criteria for successful resolution"
                }
            },
            "required": ["steps", "investigation_areas", "required_information", "estimated_effort"]
        }
        
        response = await self.llm.generate_structured(prompt, schema, system_prompt)
        data = json.loads(response.content)
        
        plan = DebuggingPlan(
            issue_id=str(uuid.uuid4()),
            steps=data["steps"],
            investigation_areas=data["investigation_areas"],
            required_information=data["required_information"],
            estimated_effort=data["estimated_effort"],
            confidence=data.get("confidence", 0.7)
        )
        
        # Store additional plan metadata
        plan.metadata = {
            "overview": data.get("plan_overview"),
            "data_collection_strategy": data.get("data_collection_strategy"),
            "hypothesis_generation_approach": data.get("hypothesis_generation_approach"),
            "testing_strategy": data.get("testing_strategy"),
            "risk_factors": data.get("risk_factors", []),
            "success_criteria": data.get("success_criteria", [])
        }
        
        return plan
    
    async def refine_plan(
        self, 
        plan: DebuggingPlan, 
        new_information: str,
        findings: Optional[List[str]] = None
    ) -> DebuggingPlan:
        """Refine an existing plan based on new information or findings"""
        
        system_prompt = """You are refining a debugging plan based on new information.
Update the plan to incorporate new findings while maintaining a systematic approach."""
        
        current_plan = {
            "steps": plan.steps,
            "investigation_areas": plan.investigation_areas,
            "required_information": plan.required_information,
            "estimated_effort": plan.estimated_effort
        }
        
        prompt = f"""
Current Debugging Plan:
{json.dumps(current_plan, indent=2)}

New Information:
{new_information}

"""
        
        if findings:
            prompt += f"""
Recent Findings:
{chr(10).join(f'- {finding}' for finding in findings)}

"""
        
        prompt += """
Refine the debugging plan to:
1. Incorporate the new information
2. Adjust investigation priorities
3. Add or modify steps as needed
4. Update effort estimates if necessary
5. Maintain systematic approach

Provide the updated plan with explanations for major changes.
"""
        
        schema = {
            "type": "object",
            "properties": {
                "updated_steps": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Updated step-by-step plan"
                },
                "updated_investigation_areas": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Updated investigation areas"
                },
                "updated_required_information": {
                    "type": "array", 
                    "items": {"type": "string"},
                    "description": "Updated information requirements"
                },
                "updated_estimated_effort": {
                    "type": "string",
                    "enum": ["low", "medium", "high", "very_high"]
                },
                "changes_made": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Summary of changes made to the plan"
                },
                "rationale": {
                    "type": "string",
                    "description": "Explanation for the refinements"
                },
                "updated_confidence": {
                    "type": "number",
                    "minimum": 0.0,
                    "maximum": 1.0
                }
            },
            "required": ["updated_steps", "updated_investigation_areas", "updated_required_information"]
        }
        
        response = await self.llm.generate_structured(prompt, schema, system_prompt)
        data = json.loads(response.content)
        
        # Update the plan
        plan.steps = data["updated_steps"]
        plan.investigation_areas = data["updated_investigation_areas"] 
        plan.required_information = data["updated_required_information"]
        plan.estimated_effort = data.get("updated_estimated_effort", plan.estimated_effort)
        plan.confidence = data.get("updated_confidence", plan.confidence)
        
        # Add refinement history
        if not hasattr(plan, 'refinement_history'):
            plan.refinement_history = []
        
        plan.refinement_history.append({
            "timestamp": datetime.now().isoformat(),
            "new_information": new_information,
            "changes_made": data.get("changes_made", []),
            "rationale": data.get("rationale", "")
        })
        
        return plan
    
    async def prioritize_investigation_areas(
        self, 
        plan: DebuggingPlan, 
        available_resources: Dict[str, Any]
    ) -> List[Dict[str, Any]]:
        """Prioritize investigation areas based on available resources and impact"""
        
        system_prompt = """You are prioritizing investigation areas for debugging.
Consider impact, effort, resource availability, and likelihood of finding root cause."""
        
        prompt = f"""
Prioritize these investigation areas for debugging:

Investigation Areas:
{chr(10).join(f'- {area}' for area in plan.investigation_areas)}

Available Resources:
{json.dumps(available_resources, indent=2)}

Debugging Steps:
{chr(10).join(f'{i+1}. {step}' for i, step in enumerate(plan.steps))}

Provide priority ranking (1-5, where 5 is highest priority) for each area based on:
- Likelihood of finding root cause
- Impact on issue resolution
- Required effort and resources
- Dependencies between areas
- Time sensitivity

For each area, provide reasoning for the priority level.
"""
        
        schema = {
            "type": "object", 
            "properties": {
                "prioritized_areas": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "area": {"type": "string"},
                            "priority": {"type": "integer", "minimum": 1, "maximum": 5},
                            "reasoning": {"type": "string"},
                            "estimated_effort": {"type": "string", "enum": ["low", "medium", "high"]},
                            "dependencies": {"type": "array", "items": {"type": "string"}},
                            "expected_outcome": {"type": "string"}
                        },
                        "required": ["area", "priority", "reasoning"]
                    }
                },
                "recommended_order": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Recommended order of investigation"
                }
            },
            "required": ["prioritized_areas"]
        }
        
        response = await self.llm.generate_structured(prompt, schema, system_prompt)
        data = json.loads(response.content)
        
        return data["prioritized_areas"]
    
    async def generate_success_criteria(self, issue: Issue, plan: DebuggingPlan) -> List[str]:
        """Generate specific success criteria for resolving the issue"""
        
        system_prompt = """Define clear, measurable success criteria for resolving a software issue.
Focus on observable, testable outcomes."""
        
        prompt = f"""
Define success criteria for resolving this issue:

Issue: {issue.title}
Description: {issue.description}
Type: {issue.issue_type.value}
Error Message: {issue.error_message or 'None'}

Expected Behavior: {issue.expected_behavior or 'Not specified'}
Actual Behavior: {issue.actual_behavior or 'Not specified'}

Debugging Plan Overview:
{chr(10).join(f'- {area}' for area in plan.investigation_areas)}

Define specific, measurable criteria that indicate successful resolution:
- Functional criteria (what should work)
- Technical criteria (error resolution, performance)
- User experience criteria (if applicable)
- Testing criteria (verification methods)
- Stability criteria (no regressions)

Make criteria specific, testable, and observable.
"""
        
        schema = {
            "type": "object",
            "properties": {
                "success_criteria": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Specific success criteria"
                },
                "verification_methods": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "criterion": {"type": "string"},
                            "verification_method": {"type": "string"},
                            "acceptance_threshold": {"type": "string"}
                        }
                    }
                }
            },
            "required": ["success_criteria"]
        }
        
        response = await self.llm.generate_structured(prompt, schema, system_prompt)
        data = json.loads(response.content)
        
        # Store verification methods in plan metadata
        if hasattr(plan, 'metadata') and plan.metadata:
            plan.metadata["verification_methods"] = data.get("verification_methods", [])
        
        return data["success_criteria"]