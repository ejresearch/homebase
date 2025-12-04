"""
AI-Kit Memory Manager
Context window management, summarization, and memory retrieval

Usage:
    from memory import MemoryManager
    
    mm = MemoryManager(db)
    
    # Build context for a conversation
    context = mm.build_context(
        messages=conversation_messages,
        max_tokens=8000,
        include_memories=True
    )
    
    # Auto-summarize if context too long
    summarized = mm.fit_context(messages, max_tokens=4000)
"""

import re
from typing import Optional
from dataclasses import dataclass


@dataclass
class TokenEstimate:
    """Rough token count estimate"""
    text: int
    messages: int
    total: int


class MemoryManager:
    """Manages context windows and memory retrieval"""
    
    # Rough token estimation (actual varies by model)
    CHARS_PER_TOKEN = 4
    TOKENS_PER_MESSAGE = 4  # Overhead per message
    
    def __init__(self, db=None):
        self.db = db

    # =========================================================================
    # TOKEN ESTIMATION
    # =========================================================================

    def estimate_tokens(self, text: str) -> int:
        """Estimate token count for text"""
        if not text:
            return 0
        return len(text) // self.CHARS_PER_TOKEN

    def estimate_message_tokens(self, messages: list) -> TokenEstimate:
        """Estimate tokens for a list of messages"""
        text_tokens = sum(
            self.estimate_tokens(m.get("content", "")) 
            for m in messages
        )
        overhead = len(messages) * self.TOKENS_PER_MESSAGE
        return TokenEstimate(
            text=text_tokens,
            messages=overhead,
            total=text_tokens + overhead
        )

    # =========================================================================
    # CONTEXT BUILDING
    # =========================================================================

    def build_context(
        self,
        messages: list,
        max_tokens: int = 8000,
        system_prompt: str = None,
        include_memories: bool = False,
        memory_query: str = None,
        memory_limit: int = 5
    ) -> dict:
        """
        Build optimized context for LLM call
        
        Returns:
            {
                "system": str,
                "messages": list,
                "token_estimate": int,
                "truncated": bool,
                "memories_included": int
            }
        """
        result = {
            "system": system_prompt or "",
            "messages": [],
            "token_estimate": 0,
            "truncated": False,
            "memories_included": 0
        }
        
        # Reserve tokens for system prompt
        system_tokens = self.estimate_tokens(result["system"])
        available_tokens = max_tokens - system_tokens - 500  # Buffer for response
        
        # Include relevant memories in system prompt
        if include_memories and self.db:
            memories = self._retrieve_memories(memory_query, memory_limit)
            if memories:
                memory_text = self._format_memories(memories)
                memory_tokens = self.estimate_tokens(memory_text)
                
                if memory_tokens < available_tokens * 0.3:  # Max 30% for memories
                    result["system"] += f"\n\n## Relevant Context\n{memory_text}"
                    result["memories_included"] = len(memories)
                    available_tokens -= memory_tokens
        
        # Fit messages into remaining space
        result["messages"], truncated = self._fit_messages(
            messages, 
            available_tokens
        )
        result["truncated"] = truncated
        
        # Final token estimate
        result["token_estimate"] = (
            self.estimate_tokens(result["system"]) +
            self.estimate_message_tokens(result["messages"]).total
        )
        
        return result

    def _fit_messages(
        self, 
        messages: list, 
        max_tokens: int
    ) -> tuple[list, bool]:
        """
        Fit messages into token budget
        Keeps most recent messages, always keeps first (system context)
        
        Returns: (fitted_messages, was_truncated)
        """
        if not messages:
            return [], False
        
        estimate = self.estimate_message_tokens(messages)
        
        # If it fits, return as-is
        if estimate.total <= max_tokens:
            return messages, False
        
        # Need to truncate - keep first message and recent messages
        fitted = []
        truncated = True
        
        # Always keep first message if it's system-like context
        first_msg = messages[0]
        first_tokens = (
            self.estimate_tokens(first_msg.get("content", "")) + 
            self.TOKENS_PER_MESSAGE
        )
        
        if first_tokens < max_tokens * 0.2:  # First msg < 20% budget
            fitted.append(first_msg)
            max_tokens -= first_tokens
            messages = messages[1:]
        
        # Add messages from end until budget exhausted
        for msg in reversed(messages):
            msg_tokens = (
                self.estimate_tokens(msg.get("content", "")) + 
                self.TOKENS_PER_MESSAGE
            )
            if msg_tokens <= max_tokens:
                fitted.insert(1 if fitted else 0, msg)
                max_tokens -= msg_tokens
            else:
                break
        
        return fitted, truncated

    # =========================================================================
    # MEMORY RETRIEVAL
    # =========================================================================

    def _retrieve_memories(
        self, 
        query: str = None, 
        limit: int = 5
    ) -> list:
        """Retrieve relevant memories from database"""
        if not self.db:
            return []
        
        if query:
            # Search by query
            return self.db.memories.search(query, limit=limit)
        else:
            # Return recent memories
            return self.db.memories.list(limit=limit)

    def _format_memories(self, memories: list) -> str:
        """Format memories for inclusion in prompt"""
        if not memories:
            return ""
        
        lines = []
        for m in memories:
            content = m.get("content", "").strip()
            if content:
                lines.append(f"- {content}")
        
        return "\n".join(lines)

    # =========================================================================
    # SUMMARIZATION
    # =========================================================================

    def summarize_messages(
        self, 
        messages: list, 
        max_length: int = 500
    ) -> str:
        """
        Create a simple summary of messages
        (For LLM-based summarization, call the LLM separately)
        """
        if not messages:
            return ""
        
        # Extract key content
        contents = []
        for msg in messages:
            role = msg.get("role", "")
            content = msg.get("content", "")
            if role == "user":
                contents.append(f"User asked about: {self._extract_topic(content)}")
            elif role == "assistant":
                contents.append(f"Assistant discussed: {self._extract_topic(content)}")
        
        summary = " | ".join(contents)
        
        # Truncate if needed
        if len(summary) > max_length:
            summary = summary[:max_length-3] + "..."
        
        return summary

    def _extract_topic(self, text: str, max_words: int = 10) -> str:
        """Extract topic/summary from text"""
        if not text:
            return ""
        
        # Take first sentence or first N words
        text = text.strip()
        
        # Try first sentence
        match = re.match(r'^[^.!?]+[.!?]', text)
        if match and len(match.group().split()) <= max_words * 2:
            return match.group().strip()
        
        # Fall back to first N words
        words = text.split()[:max_words]
        result = " ".join(words)
        if len(words) < len(text.split()):
            result += "..."
        
        return result

    # =========================================================================
    # CONVERSATION COMPRESSION
    # =========================================================================

    def compress_conversation(
        self,
        messages: list,
        target_tokens: int,
        keep_recent: int = 4
    ) -> list:
        """
        Compress a conversation to fit token budget
        
        Strategy:
        1. Keep first message (usually context)
        2. Summarize middle messages
        3. Keep recent messages verbatim
        """
        if not messages:
            return []
        
        estimate = self.estimate_message_tokens(messages)
        if estimate.total <= target_tokens:
            return messages
        
        # Split messages
        first = messages[:1]
        middle = messages[1:-keep_recent] if len(messages) > keep_recent + 1 else []
        recent = messages[-keep_recent:] if len(messages) > keep_recent else messages[1:]
        
        result = list(first)
        
        # Summarize middle if exists
        if middle:
            summary = self.summarize_messages(middle)
            if summary:
                result.append({
                    "role": "system",
                    "content": f"[Previous conversation summary: {summary}]"
                })
        
        result.extend(recent)
        
        return result

    # =========================================================================
    # MEMORY EXTRACTION
    # =========================================================================

    def extract_memories(
        self, 
        messages: list,
        min_importance: int = 1
    ) -> list:
        """
        Extract memorable facts from conversation
        Returns list of potential memories to save
        
        (For better extraction, use an LLM with a prompt like:
         "Extract key facts and information from this conversation...")
        """
        memories = []
        
        for msg in messages:
            if msg.get("role") != "assistant":
                continue
            
            content = msg.get("content", "")
            
            # Simple heuristics for important content
            # (Replace with LLM-based extraction for better results)
            
            # Look for definitions
            if " is " in content or " are " in content:
                sentences = re.split(r'[.!?]+', content)
                for s in sentences:
                    if " is " in s or " are " in s:
                        s = s.strip()
                        if 10 < len(s) < 200:
                            memories.append({
                                "content": s,
                                "type": "definition"
                            })
            
            # Look for lists/enumerations
            if re.search(r'\d+\.\s', content) or ":" in content:
                memories.append({
                    "content": self._extract_topic(content, max_words=30),
                    "type": "list"
                })
        
        return memories[:10]  # Limit to 10 potential memories


# =============================================================================
# PROMPT TEMPLATES
# =============================================================================

class PromptTemplates:
    """Common prompt templates for memory operations"""
    
    SUMMARIZE = """Summarize the following conversation in 2-3 sentences, 
capturing the main topics discussed and any conclusions reached:

{conversation}

Summary:"""

    EXTRACT_MEMORIES = """Extract key facts, preferences, and important information 
from this conversation that would be useful to remember for future conversations.
Return as a bulleted list.

{conversation}

Key information to remember:"""

    TITLE_CONVERSATION = """Generate a short, descriptive title (max 6 words) 
for this conversation:

{conversation}

Title:"""


# =============================================================================
# SINGLETON
# =============================================================================

_memory_manager = None

def get_memory_manager(db=None):
    """Get or create memory manager singleton"""
    global _memory_manager
    if _memory_manager is None:
        _memory_manager = MemoryManager(db)
    return _memory_manager
