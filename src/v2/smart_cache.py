"""
Smart Caching System V2.0 - Reduces API costs through intelligent caching
"""
import hashlib
import json
import pickle
import sqlite3
import time
from pathlib import Path
from typing import Dict, List, Any, Optional, Tuple, Union
from dataclasses import dataclass, asdict
from datetime import datetime, timedelta
from enum import Enum

import sys
sys.path.append(str(Path(__file__).parent.parent))

from core.data_structures import Issue, SourceFile, ExternalSource
from v2.triage import ComplexityLevel


class CacheType(Enum):
    """Types of cacheable data"""
    FILE_ANALYSIS = "file_analysis"
    HYPOTHESIS = "hypothesis"
    EXTERNAL_SOURCE = "external_source"
    MODEL_RESPONSE = "model_response"
    TRIAGE_RESULT = "triage_result"
    PATTERN_MATCH = "pattern_match"
    HYPOTHESIS_SCORE = "hypothesis_score"


@dataclass
class CacheEntry:
    """Cached data entry"""
    key: str
    cache_type: CacheType
    data: Any
    created_at: datetime
    last_accessed: datetime
    access_count: int
    expires_at: Optional[datetime] = None
    cost_saved: float = 0.0
    metadata: Dict[str, Any] = None


class SmartCache:
    """Intelligent caching system for debugging data and API responses"""
    
    def __init__(self, cache_dir: str = "./cache", max_size_mb: int = 500):
        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        
        self.db_path = self.cache_dir / "cache.db"
        self.max_size_bytes = max_size_mb * 1024 * 1024
        
        # Cache configuration
        self.default_ttl = {
            CacheType.FILE_ANALYSIS: timedelta(hours=24),
            CacheType.HYPOTHESIS: timedelta(hours=12),
            CacheType.EXTERNAL_SOURCE: timedelta(hours=48),
            CacheType.MODEL_RESPONSE: timedelta(hours=6),
            CacheType.TRIAGE_RESULT: timedelta(hours=24),
            CacheType.PATTERN_MATCH: timedelta(days=7),
            CacheType.HYPOTHESIS_SCORE: timedelta(hours=12)
        }
        
        # Statistics tracking
        self.stats = {
            "hits": 0,
            "misses": 0,
            "cost_saved": 0.0,
            "api_calls_avoided": 0
        }
        
        self._init_database()
    
    def _init_database(self):
        """Initialize cache database"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            
            cursor.execute("""
            CREATE TABLE IF NOT EXISTS cache_entries (
                key TEXT PRIMARY KEY,
                cache_type TEXT NOT NULL,
                data BLOB NOT NULL,
                created_at TEXT NOT NULL,
                last_accessed TEXT NOT NULL,
                access_count INTEGER DEFAULT 1,
                expires_at TEXT,
                cost_saved REAL DEFAULT 0.0,
                metadata TEXT,
                size_bytes INTEGER DEFAULT 0
            )
            """)
            
            cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_cache_type ON cache_entries(cache_type)
            """)
            
            cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_expires_at ON cache_entries(expires_at)
            """)
            
            conn.commit()
    
    def _generate_key(self, cache_type: CacheType, identifier: Union[str, Dict, Any]) -> str:
        """Generate a unique cache key"""
        if isinstance(identifier, dict):
            # Sort dict for consistent hashing
            identifier_str = json.dumps(identifier, sort_keys=True)
        elif hasattr(identifier, '__dict__'):
            # Convert objects to dict
            identifier_str = json.dumps(asdict(identifier) if hasattr(identifier, '__dataclass_fields__') else identifier.__dict__, sort_keys=True)
        else:
            identifier_str = str(identifier)
        
        # Create hash
        key_string = f"{cache_type.value}:{identifier_str}"
        return hashlib.sha256(key_string.encode()).hexdigest()[:32]
    
    def get(self, cache_type: CacheType, identifier: Union[str, Dict, Any]) -> Optional[Any]:
        """Retrieve data from cache"""
        key = self._generate_key(cache_type, identifier)
        
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            
            cursor.execute("""
            SELECT data, expires_at, access_count
            FROM cache_entries 
            WHERE key = ?
            """, (key,))
            
            result = cursor.fetchone()
            
            if not result:
                self.stats["misses"] += 1
                return None
            
            data_blob, expires_at, access_count = result
            
            # Check if expired
            if expires_at:
                expires_dt = datetime.fromisoformat(expires_at)
                if datetime.now() > expires_dt:
                    self._delete_entry(key)
                    self.stats["misses"] += 1
                    return None
            
            # Update access statistics
            cursor.execute("""
            UPDATE cache_entries 
            SET last_accessed = ?, access_count = ?
            WHERE key = ?
            """, (datetime.now().isoformat(), access_count + 1, key))
            
            conn.commit()
        
        # Deserialize data
        try:
            data = pickle.loads(data_blob)
            self.stats["hits"] += 1
            return data
        except Exception as e:
            print(f"Warning: Failed to deserialize cache entry {key}: {e}")
            self._delete_entry(key)
            self.stats["misses"] += 1
            return None
    
    def set(
        self, 
        cache_type: CacheType, 
        identifier: Union[str, Dict, Any], 
        data: Any,
        cost_saved: float = 0.0,
        custom_ttl: Optional[timedelta] = None,
        metadata: Optional[Dict[str, Any]] = None
    ) -> bool:
        """Store data in cache"""
        key = self._generate_key(cache_type, identifier)
        
        try:
            # Serialize data
            data_blob = pickle.dumps(data)
            size_bytes = len(data_blob)
            
            # Calculate expiration
            ttl = custom_ttl or self.default_ttl.get(cache_type, timedelta(hours=12))
            expires_at = datetime.now() + ttl
            
            # Check if we need to make space
            if not self._ensure_space(size_bytes):
                print(f"Warning: Could not make space for cache entry {key}")
                return False
            
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                
                # Insert or update entry
                cursor.execute("""
                INSERT OR REPLACE INTO cache_entries (
                    key, cache_type, data, created_at, last_accessed, 
                    access_count, expires_at, cost_saved, metadata, size_bytes
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    key, cache_type.value, data_blob, 
                    datetime.now().isoformat(), datetime.now().isoformat(),
                    1, expires_at.isoformat(), cost_saved,
                    json.dumps(metadata) if metadata else None, size_bytes
                ))
                
                conn.commit()
            
            # Update statistics
            if cost_saved > 0:
                self.stats["cost_saved"] += cost_saved
                self.stats["api_calls_avoided"] += 1
            
            return True
            
        except Exception as e:
            print(f"Warning: Failed to cache entry {key}: {e}")
            return False
    
    def _ensure_space(self, required_bytes: int) -> bool:
        """Ensure cache has enough space"""
        current_size = self._get_cache_size()
        
        if current_size + required_bytes <= self.max_size_bytes:
            return True
        
        # Need to free space - use LRU eviction
        bytes_to_free = (current_size + required_bytes) - self.max_size_bytes
        
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            
            # Get entries ordered by last access (LRU)
            cursor.execute("""
            SELECT key, size_bytes 
            FROM cache_entries 
            ORDER BY last_accessed ASC
            """)
            
            bytes_freed = 0
            for key, size_bytes in cursor.fetchall():
                self._delete_entry(key)
                bytes_freed += size_bytes
                
                if bytes_freed >= bytes_to_free:
                    break
        
        return bytes_freed >= bytes_to_free
    
    def _get_cache_size(self) -> int:
        """Get current cache size in bytes"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT COALESCE(SUM(size_bytes), 0) FROM cache_entries")
            return cursor.fetchone()[0]
    
    def _delete_entry(self, key: str):
        """Delete a cache entry"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM cache_entries WHERE key = ?", (key,))
            conn.commit()
    
    def cleanup_expired(self) -> int:
        """Remove expired entries"""
        now = datetime.now().isoformat()
        
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            
            cursor.execute("""
            SELECT COUNT(*) FROM cache_entries 
            WHERE expires_at IS NOT NULL AND expires_at < ?
            """, (now,))
            
            expired_count = cursor.fetchone()[0]
            
            cursor.execute("""
            DELETE FROM cache_entries 
            WHERE expires_at IS NOT NULL AND expires_at < ?
            """, (now,))
            
            conn.commit()
        
        return expired_count
    
    def get_stats(self) -> Dict[str, Any]:
        """Get cache statistics"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            
            cursor.execute("SELECT COUNT(*), COALESCE(SUM(size_bytes), 0) FROM cache_entries")
            entry_count, total_size = cursor.fetchone()
            
            cursor.execute("SELECT cache_type, COUNT(*) FROM cache_entries GROUP BY cache_type")
            type_breakdown = dict(cursor.fetchall())
            
            cursor.execute("SELECT COALESCE(SUM(cost_saved), 0) FROM cache_entries")
            total_cost_saved = cursor.fetchone()[0]
        
        hit_rate = self.stats["hits"] / max(self.stats["hits"] + self.stats["misses"], 1)
        
        return {
            "entries": entry_count,
            "size_bytes": total_size,
            "size_mb": total_size / (1024 * 1024),
            "max_size_mb": self.max_size_bytes / (1024 * 1024),
            "type_breakdown": type_breakdown,
            "hits": self.stats["hits"],
            "misses": self.stats["misses"],
            "hit_rate": hit_rate,
            "cost_saved": self.stats["cost_saved"],
            "total_cost_saved": total_cost_saved,
            "api_calls_avoided": self.stats["api_calls_avoided"]
        }
    
    def clear_type(self, cache_type: CacheType) -> int:
        """Clear all entries of a specific type"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            
            cursor.execute("SELECT COUNT(*) FROM cache_entries WHERE cache_type = ?", (cache_type.value,))
            count = cursor.fetchone()[0]
            
            cursor.execute("DELETE FROM cache_entries WHERE cache_type = ?", (cache_type.value,))
            conn.commit()
        
        return count
    
    def clear_all(self) -> int:
        """Clear all cache entries"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            
            cursor.execute("SELECT COUNT(*) FROM cache_entries")
            count = cursor.fetchone()[0]
            
            cursor.execute("DELETE FROM cache_entries")
            conn.commit()
        
        # Reset statistics
        self.stats = {
            "hits": 0,
            "misses": 0,
            "cost_saved": 0.0,
            "api_calls_avoided": 0
        }
        
        return count


class CacheableDataProcessor:
    """Utility class for processing data with caching"""
    
    def __init__(self, cache: SmartCache):
        self.cache = cache
    
    def get_or_compute_file_analysis(
        self, 
        file_path: str, 
        file_hash: str,
        compute_func,
        cost_estimate: float = 0.5
    ) -> Any:
        """Get file analysis from cache or compute it"""
        cache_key = {
            "file_path": file_path,
            "file_hash": file_hash,
            "analysis_type": "standard"
        }
        
        # Try cache first
        result = self.cache.get(CacheType.FILE_ANALYSIS, cache_key)
        
        if result is not None:
            return result
        
        # Compute and cache
        result = compute_func()
        
        if result:
            self.cache.set(
                CacheType.FILE_ANALYSIS, 
                cache_key, 
                result, 
                cost_saved=cost_estimate,
                metadata={"file_path": file_path}
            )
        
        return result
    
    def get_or_compute_external_sources(
        self,
        query: str,
        source_type: str,
        compute_func,
        cost_estimate: float = 1.0
    ) -> List[ExternalSource]:
        """Get external sources from cache or fetch them"""
        cache_key = {
            "query": query,
            "source_type": source_type,
            "timestamp": datetime.now().strftime("%Y-%m-%d")  # Daily cache
        }
        
        result = self.cache.get(CacheType.EXTERNAL_SOURCE, cache_key)
        
        if result is not None:
            return result
        
        result = compute_func()
        
        if result:
            self.cache.set(
                CacheType.EXTERNAL_SOURCE,
                cache_key,
                result,
                cost_saved=cost_estimate,
                custom_ttl=timedelta(days=1),  # External sources change daily
                metadata={"query": query, "source_type": source_type}
            )
        
        return result or []
    
    def get_or_compute_hypothesis(
        self,
        issue_signature: str,
        strategy: str,
        context_hash: str,
        compute_func,
        cost_estimate: float = 2.0
    ) -> Any:
        """Get hypothesis from cache or generate it"""
        cache_key = {
            "issue_signature": issue_signature,
            "strategy": strategy,
            "context_hash": context_hash
        }
        
        result = self.cache.get(CacheType.HYPOTHESIS, cache_key)
        
        if result is not None:
            return result
        
        result = compute_func()
        
        if result:
            self.cache.set(
                CacheType.HYPOTHESIS,
                cache_key,
                result,
                cost_saved=cost_estimate,
                metadata={"strategy": strategy}
            )
        
        return result
    
    def get_or_compute_model_response(
        self,
        prompt_hash: str,
        model_name: str,
        system_prompt_hash: str,
        compute_func,
        cost_estimate: float = 1.5
    ) -> Any:
        """Get model response from cache or generate it"""
        cache_key = {
            "prompt_hash": prompt_hash,
            "model_name": model_name,
            "system_prompt_hash": system_prompt_hash,
            "version": "v1"  # For cache invalidation when prompt logic changes
        }
        
        result = self.cache.get(CacheType.MODEL_RESPONSE, cache_key)
        
        if result is not None:
            return result
        
        result = compute_func()
        
        if result:
            self.cache.set(
                CacheType.MODEL_RESPONSE,
                cache_key,
                result,
                cost_saved=cost_estimate,
                custom_ttl=timedelta(hours=12),  # Model responses cache shorter
                metadata={"model_name": model_name}
            )
        
        return result
    
    def get_or_compute_triage(
        self,
        issue: Issue,
        compute_func,
        cost_estimate: float = 0.1
    ) -> Any:
        """Get triage result from cache or compute it"""
        # Create a signature based on issue content
        issue_signature = hashlib.sha256(
            f"{issue.title}:{issue.description}:{issue.error_message or ''}".encode()
        ).hexdigest()[:16]
        
        cache_key = {
            "issue_signature": issue_signature,
            "issue_type": issue.issue_type.value,
            "triage_version": "v2.0"
        }
        
        result = self.cache.get(CacheType.TRIAGE_RESULT, cache_key)
        
        if result is not None:
            return result
        
        result = compute_func()
        
        if result:
            self.cache.set(
                CacheType.TRIAGE_RESULT,
                cache_key,
                result,
                cost_saved=cost_estimate,
                custom_ttl=timedelta(days=1),  # Triage results stable for a day
                metadata={"issue_type": issue.issue_type.value}
            )
        
        return result


def create_hash(content: Union[str, Dict, Any]) -> str:
    """Create a hash for cacheable content"""
    if isinstance(content, dict):
        content_str = json.dumps(content, sort_keys=True)
    elif hasattr(content, '__dict__'):
        content_str = json.dumps(content.__dict__, sort_keys=True, default=str)
    else:
        content_str = str(content)
    
    return hashlib.sha256(content_str.encode()).hexdigest()[:16]


def create_file_hash(file_path: str) -> Optional[str]:
    """Create a hash for file content to detect changes"""
    try:
        path = Path(file_path)
        if not path.exists():
            return None
        
        # Use file size + modification time + first/last 100 chars for speed
        stat = path.stat()
        content_sample = ""
        
        try:
            with open(path, 'r', encoding='utf-8', errors='ignore') as f:
                content = f.read()
                content_sample = content[:100] + content[-100:] if len(content) > 200 else content
        except:
            pass
        
        hash_content = f"{stat.st_size}:{stat.st_mtime}:{content_sample}"
        return hashlib.sha256(hash_content.encode()).hexdigest()[:16]
        
    except Exception:
        return None