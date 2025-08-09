"""
Data Collection Agent - Gathers relevant source code and external information
"""
import os
import re
import json
import asyncio
import aiohttp
import requests
from pathlib import Path
from typing import List, Dict, Any, Optional, Set
from urllib.parse import quote_plus
from datetime import datetime
import git
from bs4 import BeautifulSoup

from ..models.base_model import BaseLLMProvider
from ..core.data_structures import Issue, SourceFile, ExternalSource


class DataCollector:
    """Agent responsible for intelligent data collection"""
    
    def __init__(self, llm_provider: BaseLLMProvider):
        self.llm = llm_provider
        self.file_extensions = {
            '.py': 'python',
            '.js': 'javascript', 
            '.ts': 'typescript',
            '.java': 'java',
            '.cpp': 'cpp',
            '.c': 'c',
            '.cs': 'csharp',
            '.rb': 'ruby',
            '.php': 'php',
            '.go': 'go',
            '.rs': 'rust',
            '.swift': 'swift',
            '.kt': 'kotlin',
            '.scala': 'scala',
            '.r': 'r',
            '.sql': 'sql',
            '.sh': 'bash',
            '.yaml': 'yaml',
            '.yml': 'yaml',
            '.json': 'json',
            '.xml': 'xml',
            '.html': 'html',
            '.css': 'css'
        }
    
    async def collect_source_code(
        self, 
        issue: Issue, 
        codebase_path: str,
        max_files: int = 20
    ) -> List[SourceFile]:
        """Collect relevant source code files for the issue"""
        
        if not Path(codebase_path).exists():
            raise ValueError(f"Codebase path does not exist: {codebase_path}")
        
        # Step 1: Identify potentially relevant files
        candidate_files = await self._identify_relevant_files(issue, codebase_path)
        
        # Step 2: Analyze and rank files by relevance
        ranked_files = await self._rank_files_by_relevance(issue, candidate_files)
        
        # Step 3: Load and parse the most relevant files
        source_files = []
        for file_path, relevance_score in ranked_files[:max_files]:
            try:
                source_file = await self._load_source_file(file_path)
                source_file.relevance_score = relevance_score
                source_files.append(source_file)
            except Exception as e:
                print(f"Warning: Could not load file {file_path}: {e}")
        
        return source_files
    
    async def _identify_relevant_files(self, issue: Issue, codebase_path: str) -> List[str]:
        """Identify files that might be relevant to the issue"""
        
        candidate_files = []
        codebase = Path(codebase_path)
        
        # Get all source code files
        for ext in self.file_extensions.keys():
            candidate_files.extend(codebase.rglob(f"*{ext}"))
        
        # Filter out common irrelevant directories
        excluded_dirs = {
            'node_modules', '.git', '__pycache__', '.venv', 'venv',
            'build', 'dist', 'target', 'bin', 'obj', '.pytest_cache'
        }
        
        filtered_files = []
        for file_path in candidate_files:
            # Skip if file is in excluded directory
            if any(excluded_dir in file_path.parts for excluded_dir in excluded_dirs):
                continue
            
            # Skip files that are too large (>1MB)
            try:
                if file_path.stat().st_size > 1024 * 1024:
                    continue
            except:
                continue
                
            filtered_files.append(str(file_path))
        
        # If we have stack trace, prioritize files mentioned in it
        if issue.stack_trace:
            stack_trace_files = self._extract_files_from_stack_trace(issue.stack_trace)
            # Add stack trace files to the front of the list
            for st_file in stack_trace_files:
                matching_files = [f for f in filtered_files if st_file in f]
                for match in matching_files:
                    if match in filtered_files:
                        filtered_files.remove(match)
                    filtered_files.insert(0, match)
        
        return filtered_files[:100]  # Limit to prevent overwhelming analysis
    
    def _extract_files_from_stack_trace(self, stack_trace: str) -> List[str]:
        """Extract file names from stack trace"""
        files = []
        
        # Python stack trace pattern
        python_pattern = r'File "([^"]+)"'
        files.extend(re.findall(python_pattern, stack_trace))
        
        # Java stack trace pattern  
        java_pattern = r'at [\w.]+\(([^:]+\.java)'
        files.extend(re.findall(java_pattern, stack_trace))
        
        # JavaScript/TypeScript pattern
        js_pattern = r'at .+ \(([^:)]+\.[jt]s)'
        files.extend(re.findall(js_pattern, stack_trace))
        
        # C/C++ pattern
        cpp_pattern = r'in ([^\s]+\.[ch]pp?)'
        files.extend(re.findall(cpp_pattern, stack_trace))
        
        return list(set(files))  # Remove duplicates
    
    async def _rank_files_by_relevance(self, issue: Issue, file_paths: List[str]) -> List[tuple]:
        """Rank files by their relevance to the issue using LLM"""
        
        system_prompt = """You are analyzing source code files for relevance to a software issue.
Rate each file's relevance on a scale of 0.0 to 1.0 based on file path, name, and issue context."""
        
        # Create a summary of key terms from the issue
        key_terms = self._extract_key_terms(issue)
        
        prompt = f"""
Analyze these file paths for relevance to this software issue:

Issue: {issue.title}
Description: {issue.description}
Error Message: {issue.error_message or 'None'}
Key Terms: {', '.join(key_terms)}

File Paths:
{chr(10).join(f'{i+1}. {path}' for i, path in enumerate(file_paths[:50]))}

Rate each file's relevance (0.0 to 1.0) based on:
- File name/path relevance to issue
- Likely connection to error/problem domain
- File type appropriateness
- Directory structure context

Focus on files most likely to contain the bug or related code.
"""
        
        schema = {
            "type": "object",
            "properties": {
                "file_relevance": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "file_path": {"type": "string"},
                            "relevance_score": {"type": "number", "minimum": 0.0, "maximum": 1.0},
                            "reasoning": {"type": "string"}
                        },
                        "required": ["file_path", "relevance_score"]
                    }
                }
            },
            "required": ["file_relevance"]
        }
        
        # Process files in batches to handle large codebases
        batch_size = 50
        ranked_files = []
        
        for i in range(0, len(file_paths), batch_size):
            batch = file_paths[i:i+batch_size]
            batch_prompt = prompt.replace(
                chr(10).join(f'{i+1}. {path}' for i, path in enumerate(file_paths[:50])),
                chr(10).join(f'{j+1}. {path}' for j, path in enumerate(batch))
            )
            
            try:
                response = await self.llm.generate_structured(batch_prompt, schema, system_prompt)
                data = json.loads(response.content)
                
                for item in data["file_relevance"]:
                    ranked_files.append((item["file_path"], item["relevance_score"]))
            except Exception as e:
                print(f"Warning: Could not rank batch of files: {e}")
                # Fallback: assign medium relevance
                for path in batch:
                    ranked_files.append((path, 0.5))
        
        # Sort by relevance score (descending)
        ranked_files.sort(key=lambda x: x[1], reverse=True)
        return ranked_files
    
    def _extract_key_terms(self, issue: Issue) -> List[str]:
        """Extract key terms from issue for relevance analysis"""
        terms = set()
        
        # Extract from title and description
        text = f"{issue.title} {issue.description}".lower()
        
        # Extract potential class/function/variable names
        code_terms = re.findall(r'\b[a-zA-Z_][a-zA-Z0-9_]*\b', text)
        terms.update(code_terms)
        
        # Extract from error message
        if issue.error_message:
            error_terms = re.findall(r'\b[a-zA-Z_][a-zA-Z0-9_]*\b', issue.error_message.lower())
            terms.update(error_terms)
        
        # Add tags
        terms.update(tag.lower() for tag in issue.tags)
        
        # Filter out common words
        common_words = {
            'the', 'and', 'or', 'but', 'in', 'on', 'at', 'to', 'for', 'of', 'with',
            'by', 'is', 'are', 'was', 'were', 'be', 'been', 'being', 'have', 'has',
            'had', 'do', 'does', 'did', 'will', 'would', 'could', 'should', 'may',
            'might', 'can', 'cannot', 'this', 'that', 'these', 'those', 'error',
            'issue', 'problem', 'bug', 'when', 'where', 'how', 'what', 'why'
        }
        
        filtered_terms = [term for term in terms if len(term) > 2 and term not in common_words]
        return filtered_terms[:20]  # Return top 20 terms
    
    async def _load_source_file(self, file_path: str) -> SourceFile:
        """Load and analyze a source code file"""
        path = Path(file_path)
        
        try:
            content = path.read_text(encoding='utf-8', errors='ignore')
        except UnicodeDecodeError:
            # Try with different encodings
            for encoding in ['latin-1', 'cp1252']:
                try:
                    content = path.read_text(encoding=encoding)
                    break
                except UnicodeDecodeError:
                    continue
            else:
                raise ValueError(f"Could not decode file: {file_path}")
        
        # Determine language
        language = self.file_extensions.get(path.suffix.lower(), 'unknown')
        
        # Extract metadata
        functions = self._extract_functions(content, language)
        classes = self._extract_classes(content, language)
        imports = self._extract_imports(content, language)
        
        return SourceFile(
            file_path=file_path,
            content=content,
            language=language,
            size=len(content),
            last_modified=datetime.fromtimestamp(path.stat().st_mtime),
            relevant_functions=functions,
            classes=classes,
            imports=imports
        )
    
    def _extract_functions(self, content: str, language: str) -> List[str]:
        """Extract function names from source code"""
        functions = []
        
        if language == 'python':
            pattern = r'def\s+([a-zA-Z_][a-zA-Z0-9_]*)\s*\('
            functions = re.findall(pattern, content)
        elif language in ['javascript', 'typescript']:
            # Function declarations and expressions
            pattern = r'(?:function\s+([a-zA-Z_][a-zA-Z0-9_]*)|([a-zA-Z_][a-zA-Z0-9_]*)\s*[=:]\s*(?:function|\([^)]*\)\s*=>))'
            matches = re.findall(pattern, content)
            functions = [m[0] or m[1] for m in matches if m[0] or m[1]]
        elif language == 'java':
            pattern = r'(?:public|private|protected)?\s*(?:static)?\s*(?:\w+\s+)+([a-zA-Z_][a-zA-Z0-9_]*)\s*\([^)]*\)\s*\{'
            functions = re.findall(pattern, content)
        elif language in ['c', 'cpp']:
            pattern = r'(?:\w+\s+)+\*?\s*([a-zA-Z_][a-zA-Z0-9_]*)\s*\([^)]*\)\s*\{'
            functions = re.findall(pattern, content)
        
        return functions[:50]  # Limit to prevent overwhelming analysis
    
    def _extract_classes(self, content: str, language: str) -> List[str]:
        """Extract class names from source code"""
        classes = []
        
        if language == 'python':
            pattern = r'class\s+([a-zA-Z_][a-zA-Z0-9_]*)\s*[\(:]'
            classes = re.findall(pattern, content)
        elif language in ['javascript', 'typescript']:
            pattern = r'class\s+([a-zA-Z_][a-zA-Z0-9_]*)'
            classes = re.findall(pattern, content)
        elif language == 'java':
            pattern = r'(?:public\s+)?class\s+([a-zA-Z_][a-zA-Z0-9_]*)'
            classes = re.findall(pattern, content)
        elif language in ['c', 'cpp']:
            pattern = r'(?:class|struct)\s+([a-zA-Z_][a-zA-Z0-9_]*)'
            classes = re.findall(pattern, content)
        
        return classes
    
    def _extract_imports(self, content: str, language: str) -> List[str]:
        """Extract import statements from source code"""
        imports = []
        
        if language == 'python':
            # import statements
            pattern = r'(?:from\s+([a-zA-Z_][a-zA-Z0-9_.]*)\s+import|import\s+([a-zA-Z_][a-zA-Z0-9_.]*))'
            matches = re.findall(pattern, content)
            imports = [m[0] or m[1] for m in matches if m[0] or m[1]]
        elif language in ['javascript', 'typescript']:
            # import statements
            pattern = r'import\s+.*?from\s+[\'"]([^\'"]+)[\'"]'
            imports = re.findall(pattern, content)
        elif language == 'java':
            pattern = r'import\s+([a-zA-Z_][a-zA-Z0-9_.]*);'
            imports = re.findall(pattern, content)
        elif language in ['c', 'cpp']:
            pattern = r'#include\s+[<"]([^>"]+)[>"]'
            imports = re.findall(pattern, content)
        
        return imports[:20]  # Limit to prevent overwhelming analysis
    
    async def search_stackoverflow(self, issue: Issue, max_results: int = 5) -> List[ExternalSource]:
        """Search StackOverflow for related solutions"""
        
        try:
            # Create search query from issue
            query_terms = []
            
            # Add key terms from title and error message
            if issue.error_message:
                # Extract the main error type
                error_match = re.search(r'(\w+(?:Error|Exception))', issue.error_message)
                if error_match:
                    query_terms.append(error_match.group(1))
            
            # Add language/technology tags
            tech_tags = issue.tags.intersection({
                'python', 'javascript', 'java', 'cpp', 'c', 'typescript', 
                'react', 'nodejs', 'django', 'flask', 'spring'
            })
            query_terms.extend(tech_tags)
            
            # Add key terms from title
            title_terms = re.findall(r'\b[a-zA-Z_][a-zA-Z0-9_]*\b', issue.title.lower())
            query_terms.extend(title_terms[:3])  # Top 3 terms
            
            query = ' '.join(query_terms[:5])  # Limit query length
            
            if not query.strip():
                query = issue.title[:50]  # Fallback to truncated title
            
            # Search StackOverflow API
            url = "https://api.stackexchange.com/2.3/search"
            params = {
                'order': 'desc',
                'sort': 'relevance',
                'q': query,
                'site': 'stackoverflow',
                'pagesize': max_results,
                'filter': 'withbody'
            }
            
            async with aiohttp.ClientSession() as session:
                async with session.get(url, params=params) as response:
                    if response.status == 200:
                        data = await response.json()
                        return await self._process_stackoverflow_results(data.get('items', []))
                    else:
                        print(f"StackOverflow API error: {response.status}")
                        return []
                        
        except Exception as e:
            print(f"Error searching StackOverflow: {e}")
            return []
    
    async def _process_stackoverflow_results(self, items: List[Dict]) -> List[ExternalSource]:
        """Process StackOverflow API results"""
        sources = []
        
        for item in items:
            # Calculate relevance score based on votes and views
            score = min(1.0, (item.get('score', 0) * 0.1 + 
                            item.get('view_count', 0) * 0.00001))
            
            # Extract tags
            tags = set(item.get('tags', []))
            
            source = ExternalSource(
                source_type="stackoverflow",
                title=item.get('title', ''),
                url=item.get('link', ''),
                content=self._clean_html_content(item.get('body', '')),
                relevance_score=score,
                tags=tags
            )
            sources.append(source)
        
        return sources
    
    def _clean_html_content(self, html_content: str) -> str:
        """Clean HTML content and extract text"""
        try:
            soup = BeautifulSoup(html_content, 'html.parser')
            # Remove script and style elements
            for script in soup(["script", "style"]):
                script.decompose()
            # Get text content
            text = soup.get_text()
            # Clean up whitespace
            lines = (line.strip() for line in text.splitlines())
            chunks = (phrase.strip() for line in lines for phrase in line.split("  "))
            text = ' '.join(chunk for chunk in chunks if chunk)
            return text[:2000]  # Limit length
        except Exception:
            return html_content[:2000]  # Fallback
    
    async def search_github_issues(self, issue: Issue, max_results: int = 3) -> List[ExternalSource]:
        """Search GitHub for similar issues (requires GitHub token for API access)"""
        
        # Note: This would require GitHub API token for production use
        # For now, return empty list as placeholder
        github_token = os.getenv('GITHUB_TOKEN')
        if not github_token:
            return []
        
        try:
            # Create search query
            query_terms = [issue.title[:30]]  # Truncated title
            if issue.error_message:
                query_terms.append(issue.error_message[:30])
            
            query = ' '.join(query_terms)
            
            headers = {
                'Authorization': f'token {github_token}',
                'Accept': 'application/vnd.github.v3+json'
            }
            
            url = f"https://api.github.com/search/issues"
            params = {
                'q': f'{query} is:issue',
                'sort': 'relevance',
                'per_page': max_results
            }
            
            async with aiohttp.ClientSession() as session:
                async with session.get(url, params=params, headers=headers) as response:
                    if response.status == 200:
                        data = await response.json()
                        return await self._process_github_results(data.get('items', []))
                    else:
                        print(f"GitHub API error: {response.status}")
                        return []
                        
        except Exception as e:
            print(f"Error searching GitHub: {e}")
            return []
    
    async def _process_github_results(self, items: List[Dict]) -> List[ExternalSource]:
        """Process GitHub API results"""
        sources = []
        
        for item in items:
            # Calculate relevance score
            score = min(1.0, (item.get('score', 0) * 0.01))
            
            source = ExternalSource(
                source_type="github",
                title=item.get('title', ''),
                url=item.get('html_url', ''),
                content=item.get('body', '')[:2000],  # Limit content
                relevance_score=score,
                tags=set()  # GitHub issues don't have tags in the same format
            )
            sources.append(source)
        
        return sources
    
    async def collect_all_data(
        self, 
        issue: Issue, 
        codebase_path: str,
        include_external: bool = True,
        max_files: int = 20
    ) -> Dict[str, Any]:
        """Collect all relevant data for debugging"""
        
        print(f"Collecting data for issue: {issue.title}")
        
        # Collect source code
        print("Collecting source code files...")
        source_files = await self.collect_source_code(issue, codebase_path, max_files)
        
        external_sources = []
        if include_external:
            # Collect external sources in parallel
            print("Searching external sources...")
            tasks = [
                self.search_stackoverflow(issue),
                self.search_github_issues(issue)
            ]
            
            results = await asyncio.gather(*tasks, return_exceptions=True)
            
            for result in results:
                if isinstance(result, list):
                    external_sources.extend(result)
                elif isinstance(result, Exception):
                    print(f"Warning: External search failed: {result}")
        
        return {
            'source_files': source_files,
            'external_sources': external_sources,
            'collection_summary': {
                'total_files': len(source_files),
                'total_external_sources': len(external_sources),
                'languages_found': list(set(f.language for f in source_files)),
                'external_source_types': list(set(s.source_type for s in external_sources))
            }
        }