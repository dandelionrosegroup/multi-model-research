# Supported Models

## Anthropic (Claude)

- **Default model:** `claude-sonnet-4-20250514`
- **API:** Messages API v1
- **Web search:** Supported via `web_search_20250305` tool
- **Setup:** Get API key from [console.anthropic.com](https://console.anthropic.com). Add to `.env` as `ANTHROPIC_API_KEY`.
- **Notes:** Do NOT set `ANTHROPIC_API_KEY` as a shell env var if you use Claude Code — it conflicts with OAuth.

## OpenAI (GPT)

- **Default model:** `gpt-4o`
- **API:** Responses API
- **Web search:** Supported via `web_search_preview` tool
- **Setup:** Get API key from [platform.openai.com](https://platform.openai.com). Add to `.env` as `OPENAI_API_KEY`.

## Google Gemini

- **Default model:** `gemini-2.5-pro`
- **API:** Generative Language API v1beta
- **Web search:** Supported via Google Search grounding
- **Setup:** Get API key from [aistudio.google.com](https://aistudio.google.com). Add to `.env` as `GEMINI_API_KEY`.

## Ollama (Local)

- **Default model:** `deepseek-r1:70b`
- **API:** Ollama Chat API
- **Web search:** Not supported
- **Setup:** Install [Ollama](https://ollama.ai), pull your model (`ollama pull deepseek-r1:70b`). No API key needed for local.
- **Notes:** Disabled by default. Requires significant local GPU resources.

## Ollama Cloud

- **Default model:** Configurable
- **API:** Ollama-compatible Chat API
- **Web search:** Not supported
- **Setup:** Set `base_url` to your cloud endpoint. Add API key to `.env` as `OLLAMA_CLOUD_API_KEY`.
- **Notes:** Disabled by default.

## Adding a New Provider

1. Create an async function in `research_orchestrator.py`:

```python
async def call_newprovider(prompt: str, cfg: dict, api_key: str, timeout: int) -> dict:
    # Call the API
    # Return: {"text": response_text, "tokens_used": int, "model": model_name}
```

2. Register it in the `PROVIDERS` dict:

```python
PROVIDERS = {
    ...
    "newprovider": call_newprovider,
}
```

3. Add a config block:

```yaml
models:
  newprovider:
    enabled: true
    model: "model-name"
    api_key_env: "NEWPROVIDER_API_KEY"
    max_tokens: 16000
```
