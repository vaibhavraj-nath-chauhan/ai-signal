# Models and Hardware Requirements

AI Signal uses a local LLM to summarise articles, score importance, and write the morning brief. It talks to the model through an OpenAI-compatible `/v1/chat/completions` API — any server that speaks that protocol works.

---

## Default model

**`google/gemma-4-e4b`** (Gemma 3 4B, 4-bit quantised)

- 4 billion parameters, ~2.7 GB model file
- Runs on CPU-only machines (slow) or GPU (fast)
- Good quality for summarisation tasks
- Free, open-weights from Google

The model identifier in `.env`:
```
LLM_MODEL=google/gemma-4-e4b
```

---

## System requirements by model

| Model | File size | Min RAM (CPU) | Recommended RAM | GPU VRAM | Speed (no GPU) |
|-------|-----------|---------------|-----------------|----------|----------------|
| **gemma3:4b / gemma-4-e4b** ← default | ~2.7 GB | 6 GB | 8 GB | 4 GB | ~20–40 s/article |
| mistral-7b-instruct | ~4.1 GB | 8 GB | 12 GB | 6 GB | ~40–80 s/article |
| llama3.1:8b | ~4.7 GB | 10 GB | 16 GB | 8 GB | ~50–90 s/article |
| gemma3:12b | ~7.8 GB | 16 GB | 24 GB | 12 GB | ~90–150 s/article |
| llama3.3:70b (Q4) | ~40 GB | 48 GB | 64 GB | 40 GB | very slow on CPU |

> **"Min RAM"** = the machine won't crash. **"Recommended RAM"** = comfortable experience with headroom for the OS and browser.

Speed values are for CPU inference on Apple M-series or modern x86. A GPU reduces time by 5–10×.

---

## Picking the right model for your hardware

### 8 GB RAM or less
Use **gemma3:4b** (Ollama) or **google/gemma-4-e4b** (LM Studio).
It's the only model that fits comfortably. Keep `SCRAPER_THREADS=3` to leave RAM for the model.

### 16 GB RAM
**gemma3:4b** runs well. **mistral-7b** or **llama3.1:8b** are viable if you close other apps.

### 32 GB RAM
You can run **llama3.1:8b** or **gemma3:12b** with good speed and quality.

### 64 GB RAM or GPU
Anything in the table. For the best quality, try **llama3.3:70b-q4**.

### Apple Silicon (M1 / M2 / M3 / M4)
Unified memory means "RAM" and "VRAM" are the same pool. An M2 MacBook Air with 16 GB can run 8B models comfortably. Use LM Studio's Metal backend or Ollama (both auto-detect Apple Silicon).

---

## LM Studio setup

1. Download [LM Studio](https://lmstudio.ai/) and install it
2. Search for the model in the Discover tab (search `gemma-4-e4b` or `mistral-7b`)
3. Click **Download** (2–5 GB download)
4. Go to the **Local Server** tab → click **Start Server**
5. Server runs at `http://localhost:1234` by default
6. Copy the model identifier from LM Studio (shown under the loaded model) and set it in `.env`:
   ```
   LLM_MODEL=google/gemma-4-e4b
   ```

**Tip:** In LM Studio's server settings, enable **"Keep model loaded"** so it doesn't unload between articles.

---

## Ollama setup

Ollama is Docker-native and easier to script.

### Native install

```bash
# macOS
brew install ollama

# Linux
curl -fsSL https://ollama.com/install.sh | sh

# Start the server
ollama serve

# Pull the default model
ollama pull gemma3:4b
```

Then in `.env`:
```
LLM_API_URL=http://localhost:11434/v1
LLM_MODEL=gemma3:4b
```

### Docker

```bash
make docker-ollama-up
make ollama-pull MODEL=gemma3:4b
```

Then in `.env`:
```
LLM_API_URL=http://ollama:11434/v1
LLM_MODEL=gemma3:4b
```

---

## Alternative LLM servers

Any server with an OpenAI-compatible `/v1/chat/completions` endpoint works:

| Server | Notes |
|--------|-------|
| LM Studio | GUI, easiest for beginners |
| Ollama | CLI/Docker, best for automation |
| llama.cpp server | Lowest overhead, no UI |
| vLLM | High-throughput, needs a GPU |
| llama-cpp-python | Python library with server mode |
| Jan | GUI alternative to LM Studio |

Set `LLM_API_URL` to point at whichever server you run.

---

## What happens if the LLM is not running?

The pipeline is fully resilient. If the LLM server is unreachable:

- Articles are still scraped and included in the digest
- Summaries show `"LLM unavailable"`
- Importance scores default to `3` (NOTABLE)
- The morning brief is skipped
- You still get an email with all the links

---

## Performance expectations

For a typical run (5 newsletters, 20–30 articles):

| Hardware | Time with 4B model | Time with 8B model |
|----------|-------------------|-------------------|
| M2 MacBook Air 16 GB | ~5–8 min | ~10–15 min |
| M3 MacBook Pro 36 GB | ~3–5 min | ~5–8 min |
| Intel i7 / 16 GB RAM (CPU only) | ~15–25 min | won't fit |
| RTX 3080 10 GB VRAM | ~2–4 min | ~3–6 min |
| RTX 4090 24 GB VRAM | ~1–2 min | ~2–3 min |

The scraping (Step 3) is parallelised and typically takes 30–60 seconds regardless of hardware.
