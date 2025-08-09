"""
Session Storage - Robust storage structure for debugging sessions and hypotheses
"""
import json
import sqlite3
import pickle
from pathlib import Path
from typing import List, Dict, Any, Optional, Union
from datetime import datetime, timedelta
import uuid

from ..core.data_structures import (
    DebugSession, Issue, Hypothesis, SourceFile, ExternalSource, 
    DebuggingPlan, CodeFix, HypothesisStatus
)


class SessionStorage:
    """Robust storage system for debugging sessions"""
    
    def __init__(self, storage_dir: str = "./results"):
        self.storage_dir = Path(storage_dir)
        self.storage_dir.mkdir(parents=True, exist_ok=True)
        
        # Initialize database
        self.db_path = self.storage_dir / "sessions.db"
        self._init_database()
    
    def _init_database(self):
        """Initialize SQLite database with required tables"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            
            # Sessions table
            cursor.execute("""
            CREATE TABLE IF NOT EXISTS sessions (
                session_id TEXT PRIMARY KEY,
                issue_data TEXT NOT NULL,
                plan_data TEXT,
                created_at TEXT NOT NULL,
                completed_at TEXT,
                status TEXT DEFAULT 'active',
                metadata TEXT
            )
            """)
            
            # Hypotheses table
            cursor.execute("""
            CREATE TABLE IF NOT EXISTS hypotheses (
                id TEXT PRIMARY KEY,
                session_id TEXT NOT NULL,
                title TEXT NOT NULL,
                description TEXT NOT NULL,
                root_cause TEXT NOT NULL,
                proposed_solution TEXT NOT NULL,
                confidence REAL NOT NULL,
                status TEXT NOT NULL,
                created_by TEXT NOT NULL,
                created_at TEXT NOT NULL,
                tournament_score REAL DEFAULT 0.0,
                data TEXT NOT NULL,
                FOREIGN KEY (session_id) REFERENCES sessions (session_id)
            )
            """)
            
            # Source files table
            cursor.execute("""
            CREATE TABLE IF NOT EXISTS source_files (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT NOT NULL,
                file_path TEXT NOT NULL,
                language TEXT NOT NULL,
                size INTEGER NOT NULL,
                relevance_score REAL,
                data TEXT NOT NULL,
                FOREIGN KEY (session_id) REFERENCES sessions (session_id)
            )
            """)
            
            # External sources table
            cursor.execute("""
            CREATE TABLE IF NOT EXISTS external_sources (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT NOT NULL,
                source_type TEXT NOT NULL,
                title TEXT NOT NULL,
                url TEXT NOT NULL,
                relevance_score REAL NOT NULL,
                data TEXT NOT NULL,
                FOREIGN KEY (session_id) REFERENCES sessions (session_id)
            )
            """)
            
            # Code fixes table
            cursor.execute("""
            CREATE TABLE IF NOT EXISTS code_fixes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT NOT NULL,
                hypothesis_id TEXT NOT NULL,
                file_path TEXT NOT NULL,
                confidence REAL NOT NULL,
                data TEXT NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY (session_id) REFERENCES sessions (session_id),
                FOREIGN KEY (hypothesis_id) REFERENCES hypotheses (id)
            )
            """)
            
            # Tournament results table
            cursor.execute("""
            CREATE TABLE IF NOT EXISTS tournament_results (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT NOT NULL,
                hypothesis1_id TEXT NOT NULL,
                hypothesis2_id TEXT NOT NULL,
                winner_id TEXT NOT NULL,
                debate_data TEXT,
                created_at TEXT NOT NULL,
                FOREIGN KEY (session_id) REFERENCES sessions (session_id)
            )
            """)
            
            conn.commit()
    
    def create_session(self, issue: Issue, session_id: Optional[str] = None) -> str:
        """Create a new debugging session"""
        if not session_id:
            session_id = str(uuid.uuid4())
        
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            
            cursor.execute("""
            INSERT INTO sessions (session_id, issue_data, created_at, status)
            VALUES (?, ?, ?, ?)
            """, (
                session_id,
                json.dumps(issue.to_dict()),
                datetime.now().isoformat(),
                'active'
            ))
            
            conn.commit()
        
        return session_id
    
    def save_session(self, session: DebugSession) -> None:
        """Save a complete debugging session"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            
            # Update session record
            cursor.execute("""
            UPDATE sessions 
            SET issue_data = ?, plan_data = ?, completed_at = ?, status = ?, metadata = ?
            WHERE session_id = ?
            """, (
                json.dumps(session.issue.to_dict()),
                json.dumps(session.plan.__dict__) if session.plan else None,
                session.completed_at.isoformat() if session.completed_at else None,
                'completed' if session.completed_at else 'active',
                json.dumps({
                    'session_log': session.session_log,
                    'winning_hypothesis_id': session.winning_hypothesis.id if session.winning_hypothesis else None
                }),
                session.session_id
            ))
            
            conn.commit()
        
        # Save associated data
        self._save_hypotheses(session.session_id, session.hypotheses)
        self._save_source_files(session.session_id, session.source_files)
        self._save_external_sources(session.session_id, session.external_sources)
        self._save_code_fixes(session.session_id, session.generated_fixes)
    
    def _save_hypotheses(self, session_id: str, hypotheses: List[Hypothesis]) -> None:
        """Save hypotheses for a session"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            
            # Clear existing hypotheses for this session
            cursor.execute("DELETE FROM hypotheses WHERE session_id = ?", (session_id,))
            
            for h in hypotheses:
                cursor.execute("""
                INSERT INTO hypotheses (
                    id, session_id, title, description, root_cause, 
                    proposed_solution, confidence, status, created_by, 
                    created_at, tournament_score, data
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    h.id, session_id, h.title, h.description, h.root_cause,
                    h.proposed_solution, h.confidence, h.status.value, 
                    h.created_by, h.created_at.isoformat(), h.tournament_score,
                    json.dumps(h.to_dict())
                ))
            
            conn.commit()
    
    def _save_source_files(self, session_id: str, source_files: List[SourceFile]) -> None:
        """Save source files for a session"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            
            # Clear existing source files for this session
            cursor.execute("DELETE FROM source_files WHERE session_id = ?", (session_id,))
            
            for sf in source_files:
                cursor.execute("""
                INSERT INTO source_files (
                    session_id, file_path, language, size, relevance_score, data
                ) VALUES (?, ?, ?, ?, ?, ?)
                """, (
                    session_id, sf.file_path, sf.language, sf.size,
                    getattr(sf, 'relevance_score', 0.0),
                    json.dumps(sf.__dict__)
                ))
            
            conn.commit()
    
    def _save_external_sources(self, session_id: str, external_sources: List[ExternalSource]) -> None:
        """Save external sources for a session"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            
            # Clear existing external sources for this session
            cursor.execute("DELETE FROM external_sources WHERE session_id = ?", (session_id,))
            
            for es in external_sources:
                cursor.execute("""
                INSERT INTO external_sources (
                    session_id, source_type, title, url, relevance_score, data
                ) VALUES (?, ?, ?, ?, ?, ?)
                """, (
                    session_id, es.source_type, es.title, es.url, 
                    es.relevance_score, json.dumps(es.__dict__)
                ))
            
            conn.commit()
    
    def _save_code_fixes(self, session_id: str, code_fixes: List[CodeFix]) -> None:
        """Save code fixes for a session"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            
            # Clear existing code fixes for this session
            cursor.execute("DELETE FROM code_fixes WHERE session_id = ?", (session_id,))
            
            for cf in code_fixes:
                cursor.execute("""
                INSERT INTO code_fixes (
                    session_id, hypothesis_id, file_path, confidence, data, created_at
                ) VALUES (?, ?, ?, ?, ?, ?)
                """, (
                    session_id, cf.hypothesis_id, cf.file_path, cf.confidence,
                    json.dumps(cf.__dict__), datetime.now().isoformat()
                ))
            
            conn.commit()
    
    def load_session(self, session_id: str) -> Optional[DebugSession]:
        """Load a complete debugging session"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            
            # Load main session data
            cursor.execute("""
            SELECT issue_data, plan_data, created_at, completed_at, status, metadata
            FROM sessions WHERE session_id = ?
            """, (session_id,))
            
            row = cursor.fetchone()
            if not row:
                return None
            
            issue_data, plan_data, created_at, completed_at, status, metadata_str = row
            
            # Reconstruct Issue
            issue_dict = json.loads(issue_data)
            issue = Issue(**issue_dict)
            
            # Reconstruct DebuggingPlan
            plan = None
            if plan_data:
                plan_dict = json.loads(plan_data)
                plan = DebuggingPlan(**plan_dict)
            
            # Parse metadata
            metadata = json.loads(metadata_str) if metadata_str else {}
            
            # Create session
            session = DebugSession(
                session_id=session_id,
                issue=issue,
                plan=plan,
                created_at=datetime.fromisoformat(created_at),
                completed_at=datetime.fromisoformat(completed_at) if completed_at else None,
                session_log=metadata.get('session_log', [])
            )
            
        # Load associated data
        session.hypotheses = self._load_hypotheses(session_id)
        session.source_files = self._load_source_files(session_id)
        session.external_sources = self._load_external_sources(session_id)
        session.generated_fixes = self._load_code_fixes(session_id)
        
        # Set winning hypothesis
        winning_id = metadata.get('winning_hypothesis_id')
        if winning_id:
            session.winning_hypothesis = next(
                (h for h in session.hypotheses if h.id == winning_id), None
            )
        
        return session
    
    def _load_hypotheses(self, session_id: str) -> List[Hypothesis]:
        """Load hypotheses for a session"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            
            cursor.execute("""
            SELECT data FROM hypotheses 
            WHERE session_id = ? 
            ORDER BY tournament_score DESC, confidence DESC
            """, (session_id,))
            
            hypotheses = []
            for (data_str,) in cursor.fetchall():
                data = json.loads(data_str)
                hypothesis = Hypothesis(
                    id=data['id'],
                    title=data['title'],
                    description=data['description'],
                    root_cause=data['root_cause'],
                    proposed_solution=data['proposed_solution'],
                    confidence=data['confidence'],
                    status=HypothesisStatus(data['status']),
                    evidence=data.get('evidence', []),
                    supporting_files=data.get('supporting_files', []),
                    test_plan=data.get('test_plan', []),
                    created_by=data['created_by'],
                    created_at=datetime.fromisoformat(data['created_at']),
                    tournament_score=data.get('tournament_score', 0.0),
                    debate_history=data.get('debate_history', [])
                )
                hypotheses.append(hypothesis)
            
            return hypotheses
    
    def _load_source_files(self, session_id: str) -> List[SourceFile]:
        """Load source files for a session"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            
            cursor.execute("""
            SELECT data FROM source_files 
            WHERE session_id = ?
            ORDER BY relevance_score DESC
            """, (session_id,))
            
            source_files = []
            for (data_str,) in cursor.fetchall():
                data = json.loads(data_str)
                source_file = SourceFile(**data)
                source_files.append(source_file)
            
            return source_files
    
    def _load_external_sources(self, session_id: str) -> List[ExternalSource]:
        """Load external sources for a session"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            
            cursor.execute("""
            SELECT data FROM external_sources 
            WHERE session_id = ?
            ORDER BY relevance_score DESC
            """, (session_id,))
            
            external_sources = []
            for (data_str,) in cursor.fetchall():
                data = json.loads(data_str)
                external_source = ExternalSource(**data)
                external_sources.append(external_source)
            
            return external_sources
    
    def _load_code_fixes(self, session_id: str) -> List[CodeFix]:
        """Load code fixes for a session"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            
            cursor.execute("""
            SELECT data FROM code_fixes 
            WHERE session_id = ?
            ORDER BY confidence DESC
            """, (session_id,))
            
            code_fixes = []
            for (data_str,) in cursor.fetchall():
                data = json.loads(data_str)
                code_fix = CodeFix(**data)
                code_fixes.append(code_fix)
            
            return code_fixes
    
    def update_hypothesis_score(self, hypothesis_id: str, score: float) -> None:
        """Update tournament score for a hypothesis"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            
            cursor.execute("""
            UPDATE hypotheses 
            SET tournament_score = ?
            WHERE id = ?
            """, (score, hypothesis_id))
            
            conn.commit()
    
    def update_hypothesis_status(self, hypothesis_id: str, status: HypothesisStatus) -> None:
        """Update status for a hypothesis"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            
            cursor.execute("""
            UPDATE hypotheses 
            SET status = ?
            WHERE id = ?
            """, (status.value, hypothesis_id))
            
            conn.commit()
    
    def save_tournament_result(
        self, 
        session_id: str, 
        hypothesis1_id: str, 
        hypothesis2_id: str, 
        winner_id: str,
        debate_data: Optional[Dict[str, Any]] = None
    ) -> None:
        """Save tournament result"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            
            cursor.execute("""
            INSERT INTO tournament_results (
                session_id, hypothesis1_id, hypothesis2_id, winner_id, 
                debate_data, created_at
            ) VALUES (?, ?, ?, ?, ?, ?)
            """, (
                session_id, hypothesis1_id, hypothesis2_id, winner_id,
                json.dumps(debate_data) if debate_data else None,
                datetime.now().isoformat()
            ))
            
            conn.commit()
    
    def get_tournament_history(self, session_id: str) -> List[Dict[str, Any]]:
        """Get tournament history for a session"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            
            cursor.execute("""
            SELECT hypothesis1_id, hypothesis2_id, winner_id, debate_data, created_at
            FROM tournament_results 
            WHERE session_id = ?
            ORDER BY created_at ASC
            """, (session_id,))
            
            results = []
            for row in cursor.fetchall():
                h1_id, h2_id, winner_id, debate_data_str, created_at = row
                
                result = {
                    'hypothesis1_id': h1_id,
                    'hypothesis2_id': h2_id,
                    'winner_id': winner_id,
                    'created_at': created_at,
                    'debate_data': json.loads(debate_data_str) if debate_data_str else None
                }
                results.append(result)
            
            return results
    
    def list_sessions(self, status: Optional[str] = None, limit: int = 50) -> List[Dict[str, Any]]:
        """List debugging sessions"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            
            query = """
            SELECT s.session_id, s.created_at, s.completed_at, s.status,
                   s.issue_data,
                   COUNT(h.id) as hypothesis_count
            FROM sessions s
            LEFT JOIN hypotheses h ON s.session_id = h.session_id
            """
            
            params = []
            if status:
                query += " WHERE s.status = ?"
                params.append(status)
            
            query += " GROUP BY s.session_id ORDER BY s.created_at DESC LIMIT ?"
            params.append(limit)
            
            cursor.execute(query, params)
            
            sessions = []
            for row in cursor.fetchall():
                session_id, created_at, completed_at, status, issue_data, hyp_count = row
                
                issue_dict = json.loads(issue_data)
                sessions.append({
                    'session_id': session_id,
                    'created_at': created_at,
                    'completed_at': completed_at,
                    'status': status,
                    'issue_title': issue_dict.get('title', 'Unknown'),
                    'issue_type': issue_dict.get('issue_type', 'unknown'),
                    'hypothesis_count': hyp_count
                })
            
            return sessions
    
    def export_session(self, session_id: str, format: str = 'json') -> str:
        """Export session data in specified format"""
        session = self.load_session(session_id)
        if not session:
            raise ValueError(f"Session {session_id} not found")
        
        if format.lower() == 'json':
            return json.dumps(session.to_dict(), indent=2)
        else:
            raise ValueError(f"Unsupported export format: {format}")
    
    def cleanup_old_sessions(self, days_old: int = 30) -> int:
        """Remove sessions older than specified days"""
        cutoff_date = (datetime.now() - timedelta(days=days_old)).isoformat()
        
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            
            # Get sessions to delete
            cursor.execute("""
            SELECT session_id FROM sessions 
            WHERE created_at < ? AND status = 'completed'
            """, (cutoff_date,))
            
            sessions_to_delete = [row[0] for row in cursor.fetchall()]
            
            if not sessions_to_delete:
                return 0
            
            # Delete related data
            for session_id in sessions_to_delete:
                cursor.execute("DELETE FROM hypotheses WHERE session_id = ?", (session_id,))
                cursor.execute("DELETE FROM source_files WHERE session_id = ?", (session_id,))
                cursor.execute("DELETE FROM external_sources WHERE session_id = ?", (session_id,))
                cursor.execute("DELETE FROM code_fixes WHERE session_id = ?", (session_id,))
                cursor.execute("DELETE FROM tournament_results WHERE session_id = ?", (session_id,))
                cursor.execute("DELETE FROM sessions WHERE session_id = ?", (session_id,))
            
            conn.commit()
            
            return len(sessions_to_delete)