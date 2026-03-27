# Ollama Setup Guide (FREE - No API Costs)

This guide shows how to run `repro-check` with **Ollama** - a free, locally-hosted LLM that costs nothing to run.

## 1. Install Ollama

### On Windows:
- Download from: https://ollama.ai/download
- Run the installer
- Restart your computer
- Ollama will start in background

### On macOS:
```bash
brew install ollama
```

### On Linux:
```bash
curl https://ollama.ai/install.sh | sh
```

## 2. Pull a Model

After installing Ollama, run in terminal:

```bash
ollama pull llama2
```

Other recommended models (pick one):
```bash
# Lightweight (4GB, fastest)
ollama pull neural-chat

# Medium (7GB, balanced)
ollama pull mistral

# Good reasoning (13GB)
ollama pull llama2-uncensored
```

**First run downloads the model** (5-30GB depending on model). This happens once.

## 3. Verify Ollama is Running

```bash
# Check if Ollama is running
curl http://localhost:11434/api/tags

# Should return: {"models":[{"name":"llama2:latest",...}]}
```

If connection refused, Ollama isn't running:
- **Windows**: Start Ollama from Start Menu
- **Mac/Linux**: Run `ollama serve` in terminal

## 4. Configure repro-check to Use Ollama

Your `.env` is already configured for Ollama:

```env
LLM_PROVIDER=ollama
OLLAMA_URL=http://localhost:11434
OLLAMA_MODEL=llama2
```

To switch models, just change `OLLAMA_MODEL`:
```env
OLLAMA_MODEL=neural-chat
# or
OLLAMA_MODEL=mistral
```

## 5. Install repro-check

```bash
cd c:\Users\Dhruva P Gowda\Documents\repro-check

# Install dependencies
pip install -e ".[dev]"
```

## 6. Run Your First Audit (Free!)

```bash
# Quick scan (no Ollama needed)
repro-check scan https://github.com/karpathy/nanoGPT

# Full audit with Ollama orchestration
repro-check audit https://github.com/karpathy/nanoGPT
```

## 7. Performance Notes

**Speed vs Quality tradeoff:**

| Model | Speed | Size | Quality |
|-------|-------|------|---------|
| neural-chat | ⚡⚡⚡ (fast) | 4GB | ⭐⭐⭐ |
| mistral | ⚡⚡ (medium) | 7GB | ⭐⭐⭐⭐ |
| llama2 | ⚡ (slower) | 7GB | ⭐⭐⭐⭐⭐ |

**First audit takes longer** because Ollama processes your query locally (30-120 seconds depending on model). Subsequent audits are faster as model is cached.

## 8. Cost Breakdown

| Component | Cost |
|-----------|------|
| Ollama | FREE |
| Model | FREE |
| repro-check code | FREE |
| **Total per audit** | **$0.00** ✅ |

Compare to Claude API: ~$0.05-0.20 per audit = $5-20/month

## 9. Troubleshooting

### Ollama not found
```
Error: connection refused
```
**Fix**: Make sure Ollama is running
- Windows: Check system tray (Ollama icon)
- Mac/Linux: Run `ollama serve` in terminal

### Model not downloaded
```
Error: model 'llama2' not found
```
**Fix**: Download it first
```bash
ollama pull llama2
```

### Slow responses
**Fix**: Use faster model
```bash
ollama pull neural-chat
# Update .env: OLLAMA_MODEL=neural-chat
```

### Out of memory
```
Error: not enough memory
```
**Fix**: Use smaller model or close other apps
```bash
ollama pull neural-chat  # Smallest (4GB)
```

## 10. Switch Back to Claude (Paid)

If you have API credits and want faster results:

```env
# Update .env
LLM_PROVIDER=claude
ANTHROPIC_API_KEY=sk-ant-...
```

Then run:
```bash
repro-check audit https://github.com/your-repo
```

---

**Questions?** All processing happens locally - no data leaves your computer! 🔒
