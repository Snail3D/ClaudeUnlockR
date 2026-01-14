# Claude Model Remapper

A simple web interface to redirect Claude Code models to alternative providers like GLM (Zhipu AI). No code editing required—just select your provider, enter your API key, and map models visually.

## What It Does

Claude Code normally uses Anthropic's official API. This tool lets you redirect requests to alternative providers:

- **Opus** → GLM-4 Plus (or any GLM model)
- **Sonnet** → GLM-4 Air (or any GLM model)
- **Haiku** → GLM-4 Flash (or any GLM model)

## Quick Start

### Option 1: Docker (Recommended)

```bash
# Clone the repo
git clone <your-repo-url>
cd ClaudeUnlockR

# Run with Docker
docker run -d \
  -p 5002:5000 \
  -v ~/.config/claude-code:/config \
  -e CLAUDE_CONFIG_PATH=/config/config.json \
  --name claude-remapper \
  ghcr.io/<your-username>/claude-unlockr:latest
```

Then open http://localhost:5002

### Option 2: Python

```bash
# Clone the repo
git clone <your-repo-url>
cd ClaudeUnlockR

# Install dependencies
pip install -r requirements.txt

# Run the app
python app.py
```

Then open http://localhost:5000 (or http://127.0.0.1:5002 if port 5000 is in use)

## Usage

1. Open the web interface
2. Select your provider (e.g., "GLM (Zhipu AI)")
3. Enter your API key
4. For each Claude model, select which alternative model to use
5. Click "Save Configuration"
6. Restart Claude Code for changes to take effect

## Building the Docker Image

```bash
docker build -t claude-unlockr .
```

## Environment Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `FLASK_ENV` | Environment (development/production) | `development` |
| `HOST` | Host to bind to | `0.0.0.0` |
| `PORT` | Port to listen on | `5000` |
| `CLAUDE_CONFIG_PATH` | Path to Claude config file | `~/.config/claude-code/config.json` |

## How It Works

The tool modifies `~/.config/claude-code/config.json` to add model remappings:

```json
{
  "apiUrl": "https://api.anthropic.com",
  "models": [
    {
      "id": "claude-opus-4-5-20251101",
      "provider": "glm",
      "apiKey": "your-glm-api-key",
      "apiUrl": "https://open.bigmodel.cn/api/paas/v4/chat/completions",
      "remapTo": "glm-4-plus"
    }
  ]
}
```

## Supported Providers

| Provider | Models |
|----------|--------|
| GLM (Zhipu AI) | glm-4-plus, glm-4-0520, glm-4-air, glm-4-flash |
| Anthropic (Official) | claude-opus-4-5-20251101, claude-sonnet-4-5-20251101, claude-haiku-4-5-20251101 |

## License

MIT
