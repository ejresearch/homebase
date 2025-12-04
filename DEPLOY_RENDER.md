# Deploying AI-Kit to Render

## Quick Deploy (Recommended)

### 1. Push to GitHub
```bash
git init
git add .
git commit -m "Initial commit"
git remote add origin https://github.com/YOU/ai-kit.git
git push -u origin main
```

### 2. Deploy Backend

1. Go to [render.com](https://render.com) → **New** → **Web Service**
2. Connect your GitHub repo
3. Configure:
   - **Name**: `ai-kit-api`
   - **Runtime**: `Python 3`
   - **Build Command**: `pip install -r requirements.txt`
   - **Start Command**: `uvicorn backend.server:app --host 0.0.0.0 --port $PORT`
4. Add **Disk** (for SQLite persistence):
   - **Name**: `data`
   - **Mount Path**: `/opt/render/project/src/data`
   - **Size**: 1 GB
5. Add **Environment Variables**:
   - `DATABASE_PATH` = `/opt/render/project/src/data/data.db`
   - `OPENAI_API_KEY` = your key (optional)
   - `ANTHROPIC_API_KEY` = your key (optional)
   - `GOOGLE_API_KEY` = your key (optional)
   - `XAI_API_KEY` = your key (optional)
6. Click **Create Web Service**

Your API will be live at: `https://ai-kit-api.onrender.com`

### 3. Deploy Frontend

1. **New** → **Static Site**
2. Connect same repo
3. Configure:
   - **Name**: `ai-kit`
   - **Build Command**: (leave empty)
   - **Publish Directory**: `./frontend`
4. Click **Create Static Site**

Your frontend will be at: `https://ai-kit.onrender.com`

### 4. Update Frontend to Use Your API

Edit `frontend/shared/api.js`, line 12:
```javascript
const API_BASE = 'https://ai-kit-api.onrender.com';
```

Commit and push—Render auto-deploys.

---

## Alternative: Blueprint Deploy

If you have the `render.yaml` in your repo:

1. Go to Render → **Blueprints** → **New Blueprint Instance**
2. Connect your repo
3. Render reads `render.yaml` and creates both services
4. Add API keys in the dashboard

---

## Environment Variables Reference

| Variable | Required | Description |
|----------|----------|-------------|
| `DATABASE_PATH` | Yes | Path to SQLite file |
| `OPENAI_API_KEY` | No | Default OpenAI key |
| `ANTHROPIC_API_KEY` | No | Default Anthropic key |
| `GOOGLE_API_KEY` | No | Default Google AI key |
| `XAI_API_KEY` | No | Default xAI key |

Keys are optional—users can pass their own with each request (BYOK mode).

---

## Notes

- **Cold starts**: Free tier spins down after 15min inactivity. First request takes ~30s.
- **Persistence**: SQLite data persists on the attached disk.
- **Logs**: View at Render dashboard → your service → Logs
- **Redeploy**: Push to GitHub, Render auto-deploys.

---

## Test Your Deployment

```bash
# Health check
curl https://ai-kit-api.onrender.com/

# List models
curl https://ai-kit-api.onrender.com/v1/models

# Chat (with your own key)
curl -X POST https://ai-kit-api.onrender.com/v1/chat \
  -H "Content-Type: application/json" \
  -d '{
    "provider": "openai",
    "model": "gpt-4o",
    "messages": [{"role": "user", "content": "Hello!"}],
    "api_key": "sk-..."
  }'
```
