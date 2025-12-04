"""
AI-Kit Server
Unified LLM backend with memory and document persistence

Usage:
    uvicorn backend.server:app --reload
    # or
    python -m backend.server
"""

import os
from pathlib import Path
from contextlib import asynccontextmanager
from typing import Optional

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from dotenv import load_dotenv
import httpx
import json

# Load environment variables
load_dotenv()

# Import local modules
try:
    from .db import get_db, Database
    from .memory import get_memory_manager, MemoryManager
except ImportError:
    from db import get_db, Database
    from memory import get_memory_manager, MemoryManager


# =============================================================================
# LIFESPAN
# =============================================================================

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize resources on startup"""
    # Initialize database
    db_path = os.getenv("DATABASE_PATH", "data.db")
    app.state.db = get_db(db_path)
    app.state.memory = get_memory_manager(app.state.db)
    print(f"Database initialized: {db_path}")
    yield
    # Cleanup (if needed)


# =============================================================================
# APP
# =============================================================================

app = FastAPI(
    title="AI-Kit API",
    version="1.0.0",
    lifespan=lifespan
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=os.getenv("CORS_ORIGINS", "*").split(","),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# =============================================================================
# MODELS
# =============================================================================

class Message(BaseModel):
    role: str
    content: str

class ChatRequest(BaseModel):
    provider: str
    model: str
    messages: list[Message]
    api_key: Optional[str] = None
    max_tokens: Optional[int] = 4096
    temperature: Optional[float] = 0.7
    system: Optional[str] = None

class ChatResponse(BaseModel):
    provider: str
    model: str
    content: str
    usage: Optional[dict] = None

class MemoryCreate(BaseModel):
    content: str
    metadata: Optional[dict] = {}

class MemoryUpdate(BaseModel):
    content: Optional[str] = None
    metadata: Optional[dict] = None

class DocumentCreate(BaseModel):
    title: Optional[str] = "Untitled"
    content: Optional[str] = ""

class DocumentUpdate(BaseModel):
    title: Optional[str] = None
    content: Optional[str] = None

class ConversationCreate(BaseModel):
    title: Optional[str] = "New Conversation"
    provider: Optional[str] = "openai"
    model: Optional[str] = "gpt-4o"
    system_prompt: Optional[str] = None

class MessageCreate(BaseModel):
    role: str
    content: str

class SearchQuery(BaseModel):
    query: str
    limit: Optional[int] = 10


# =============================================================================
# PROVIDER CONFIGURATIONS
# =============================================================================

PROVIDERS = {
    "openai": {
        "name": "OpenAI",
        "base_url": "https://api.openai.com/v1",
        "models": ["gpt-4o", "gpt-4o-mini", "gpt-4-turbo", "gpt-4", "gpt-3.5-turbo", "o1-preview", "o1-mini"],
        "env_key": "OPENAI_API_KEY"
    },
    "anthropic": {
        "name": "Anthropic",
        "base_url": "https://api.anthropic.com/v1",
        "models": ["claude-sonnet-4-20250514", "claude-3-5-sonnet-20241022", "claude-3-5-haiku-20241022", "claude-3-opus-20240229"],
        "env_key": "ANTHROPIC_API_KEY"
    },
    "google": {
        "name": "Google",
        "base_url": "https://generativelanguage.googleapis.com/v1beta",
        "models": ["gemini-2.0-flash", "gemini-1.5-pro", "gemini-1.5-flash", "gemini-1.0-pro"],
        "env_key": "GOOGLE_API_KEY"
    },
    "xai": {
        "name": "xAI",
        "base_url": "https://api.x.ai/v1",
        "models": ["grok-3", "grok-3-fast", "grok-2", "grok-2-mini"],
        "env_key": "XAI_API_KEY"
    }
}


def get_api_key(request: ChatRequest) -> str:
    """Get API key from request or environment"""
    if request.api_key:
        return request.api_key
    
    provider_config = PROVIDERS.get(request.provider, {})
    env_key = provider_config.get("env_key")
    
    if env_key:
        key = os.getenv(env_key)
        if key:
            return key
    
    raise HTTPException(
        status_code=400,
        detail=f"No API key provided for {request.provider}. Pass api_key in request or set {env_key} environment variable."
    )


# =============================================================================
# LLM HANDLERS
# =============================================================================

async def call_openai(client: httpx.AsyncClient, request: ChatRequest, api_key: str) -> ChatResponse:
    messages = [{"role": m.role, "content": m.content} for m in request.messages]
    if request.system:
        messages.insert(0, {"role": "system", "content": request.system})
    
    response = await client.post(
        f"{PROVIDERS['openai']['base_url']}/chat/completions",
        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
        json={"model": request.model, "messages": messages, "max_tokens": request.max_tokens, "temperature": request.temperature},
        timeout=120.0,
    )
    
    if response.status_code != 200:
        raise HTTPException(status_code=response.status_code, detail=response.text)
    
    data = response.json()
    return ChatResponse(provider="openai", model=request.model, content=data["choices"][0]["message"]["content"], usage=data.get("usage"))


async def call_anthropic(client: httpx.AsyncClient, request: ChatRequest, api_key: str) -> ChatResponse:
    messages = [{"role": m.role, "content": m.content} for m in request.messages]
    body = {"model": request.model, "messages": messages, "max_tokens": request.max_tokens}
    if request.system:
        body["system"] = request.system
    
    response = await client.post(
        f"{PROVIDERS['anthropic']['base_url']}/messages",
        headers={"x-api-key": api_key, "Content-Type": "application/json", "anthropic-version": "2023-06-01"},
        json=body,
        timeout=120.0,
    )
    
    if response.status_code != 200:
        raise HTTPException(status_code=response.status_code, detail=response.text)
    
    data = response.json()
    return ChatResponse(provider="anthropic", model=request.model, content=data["content"][0]["text"], usage=data.get("usage"))


async def call_google(client: httpx.AsyncClient, request: ChatRequest, api_key: str) -> ChatResponse:
    contents = [{"role": "user" if m.role == "user" else "model", "parts": [{"text": m.content}]} for m in request.messages]
    body = {"contents": contents, "generationConfig": {"maxOutputTokens": request.max_tokens, "temperature": request.temperature}}
    if request.system:
        body["systemInstruction"] = {"parts": [{"text": request.system}]}
    
    response = await client.post(
        f"{PROVIDERS['google']['base_url']}/models/{request.model}:generateContent",
        params={"key": api_key},
        headers={"Content-Type": "application/json"},
        json=body,
        timeout=120.0,
    )
    
    if response.status_code != 200:
        raise HTTPException(status_code=response.status_code, detail=response.text)
    
    data = response.json()
    return ChatResponse(provider="google", model=request.model, content=data["candidates"][0]["content"]["parts"][0]["text"], usage=data.get("usageMetadata"))


async def call_xai(client: httpx.AsyncClient, request: ChatRequest, api_key: str) -> ChatResponse:
    messages = [{"role": m.role, "content": m.content} for m in request.messages]
    if request.system:
        messages.insert(0, {"role": "system", "content": request.system})
    
    response = await client.post(
        f"{PROVIDERS['xai']['base_url']}/chat/completions",
        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
        json={"model": request.model, "messages": messages, "max_tokens": request.max_tokens, "temperature": request.temperature},
        timeout=120.0,
    )
    
    if response.status_code != 200:
        raise HTTPException(status_code=response.status_code, detail=response.text)
    
    data = response.json()
    return ChatResponse(provider="xai", model=request.model, content=data["choices"][0]["message"]["content"], usage=data.get("usage"))


HANDLERS = {"openai": call_openai, "anthropic": call_anthropic, "google": call_google, "xai": call_xai}


# =============================================================================
# STREAMING HANDLERS
# =============================================================================

async def stream_openai(client: httpx.AsyncClient, request: ChatRequest, api_key: str):
    messages = [{"role": m.role, "content": m.content} for m in request.messages]
    if request.system:
        messages.insert(0, {"role": "system", "content": request.system})
    
    async with client.stream(
        "POST", f"{PROVIDERS['openai']['base_url']}/chat/completions",
        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
        json={"model": request.model, "messages": messages, "max_tokens": request.max_tokens, "temperature": request.temperature, "stream": True},
        timeout=120.0,
    ) as response:
        async for line in response.aiter_lines():
            if line.startswith("data: ") and line != "data: [DONE]":
                try:
                    data = json.loads(line[6:])
                    if data["choices"][0]["delta"].get("content"):
                        yield f"data: {json.dumps({'content': data['choices'][0]['delta']['content']})}\n\n"
                except json.JSONDecodeError:
                    continue
    yield "data: [DONE]\n\n"


async def stream_anthropic(client: httpx.AsyncClient, request: ChatRequest, api_key: str):
    messages = [{"role": m.role, "content": m.content} for m in request.messages]
    body = {"model": request.model, "messages": messages, "max_tokens": request.max_tokens, "stream": True}
    if request.system:
        body["system"] = request.system
    
    async with client.stream(
        "POST", f"{PROVIDERS['anthropic']['base_url']}/messages",
        headers={"x-api-key": api_key, "Content-Type": "application/json", "anthropic-version": "2023-06-01"},
        json=body,
        timeout=120.0,
    ) as response:
        async for line in response.aiter_lines():
            if line.startswith("data: "):
                try:
                    data = json.loads(line[6:])
                    if data.get("type") == "content_block_delta":
                        text = data.get("delta", {}).get("text", "")
                        if text:
                            yield f"data: {json.dumps({'content': text})}\n\n"
                except json.JSONDecodeError:
                    continue
    yield "data: [DONE]\n\n"


async def stream_google(client: httpx.AsyncClient, request: ChatRequest, api_key: str):
    contents = [{"role": "user" if m.role == "user" else "model", "parts": [{"text": m.content}]} for m in request.messages]
    body = {"contents": contents, "generationConfig": {"maxOutputTokens": request.max_tokens, "temperature": request.temperature}}
    if request.system:
        body["systemInstruction"] = {"parts": [{"text": request.system}]}
    
    async with client.stream(
        "POST", f"{PROVIDERS['google']['base_url']}/models/{request.model}:streamGenerateContent",
        params={"key": api_key, "alt": "sse"},
        headers={"Content-Type": "application/json"},
        json=body,
        timeout=120.0,
    ) as response:
        async for line in response.aiter_lines():
            if line.startswith("data: "):
                try:
                    data = json.loads(line[6:])
                    text = data.get("candidates", [{}])[0].get("content", {}).get("parts", [{}])[0].get("text", "")
                    if text:
                        yield f"data: {json.dumps({'content': text})}\n\n"
                except json.JSONDecodeError:
                    continue
    yield "data: [DONE]\n\n"


async def stream_xai(client: httpx.AsyncClient, request: ChatRequest, api_key: str):
    messages = [{"role": m.role, "content": m.content} for m in request.messages]
    if request.system:
        messages.insert(0, {"role": "system", "content": request.system})
    
    async with client.stream(
        "POST", f"{PROVIDERS['xai']['base_url']}/chat/completions",
        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
        json={"model": request.model, "messages": messages, "max_tokens": request.max_tokens, "temperature": request.temperature, "stream": True},
        timeout=120.0,
    ) as response:
        async for line in response.aiter_lines():
            if line.startswith("data: ") and line != "data: [DONE]":
                try:
                    data = json.loads(line[6:])
                    if data["choices"][0]["delta"].get("content"):
                        yield f"data: {json.dumps({'content': data['choices'][0]['delta']['content']})}\n\n"
                except json.JSONDecodeError:
                    continue
    yield "data: [DONE]\n\n"


STREAM_HANDLERS = {"openai": stream_openai, "anthropic": stream_anthropic, "google": stream_google, "xai": stream_xai}


# =============================================================================
# ROOT ROUTES
# =============================================================================

@app.get("/")
async def root():
    return {"name": "AI-Kit API", "version": "1.0.0", "providers": list(PROVIDERS.keys())}


@app.get("/v1/models")
async def list_models():
    return {provider: {"name": config["name"], "models": config["models"]} for provider, config in PROVIDERS.items()}


# =============================================================================
# CHAT ROUTES
# =============================================================================

@app.post("/v1/chat", response_model=ChatResponse)
async def chat(request: ChatRequest):
    if request.provider not in HANDLERS:
        raise HTTPException(status_code=400, detail=f"Unknown provider: {request.provider}")
    
    api_key = get_api_key(request)
    async with httpx.AsyncClient() as client:
        return await HANDLERS[request.provider](client, request, api_key)


@app.post("/v1/chat/stream")
async def chat_stream(request: ChatRequest):
    if request.provider not in STREAM_HANDLERS:
        raise HTTPException(status_code=400, detail=f"Unknown provider: {request.provider}")
    
    api_key = get_api_key(request)
    
    async def generate():
        async with httpx.AsyncClient() as client:
            async for chunk in STREAM_HANDLERS[request.provider](client, request, api_key):
                yield chunk
    
    return StreamingResponse(generate(), media_type="text/event-stream", headers={"Cache-Control": "no-cache", "Connection": "keep-alive"})


# =============================================================================
# MEMORY ROUTES
# =============================================================================

@app.get("/v1/memories")
async def list_memories(limit: int = Query(50, ge=1, le=1000), offset: int = Query(0, ge=0), search: Optional[str] = None):
    db: Database = app.state.db
    if search:
        return db.memories.search(search, limit=limit)
    return db.memories.list(limit=limit, offset=offset)


@app.get("/v1/memories/{id}")
async def get_memory(id: int):
    db: Database = app.state.db
    memory = db.memories.get(id)
    if not memory:
        raise HTTPException(status_code=404, detail="Memory not found")
    return memory


@app.post("/v1/memories")
async def create_memory(data: MemoryCreate):
    db: Database = app.state.db
    return db.memories.create(data.content, data.metadata)


@app.put("/v1/memories/{id}")
async def update_memory(id: int, data: MemoryUpdate):
    db: Database = app.state.db
    try:
        return db.memories.update(id, content=data.content, metadata=data.metadata)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@app.delete("/v1/memories/{id}")
async def delete_memory(id: int):
    db: Database = app.state.db
    db.memories.delete(id)
    return {"ok": True}


@app.post("/v1/memories/search")
async def search_memories(data: SearchQuery):
    db: Database = app.state.db
    return db.memories.search(data.query, limit=data.limit)


# =============================================================================
# DOCUMENT ROUTES
# =============================================================================

@app.get("/v1/documents")
async def list_documents(limit: int = Query(50, ge=1, le=1000), offset: int = Query(0, ge=0)):
    db: Database = app.state.db
    return db.documents.list(limit=limit, offset=offset)


@app.get("/v1/documents/{id}")
async def get_document(id: int):
    db: Database = app.state.db
    doc = db.documents.get(id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    return doc


@app.post("/v1/documents")
async def create_document(data: DocumentCreate):
    db: Database = app.state.db
    return db.documents.create(data.title, data.content)


@app.put("/v1/documents/{id}")
async def update_document(id: int, data: DocumentUpdate):
    db: Database = app.state.db
    try:
        return db.documents.update(id, title=data.title, content=data.content)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@app.delete("/v1/documents/{id}")
async def delete_document(id: int):
    db: Database = app.state.db
    db.documents.delete(id)
    return {"ok": True}


# =============================================================================
# CONVERSATION ROUTES
# =============================================================================

@app.get("/v1/conversations")
async def list_conversations(limit: int = Query(50, ge=1, le=1000), offset: int = Query(0, ge=0)):
    db: Database = app.state.db
    return db.conversations.list(limit=limit, offset=offset)


@app.get("/v1/conversations/{id}")
async def get_conversation(id: int):
    db: Database = app.state.db
    conv = db.conversations.get_with_messages(id)
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")
    return conv


@app.post("/v1/conversations")
async def create_conversation(data: ConversationCreate):
    db: Database = app.state.db
    return db.conversations.create(data.title, data.provider, data.model, data.system_prompt)


@app.post("/v1/conversations/{id}/messages")
async def add_message(id: int, data: MessageCreate):
    db: Database = app.state.db
    conv = db.conversations.get(id)
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")
    return db.conversations.add_message(id, data.role, data.content)


@app.delete("/v1/conversations/{id}")
async def delete_conversation(id: int):
    db: Database = app.state.db
    db.conversations.delete(id)
    return {"ok": True}


# =============================================================================
# EXPORT ROUTES
# =============================================================================

@app.get("/v1/export/json")
async def export_json():
    db: Database = app.state.db
    return {
        "memories": db.memories.list(limit=10000),
        "documents": db.documents.list(limit=10000),
        "conversations": db.conversations.list(limit=10000),
        "settings": db.settings.all()
    }


# =============================================================================
# RUN
# =============================================================================

if __name__ == "__main__":
    import uvicorn
    host = os.getenv("HOST", "0.0.0.0")
    port = int(os.getenv("PORT", 8000))
    uvicorn.run(app, host=host, port=port)
