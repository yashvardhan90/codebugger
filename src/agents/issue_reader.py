"""
Issue Reader Agent - Parses and analyzes software issues
"""
import re
import json
import yaml
from pathlib import Path
from typing import Dict, Any, Optional, List
from dataclasses import dataclass
import requests
from bs4 import BeautifulSoup

from ..models.base_model import BaseLLMProvider
from ..core.data_structures import Issue, IssueType, Priority


class IssueReader:
    """Agent responsible for reading and parsing various types of issues"""
    
    def __init__(self, llm_provider: BaseLLMProvider):
        self.llm = llm_provider
        
    async def parse_issue(self, source: str, source_type: str = "auto") -> Issue:
        """Parse an issue from various sources"""
        
        if source_type == "auto":
            source_type = self._detect_source_type(source)
        
        if source_type == "file":
            return await self._parse_file(source)
        elif source_type == "github_url":
            return await self._parse_github_issue(source)
        elif source_type == "text":
            return await self._parse_text_issue(source)
        elif source_type == "error_log":
            return await self._parse_error_log(source)
        else:
            raise ValueError(f"Unsupported source type: {source_type}")
    
    def _detect_source_type(self, source: str) -> str:
        """Automatically detect the type of issue source"""
        if source.startswith("https://github.com") and "/issues/" in source:
            return "github_url"
        elif Path(source).exists():
            return "file"
        elif "Traceback" in source or "Error:" in source or "Exception:" in source:
            return "error_log"
        else:
            return "text"
    
    async def _parse_file(self, file_path: str) -> Issue:
        """Parse issue from a file"""
        path = Path(file_path)
        if not path.exists():
            raise FileNotFoundError(f"Issue file not found: {file_path}")
        
        content = path.read_text(encoding='utf-8')
        
        # Try different file formats
        if path.suffix.lower() == '.json':
            return self._parse_json_issue(content)
        elif path.suffix.lower() in ['.yml', '.yaml']:
            return self._parse_yaml_issue(content)
        else:
            return await self._parse_text_issue(content)
    
    def _parse_json_issue(self, content: str) -> Issue:
        """Parse issue from JSON format"""
        try:
            data = json.loads(content)
            return Issue(
                title=data.get('title', 'Untitled Issue'),
                description=data.get('description', ''),
                issue_type=IssueType(data.get('type', 'bug_report')),
                priority=Priority(data.get('priority', 2)),
                stack_trace=data.get('stack_trace'),
                error_message=data.get('error_message'),
                environment=data.get('environment'),
                steps_to_reproduce=data.get('steps_to_reproduce', []),
                expected_behavior=data.get('expected_behavior'),
                actual_behavior=data.get('actual_behavior'),
                tags=set(data.get('tags', [])),
                metadata=data.get('metadata', {})
            )
        except json.JSONDecodeError as e:
            raise ValueError(f"Invalid JSON issue format: {e}")
    
    def _parse_yaml_issue(self, content: str) -> Issue:
        """Parse issue from YAML format"""
        try:
            data = yaml.safe_load(content)
            return Issue(
                title=data.get('title', 'Untitled Issue'),
                description=data.get('description', ''),
                issue_type=IssueType(data.get('type', 'bug_report')),
                priority=Priority(data.get('priority', 2)),
                stack_trace=data.get('stack_trace'),
                error_message=data.get('error_message'),
                environment=data.get('environment'),
                steps_to_reproduce=data.get('steps_to_reproduce', []),
                expected_behavior=data.get('expected_behavior'),
                actual_behavior=data.get('actual_behavior'),
                tags=set(data.get('tags', [])),
                metadata=data.get('metadata', {})
            )
        except yaml.YAMLError as e:
            raise ValueError(f"Invalid YAML issue format: {e}")
    
    async def _parse_text_issue(self, content: str) -> Issue:
        """Parse issue from free-form text using LLM"""
        
        system_prompt = """You are an expert at analyzing software bug reports and issues. 
Parse the provided text into structured information about the software issue."""
        
        schema = {
            "type": "object",
            "properties": {
                "title": {"type": "string", "description": "A concise title for the issue"},
                "description": {"type": "string", "description": "Detailed description of the issue"},
                "issue_type": {
                    "type": "string", 
                    "enum": ["bug_report", "error_log", "github_issue", "stack_trace", "build_failure"]
                },
                "priority": {"type": "integer", "minimum": 1, "maximum": 4},
                "error_message": {"type": "string", "description": "Main error message if any"},
                "stack_trace": {"type": "string", "description": "Stack trace if present"},
                "steps_to_reproduce": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Steps to reproduce the issue"
                },
                "expected_behavior": {"type": "string", "description": "What should happen"},
                "actual_behavior": {"type": "string", "description": "What actually happens"},
                "environment": {
                    "type": "object",
                    "description": "Environment details like OS, language version, etc."
                },
                "tags": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Relevant tags for categorizing the issue"
                }
            },
            "required": ["title", "description", "issue_type"]
        }
        
        prompt = f"""
Analyze this software issue and extract structured information:

{content}

Extract all relevant information and classify the issue type appropriately.
If information is not available, omit those fields or use null.
"""
        
        response = await self.llm.generate_structured(prompt, schema, system_prompt)
        data = json.loads(response.content)
        
        return Issue(
            title=data['title'],
            description=data['description'],
            issue_type=IssueType(data['issue_type']),
            priority=Priority(data.get('priority', 2)),
            stack_trace=data.get('stack_trace'),
            error_message=data.get('error_message'),
            environment=data.get('environment'),
            steps_to_reproduce=data.get('steps_to_reproduce', []),
            expected_behavior=data.get('expected_behavior'),
            actual_behavior=data.get('actual_behavior'),
            tags=set(data.get('tags', [])),
            metadata={"parsed_from": "text", "original_content": content}
        )
    
    async def _parse_error_log(self, content: str) -> Issue:
        """Parse issue from error log or stack trace"""
        
        # Extract key information from error log
        lines = content.split('\n')
        
        # Find error message
        error_message = None
        stack_trace = None
        
        for line in lines:
            if any(keyword in line for keyword in ['Error:', 'Exception:', 'FATAL:']):
                error_message = line.strip()
                break
        
        # Check if this looks like a stack trace
        if any('at ' in line or 'File "' in line for line in lines):
            stack_trace = content
        
        # Use LLM to extract more structured information
        system_prompt = """You are an expert at analyzing error logs and stack traces.
Extract structured information from this error log."""
        
        schema = {
            "type": "object",
            "properties": {
                "title": {"type": "string", "description": "Concise title describing the error"},
                "description": {"type": "string", "description": "Detailed description of what went wrong"},
                "error_type": {"type": "string", "description": "Type of error (e.g., NullPointerException)"},
                "root_cause": {"type": "string", "description": "Likely root cause of the error"},
                "affected_files": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Files mentioned in the stack trace"
                },
                "line_numbers": {
                    "type": "array", 
                    "items": {"type": "integer"},
                    "description": "Line numbers mentioned in the error"
                },
                "tags": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Relevant tags for this error"
                }
            },
            "required": ["title", "description"]
        }
        
        prompt = f"""
Analyze this error log and extract key information:

{content}

Focus on identifying the root cause and providing a clear description of the problem.
"""
        
        response = await self.llm.generate_structured(prompt, schema, system_prompt)
        data = json.loads(response.content)
        
        return Issue(
            title=data['title'],
            description=data['description'],
            issue_type=IssueType.ERROR_LOG,
            priority=Priority.HIGH,
            stack_trace=stack_trace,
            error_message=error_message,
            tags=set(data.get('tags', [])),
            metadata={
                "parsed_from": "error_log",
                "error_type": data.get('error_type'),
                "affected_files": data.get('affected_files', []),
                "line_numbers": data.get('line_numbers', []),
                "root_cause": data.get('root_cause')
            }
        )
    
    async def _parse_github_issue(self, url: str) -> Issue:
        """Parse issue from GitHub URL"""
        try:
            # Extract owner, repo, and issue number from URL
            match = re.match(r'https://github\.com/([^/]+)/([^/]+)/issues/(\d+)', url)
            if not match:
                raise ValueError("Invalid GitHub issue URL")
            
            owner, repo, issue_num = match.groups()
            
            # Fetch issue data (in a real implementation, you'd use GitHub API)
            # For now, we'll scrape the HTML (note: this is rate-limited and not recommended for production)
            response = requests.get(url)
            response.raise_for_status()
            
            soup = BeautifulSoup(response.content, 'html.parser')
            
            # Extract title
            title_elem = soup.find('h1', class_='gh-header-title')
            title = title_elem.get_text().strip() if title_elem else f"GitHub Issue #{issue_num}"
            
            # Extract description
            desc_elem = soup.find('td', class_='d-block comment-body')
            description = desc_elem.get_text().strip() if desc_elem else ""
            
            # Extract labels as tags
            label_elems = soup.find_all('a', class_='IssueLabel')
            tags = {elem.get_text().strip() for elem in label_elems}
            
            return Issue(
                title=title,
                description=description,
                issue_type=IssueType.GITHUB_ISSUE,
                priority=Priority.MEDIUM,
                tags=tags,
                metadata={
                    "github_url": url,
                    "repository": f"{owner}/{repo}",
                    "issue_number": issue_num
                }
            )
            
        except Exception as e:
            raise ValueError(f"Failed to parse GitHub issue: {e}")
    
    async def enrich_issue(self, issue: Issue, developer_context: Optional[str] = None) -> Issue:
        """Enrich issue with additional analysis and developer context"""
        
        system_prompt = """You are a senior software engineer analyzing a bug report.
Provide additional insights and categorization for this issue."""
        
        prompt = f"""
Analyze this software issue and provide additional insights:

Title: {issue.title}
Description: {issue.description}
Type: {issue.issue_type.value}
Error Message: {issue.error_message or 'None'}
Stack Trace: {issue.stack_trace or 'None'}

"""
        
        if developer_context:
            prompt += f"\nDeveloper Context: {developer_context}\n"
        
        prompt += """
Provide:
1. Severity assessment (1-4, where 4 is critical)
2. Additional relevant tags
3. Potential affected components
4. Urgency level
5. Initial investigation areas

Respond in JSON format.
"""
        
        schema = {
            "type": "object",
            "properties": {
                "severity": {"type": "integer", "minimum": 1, "maximum": 4},
                "additional_tags": {"type": "array", "items": {"type": "string"}},
                "affected_components": {"type": "array", "items": {"type": "string"}},
                "urgency": {"type": "string", "enum": ["low", "medium", "high", "critical"]},
                "investigation_areas": {"type": "array", "items": {"type": "string"}},
                "similar_issues": {"type": "array", "items": {"type": "string"}},
                "complexity_estimate": {"type": "string", "enum": ["simple", "moderate", "complex", "very_complex"]}
            }
        }
        
        response = await self.llm.generate_structured(prompt, schema, system_prompt)
        data = json.loads(response.content)
        
        # Update issue with enriched information
        issue.tags.update(data.get('additional_tags', []))
        issue.metadata.update({
            "severity": data.get('severity'),
            "affected_components": data.get('affected_components', []),
            "urgency": data.get('urgency'),
            "investigation_areas": data.get('investigation_areas', []),
            "similar_issues": data.get('similar_issues', []),
            "complexity_estimate": data.get('complexity_estimate'),
            "enriched": True
        })
        
        return issue