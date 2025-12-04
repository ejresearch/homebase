"""
AI-Kit Database Wrapper
Simple SQLite interface for memories, documents, and conversations

Usage:
    from db import Database
    
    db = Database("data.db")
    
    # Memories
    memory = db.memories.create("Remember this fact")
    all_memories = db.memories.list()
    results = db.memories.search("fact")
    
    # Documents
    doc = db.documents.create("My Title", "Content here")
    db.documents.update(doc["id"], content="Updated content")
    
    # Conversations
    conv = db.conversations.create("Chat about AI")
    db.conversations.add_message(conv["id"], "user", "Hello!")
"""

import sqlite3
import json
from pathlib import Path
from datetime import datetime
from typing import Optional
from contextlib import contextmanager


class Database:
    def __init__(self, db_path: str = "data.db"):
        self.db_path = db_path
        self._init_db()
        
        # Sub-interfaces
        self.memories = MemoriesTable(self)
        self.documents = DocumentsTable(self)
        self.conversations = ConversationsTable(self)
        self.settings = SettingsTable(self)
        self.tags = TagsTable(self)

    def _init_db(self):
        """Initialize database with schema"""
        schema_path = Path(__file__).parent / "schema.sql"
        
        if schema_path.exists():
            with open(schema_path) as f:
                schema = f.read()
            with self.connection() as conn:
                conn.executescript(schema)
        else:
            # Inline minimal schema if file not found
            with self.connection() as conn:
                conn.executescript(MINIMAL_SCHEMA)

    @contextmanager
    def connection(self):
        """Context manager for database connections"""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def execute(self, query: str, params: tuple = ()):
        """Execute a query and return results"""
        with self.connection() as conn:
            cursor = conn.execute(query, params)
            return [dict(row) for row in cursor.fetchall()]

    def execute_one(self, query: str, params: tuple = ()):
        """Execute a query and return single result"""
        results = self.execute(query, params)
        return results[0] if results else None

    def insert(self, query: str, params: tuple = ()):
        """Execute an insert and return the new row ID"""
        with self.connection() as conn:
            cursor = conn.execute(query, params)
            return cursor.lastrowid


# =============================================================================
# MEMORIES
# =============================================================================

class MemoriesTable:
    def __init__(self, db: Database):
        self.db = db

    def create(self, content: str, metadata: dict = None) -> dict:
        """Create a new memory"""
        metadata = metadata or {}
        id = self.db.insert(
            "INSERT INTO memories (content, metadata) VALUES (?, ?)",
            (content, json.dumps(metadata))
        )
        return self.get(id)

    def get(self, id: int) -> Optional[dict]:
        """Get a memory by ID"""
        result = self.db.execute_one(
            "SELECT * FROM memories WHERE id = ?", (id,)
        )
        if result:
            result["metadata"] = json.loads(result["metadata"])
        return result

    def list(self, limit: int = 50, offset: int = 0) -> list:
        """List all memories"""
        results = self.db.execute(
            "SELECT * FROM memories ORDER BY created_at DESC LIMIT ? OFFSET ?",
            (limit, offset)
        )
        for r in results:
            r["metadata"] = json.loads(r["metadata"])
        return results

    def update(self, id: int, content: str = None, metadata: dict = None) -> dict:
        """Update a memory"""
        current = self.get(id)
        if not current:
            raise ValueError(f"Memory {id} not found")
        
        content = content if content is not None else current["content"]
        metadata = metadata if metadata is not None else current["metadata"]
        
        self.db.execute(
            "UPDATE memories SET content = ?, metadata = ? WHERE id = ?",
            (content, json.dumps(metadata), id)
        )
        return self.get(id)

    def delete(self, id: int) -> bool:
        """Delete a memory"""
        self.db.execute("DELETE FROM memories WHERE id = ?", (id,))
        return True

    def search(self, query: str, limit: int = 20) -> list:
        """Full-text search memories"""
        results = self.db.execute(
            """
            SELECT m.* FROM memories m
            JOIN memories_fts fts ON m.id = fts.rowid
            WHERE memories_fts MATCH ?
            ORDER BY rank
            LIMIT ?
            """,
            (query, limit)
        )
        for r in results:
            r["metadata"] = json.loads(r["metadata"])
        return results

    def count(self) -> int:
        """Count total memories"""
        result = self.db.execute_one("SELECT COUNT(*) as count FROM memories")
        return result["count"]


