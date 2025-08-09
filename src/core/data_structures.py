"""
Core data structures for the debugging system
"""
from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional, Set
from enum import Enum
import json
from datetime import datetime


class IssueType(Enum):
    BUG_REPORT = "bug_report"
    ERROR_LOG = "error_log"
    GITHUB_ISSUE = "github_issue"
    STACK_TRACE = "stack_trace"
    BUILD_FAILURE = "build_failure"


class Priority(Enum):
    LOW = 1
    MEDIUM = 2
    HIGH = 3
    CRITICAL = 4


class HypothesisStatus(Enum):
    PENDING = "pending"
    ACTIVE = "active" 
    VALIDATED = "validated"
    REJECTED = "rejected"
    WINNER = "winner"


@dataclass
class Issue:
    """Represents a software issue to be debugged"""
    title: str
    description: str
    issue_type: IssueType
    priority: Priority = Priority.MEDIUM
    stack_trace: Optional[str] = None
    error_message: Optional[str] = None
    environment: Optional[Dict[str, Any]] = None
    steps_to_reproduce: Optional[List[str]] = None
    expected_behavior: Optional[str] = None
    actual_behavior: Optional[str] = None
    tags: Set[str] = field(default_factory=set)
    metadata: Dict[str, Any] = field(default_factory=dict)
    created_at: datetime = field(default_factory=datetime.now)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization"""
        return {
            "title": self.title,
            "description": self.description,
            "issue_type": self.issue_type.value,
            "priority": self.priority.value,
            "stack_trace": self.stack_trace,
            "error_message": self.error_message,
            "environment": self.environment,
            "steps_to_reproduce": self.steps_to_reproduce,
            "expected_behavior": self.expected_behavior,
            "actual_behavior": self.actual_behavior,
            "tags": list(self.tags),
            "metadata": self.metadata,
            "created_at": self.created_at.isoformat()
        }


@dataclass
class SourceFile:
    """Represents a source code file"""
    file_path: str
    content: str
    language: str
    size: int
    last_modified: Optional[datetime] = None
    relevant_functions: List[str] = field(default_factory=list)
    imports: List[str] = field(default_factory=list)
    classes: List[str] = field(default_factory=list)
    
    def get_snippet(self, start_line: int, end_line: int) -> str:
        """Get a snippet of the file"""
        lines = self.content.split('\n')
        return '\n'.join(lines[start_line-1:end_line])


@dataclass
class ExternalSource:
    """Represents external information source"""
    source_type: str  # "stackoverflow", "github", "documentation"
    title: str
    url: str
    content: str
    relevance_score: float = 0.0
    tags: Set[str] = field(default_factory=set)


@dataclass
class DebuggingPlan:
    """Represents a systematic debugging plan"""
    issue_id: str
    steps: List[str]
    investigation_areas: List[str]
    required_information: List[str]
    estimated_effort: str
    confidence: float = 0.0
    created_at: datetime = field(default_factory=datetime.now)


@dataclass
class Hypothesis:
    """Represents a debugging hypothesis"""
    id: str
    title: str
    description: str
    root_cause: str
    proposed_solution: str
    confidence: float
    status: HypothesisStatus = HypothesisStatus.PENDING
    evidence: List[str] = field(default_factory=list)
    supporting_files: List[str] = field(default_factory=list)
    test_plan: List[str] = field(default_factory=list)
    created_by: str = "system"
    created_at: datetime = field(default_factory=datetime.now)
    tournament_score: float = 0.0
    debate_history: List[Dict[str, Any]] = field(default_factory=list)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization"""
        return {
            "id": self.id,
            "title": self.title,
            "description": self.description,
            "root_cause": self.root_cause,
            "proposed_solution": self.proposed_solution,
            "confidence": self.confidence,
            "status": self.status.value,
            "evidence": self.evidence,
            "supporting_files": self.supporting_files,
            "test_plan": self.test_plan,
            "created_by": self.created_by,
            "created_at": self.created_at.isoformat(),
            "tournament_score": self.tournament_score,
            "debate_history": self.debate_history
        }


@dataclass
class CodeFix:
    """Represents a generated code fix"""
    id: str
    hypothesis_id: str
    file_path: str
    language: str
    original_code: str
    fixed_code: str
    changes: List[Dict[str, Any]] = field(default_factory=list)  # List of specific changes made
    explanation: str = ""  # Detailed explanation of the fix
    confidence: float = 0.0
    test_suggestions: List[str] = field(default_factory=list)
    rollback_instructions: List[str] = field(default_factory=list)
    created_at: datetime = field(default_factory=datetime.now)
    
    def apply_fix(self) -> str:
        """Apply the fix and return the complete fixed file content"""
        return self.fixed_code


@dataclass
class DebugSession:
    """Represents a complete debugging session"""
    session_id: str
    issue: Issue
    plan: Optional[DebuggingPlan] = None
    source_files: List[SourceFile] = field(default_factory=list)
    external_sources: List[ExternalSource] = field(default_factory=list)
    hypotheses: List[Hypothesis] = field(default_factory=list)
    winning_hypothesis: Optional[Hypothesis] = None
    generated_fixes: List[CodeFix] = field(default_factory=list)
    session_log: List[str] = field(default_factory=list)
    created_at: datetime = field(default_factory=datetime.now)
    completed_at: Optional[datetime] = None
    
    def add_log(self, message: str):
        """Add a log message to the session"""
        timestamp = datetime.now().isoformat()
        self.session_log.append(f"[{timestamp}] {message}")
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert session to dictionary for saving"""
        return {
            "session_id": self.session_id,
            "issue": self.issue.to_dict(),
            "plan": self.plan.__dict__ if self.plan else None,
            "source_files": [sf.__dict__ for sf in self.source_files],
            "external_sources": [es.__dict__ for es in self.external_sources],
            "hypotheses": [h.to_dict() for h in self.hypotheses],
            "winning_hypothesis": self.winning_hypothesis.to_dict() if self.winning_hypothesis else None,
            "generated_fixes": [f.__dict__ for f in self.generated_fixes],
            "session_log": self.session_log,
            "created_at": self.created_at.isoformat(),
            "completed_at": self.completed_at.isoformat() if self.completed_at else None
        }