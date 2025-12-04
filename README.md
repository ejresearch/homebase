# AI-Kit

A minimal, opinionated starter kit for building AI-powered web apps. Clone, configure, ship.

**Features:**
- 🔌 Unified LLM API (OpenAI, Anthropic, Google, xAI)
- 🔑 BYOK (Bring Your Own Key) - no auth complexity
- 💾 SQLite with full-text search
- 🎨 Ready-to-use frontend components
- 🚀 Deploy anywhere (Fly, Railway, Vercel)

## Quick Start

```bash
# Clone
git clone https://github.com/you/ai-kit.git
cd ai-kit

# Install
make install

# Run
make dev
```

Server running at `http://localhost:8000`

## Project Structure

```
ai-kit/
├── frontend/
│   ├── components/          # HTML building blocks
│   │   ├── chat.html
│   │   ├── editor.html
│   │   ├── search.html
│   │   ├── settings.html
│   │   └── login.html
│   └── shared/
│       ├── theme.css        # Shared CSS variables
│       └── api.js           # API client
│
├── backend/
│   ├── server.py            # FastAPI main
│   ├── db.py                # Database wrapper
│   └── memory.py            # Context management
│
├── schema.sql               # Database schema
├── .env.example             # Environment template
├── docker-compose.yml       # Docker setup
├── Makefile                 # Common commands
└── README.md
```

## API Usage

### Chat Completion

```bash
curl -X POST http://localhost:8000/v1/chat \
  -H "Content-Type: application/json" \
  -d '{
    "provider": "openai",
    "model": "gpt-4o",
    "messages": [{"role": "user", "content": "Hello!"}],
    "api_key": "sk-..."
  }'
```

### Streaming

```bash
curl -X POST http://localhost:8000/v1/chat/stream \
  -H "Content-Type: application/json" \
  -d '{
    "provider": "anthropic",
    "model": "claude-sonnet-4-20250514",
    "messages": [{"role": "user", "content": "Hello!"}],
    "api_key": "sk-ant-..."
  }'
```

### Available Providers

| Provider | Models |
|----------|--------|
| `openai` | gpt-4o, gpt-4o-mini, gpt-4-turbo, o1-preview |
| `anthropic` | claude-sonnet-4-20250514, claude-3-5-sonnet, claude-3-5-haiku |
| `google` | gemini-2.0-flash, gemini-1.5-pro, gemini-1.5-flash |
| `xai` | grok-3, grok-3-fast, grok-2 |

### List Models

```bash
curl http://localhost:8000/v1/models
```

## Frontend Components

All components are standalone HTML files with:
- Light/dark mode toggle
- Consistent styling via CSS variables
- No build step required

### Using Components

```html
<!-- Include shared theme -->
<link rel="stylesheet" href="shared/theme.css">

<!-- Include API client -->
<script type="module">
  import { chat, memories } from './shared/api.js';
  
  // Stream a response
  for await (const chunk of chat.stream({
    provider: 'openai',
    model: 'gpt-4o',
    messages: [{role: 'user', content: 'Hello'}],
    apiKey: 'sk-...'
  })) {
    console.log(chunk);
  }
</script>
```

## Database

SQLite with full-text search. Schema includes:

- **memories** - Key facts and context
- **documents** - Long-form content
- **conversations** - Chat history with messages
- **tags** - Organization system
- **settings** - Key-value config store

### Python Usage

```python
from backend.db import get_db

db = get_db()

# Memories
memory = db.memories.create("User prefers dark mode")
results = db.memories.search("dark mode")

# Documents
doc = db.documents.create("Meeting Notes", "Content here...")
db.documents.update(doc["id"], content="Updated content")

# Conversations
conv = db.conversations.create("Chat about AI")
db.conversations.add_message(conv["id"], "user", "Hello!")
db.conversations.add_message(conv["id"], "assistant", "Hi there!")
```

## Context Management

```python
from backend.memory import MemoryManager
from backend.db import get_db

mm = MemoryManager(get_db())

# Build optimized context
context = mm.build_context(
    messages=conversation_history,
    max_tokens=8000,
    system_prompt="You are a helpful assistant.",
    include_memories=True
)

# Use with LLM
response = await chat.send(
    provider="openai",
    model="gpt-4o",
    messages=context["messages"],
    system=context["system"]
)
```

## Configuration

Copy `.env.example` to `.env`:

```bash
cp .env.example .env
```

Key settings:

```env
# Server
PORT=8000
DEBUG=false

# Default LLM (optional - can pass per-request)
DEFAULT_PROVIDER=openai
DEFAULT_MODEL=gpt-4o

# API Keys (optional - BYOK mode if not set)
OPENAI_API_KEY=sk-...
ANTHROPIC_API_KEY=sk-ant-...
```

## Docker

```bash
# Build and run
make build
make up

# View logs
make logs

# Stop
make down
```

## Deployment

### Fly.io

```bash
# Install flyctl, then:
fly launch
fly deploy
```

### Railway

```bash
# Install Railway CLI, then:
railway login
railway up
```

### Vercel (Frontend Only)

```bash
cd frontend
vercel
```

## Adding a New LLM Provider

1. Add config to `PROVIDERS` in `server.py`:

```python
PROVIDERS["newprovider"] = {
    "name": "New Provider",
    "base_url": "https://api.newprovider.com/v1",
    "models": ["model-1", "model-2"]
}
```

2. Create handler function:

```python
async def call_newprovider(client, request):
    # Transform request to provider format
    # Make API call
    # Return ChatResponse
```

3. Register handler:

```python
HANDLERS["newprovider"] = call_newprovider
STREAM_HANDLERS["newprovider"] = stream_newprovider
```

Most OpenAI-compatible APIs (Groq, Together, Mistral, etc.) can copy the OpenAI handler with just a URL change.

## Commands

```bash
make help          # Show all commands
make install       # Install dependencies
make dev           # Development server (hot reload)
make run           # Production server
make build         # Build Docker image
make up            # Start with Docker
make down          # Stop Docker
make logs          # View logs
make test          # Run tests
make clean         # Remove generated files
make stats         # Show database stats
make export        # Export data as JSON
```

## License

MIT