# =============================================================================
# DOCUMENTS
# =============================================================================

class DocumentsTable:
    def __init__(self, db: Database):
        self.db = db

    def create(self, title: str = "Untitled", content: str = "") -> dict:
        """Create a new document"""
        word_count = len(content.split()) if content else 0
        id = self.db.insert(
            "INSERT INTO documents (title, content, word_count) VALUES (?, ?, ?)",
            (title, content, word_count)
        )
        return self.get(id)

    def get(self, id: int) -> Optional[dict]:
        """Get a document by ID"""
        return self.db.execute_one(
            "SELECT * FROM documents WHERE id = ?", (id,)
        )

    def list(self, limit: int = 50, offset: int = 0) -> list:
        """List all documents"""
        return self.db.execute(
            "SELECT * FROM documents ORDER BY updated_at DESC LIMIT ? OFFSET ?",
            (limit, offset)
        )

    def update(self, id: int, title: str = None, content: str = None) -> dict:
        """Update a document"""
        current = self.get(id)
        if not current:
            raise ValueError(f"Document {id} not found")
        
        title = title if title is not None else current["title"]
        content = content if content is not None else current["content"]
        word_count = len(content.split()) if content else 0
        
        self.db.execute(
            "UPDATE documents SET title = ?, content = ?, word_count = ? WHERE id = ?",
            (title, content, word_count, id)
        )
        return self.get(id)

    def delete(self, id: int) -> bool:
        """Delete a document"""
        self.db.execute("DELETE FROM documents WHERE id = ?", (id,))
        return True

    def search(self, query: str, limit: int = 20) -> list:
        """Full-text search documents"""
        return self.db.execute(
            """
            SELECT d.* FROM documents d
            JOIN documents_fts fts ON d.id = fts.rowid
            WHERE documents_fts MATCH ?
            ORDER BY rank
            LIMIT ?
            """,
            (query, limit)
        )

    def count(self) -> int:
        """Count total documents"""
        result = self.db.execute_one("SELECT COUNT(*) as count FROM documents")
        return result["count"]


# =============================================================================
# CONVERSATIONS
# =============================================================================

class ConversationsTable:
    def __init__(self, db: Database):
        self.db = db

    def create(
        self,
        title: str = "New Conversation",
        provider: str = "openai",
        model: str = "gpt-4o",
        system_prompt: str = None
    ) -> dict:
        """Create a new conversation"""
        id = self.db.insert(
            """INSERT INTO conversations (title, provider, model, system_prompt) 
               VALUES (?, ?, ?, ?)""",
            (title, provider, model, system_prompt)
        )
        return self.get(id)

    def get(self, id: int) -> Optional[dict]:
        """Get a conversation by ID"""
        return self.db.execute_one(
            "SELECT * FROM conversations WHERE id = ?", (id,)
        )

    def get_with_messages(self, id: int) -> Optional[dict]:
        """Get a conversation with all messages"""
        conv = self.get(id)
        if conv:
            conv["messages"] = self.get_messages(id)
        return conv

    def list(self, limit: int = 50, offset: int = 0) -> list:
        """List all conversations"""
        return self.db.execute(
            "SELECT * FROM conversations ORDER BY updated_at DESC LIMIT ? OFFSET ?",
            (limit, offset)
        )

    def update(
        self,
        id: int,
        title: str = None,
        provider: str = None,
        model: str = None,
        system_prompt: str = None
    ) -> dict:
        """Update a conversation"""
        current = self.get(id)
        if not current:
            raise ValueError(f"Conversation {id} not found")
        
        title = title if title is not None else current["title"]
        provider = provider if provider is not None else current["provider"]
        model = model if model is not None else current["model"]
        system_prompt = system_prompt if system_prompt is not None else current["system_prompt"]
        
        self.db.execute(
            """UPDATE conversations 
               SET title = ?, provider = ?, model = ?, system_prompt = ? 
               WHERE id = ?""",
            (title, provider, model, system_prompt, id)
        )
        return self.get(id)

    def delete(self, id: int) -> bool:
        """Delete a conversation and its messages"""
        self.db.execute("DELETE FROM conversations WHERE id = ?", (id,))
        return True

    def get_messages(self, conversation_id: int) -> list:
        """Get all messages for a conversation"""
        return self.db.execute(
            "SELECT * FROM messages WHERE conversation_id = ? ORDER BY created_at",
            (conversation_id,)
        )

    def add_message(
        self,
        conversation_id: int,
        role: str,
        content: str,
        tokens: int = None
    ) -> dict:
        """Add a message to a conversation"""
        id = self.db.insert(
            """INSERT INTO messages (conversation_id, role, content, tokens) 
               VALUES (?, ?, ?, ?)""",
            (conversation_id, role, content, tokens)
        )
        # Update conversation timestamp
        self.db.execute(
            "UPDATE conversations SET updated_at = CURRENT_TIMESTAMP WHERE id = ?",
            (conversation_id,)
        )
        return self.db.execute_one("SELECT * FROM messages WHERE id = ?", (id,))

    def count(self) -> int:
        """Count total conversations"""
        result = self.db.execute_one("SELECT COUNT(*) as count FROM conversations")
        return result["count"]


