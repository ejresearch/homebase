# AI-Kit Components

Standalone, self-contained HTML components for AI-powered web apps. Each file is a complete, working component you can download and use immediately.

## Components

| Component | Description |
|-----------|-------------|
| `chat.html` | Multi-provider chat interface with streaming (OpenAI, Anthropic, Google, xAI) |
| `playground.html` | LLM playground for testing prompts across providers |
| `editor.html` | Minimal text editor with autosave, word count, focus mode |
| `search.html` | Quick search overlay with keyboard navigation |
| `deepsearch.html` | Full-page search with filters, pagination |
| `login.html` | Split-panel login page with form validation |
| `settings.html` | Settings panel with toggles, inputs, sections |
| `home.html` | Landing page with hero, services, features sections |

## Usage

1. Download any `.html` file
2. Open it in a browser
3. For chat/playground: click the gear icon to add your API key

No build step. No dependencies. No backend required.

## Features

- **BYOK (Bring Your Own Key)** - API keys stored in localStorage, sent directly to providers
- **Light/Dark mode** - Toggle included, persists across sessions
- **Responsive** - Works on desktop and mobile
- **Minimal aesthetic** - Black/white design, easy to customize

## Customization

Each component uses CSS variables for theming. Edit the `:root` and `[data-theme]` blocks:

```css
[data-theme="light"] {
  --bg-primary: #fff;
  --text-primary: #111;
  /* ... */
}
```

## Supported Providers (Chat & Playground)

- OpenAI (GPT-4o, GPT-4, GPT-3.5)
- Anthropic (Claude 3.5 Sonnet, Claude 3 Opus)
- Google (Gemini 2.0 Flash, Gemini 1.5 Pro)
- xAI (Grok 3, Grok 2)

## License

MIT