# =============================================================================
# SETTINGS
# =============================================================================

class SettingsTable:
    def __init__(self, db: Database):
        self.db = db

    def get(self, key: str, default: str = None) -> Optional[str]:
        """Get a setting value"""
        result = self.db.execute_one(
            "SELECT value FROM settings WHERE key = ?", (key,)
        )
        return result["value"] if result else default

    def set(self, key: str, value: str) -> None:
        """Set a setting value"""
        self.db.execute(
            """INSERT INTO settings (key, value) VALUES (?, ?)
               ON CONFLICT(key) DO UPDATE SET value = ?, updated_at = CURRENT_TIMESTAMP""",
            (key, value, value)
        )

    def all(self) -> dict:
        """Get all settings as a dict"""
        results = self.db.execute("SELECT key, value FROM settings")
        return {r["key"]: r["value"] for r in results}


# =============================================================================
# TAGS
# =============================================================================

class TagsTable:
    def __init__(self, db: Database):
        self.db = db

    def create(self, name: str, color: str = "#71717a") -> dict:
        """Create a new tag"""
        id = self.db.insert(
            "INSERT INTO tags (name, color) VALUES (?, ?)",
            (name, color)
        )
        return self.get(id)

    def get(self, id: int) -> Optional[dict]:
        """Get a tag by ID"""
        return self.db.execute_one("SELECT * FROM tags WHERE id = ?", (id,))

    def get_by_name(self, name: str) -> Optional[dict]:
        """Get a tag by name"""
        return self.db.execute_one("SELECT * FROM tags WHERE name = ?", (name,))

    def list(self) -> list:
        """List all tags"""
        return self.db.execute("SELECT * FROM tags ORDER BY name")

    def delete(self, id: int) -> bool:
        """Delete a tag"""
        self.db.execute("DELETE FROM tags WHERE id = ?", (id,))
        return True


# =============================================================================
# MINIMAL SCHEMA (fallback if schema.sql not found)
# =============================================================================

MINIMAL_SCHEMA = """
CREATE TABLE IF NOT EXISTS memories (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    content TEXT NOT NULL,
    metadata JSON DEFAULT '{}',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS documents (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL DEFAULT 'Untitled',
    content TEXT NOT NULL DEFAULT '',
    word_count INTEGER DEFAULT 0,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS conversations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL DEFAULT 'New Conversation',
    provider TEXT NOT NULL DEFAULT 'openai',
    model TEXT NOT NULL DEFAULT 'gpt-4o',
    system_prompt TEXT,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    conversation_id INTEGER NOT NULL,
    role TEXT NOT NULL,
    content TEXT NOT NULL,
    tokens INTEGER,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (conversation_id) REFERENCES conversations(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
);
"""


# =============================================================================
# SINGLETON INSTANCE
# =============================================================================

_db_instance = None

def get_db(db_path: str = "data.db") -> Database:
    """Get or create database singleton"""
    global _db_instance
    if _db_instance is None:
        _db_instance = Database(db_path)
    return _db_instance
