# Multi-Model Research Pipeline

## Quick Start
- Run `python research_orchestrator.py run --prompt <path> --inbox <inbox_path> --outbox <outbox_path>` for full pipeline
- Config: `config.yaml` (copy from `config.example.yaml`, add API keys to `.env`)

## Slash Commands
- `/research <topic>` — Write a research prompt, dispatch to all models, synthesize results
- `/research-status` — Check what's in the inbox (how many model responses received)
- `/research-synthesize` — Run synthesis on whatever is currently in the inbox

## Research Prompt Guidelines
When writing research prompts:
- Be specific about the decision context (who needs this, what constraints exist)
- Include a scoring/comparison framework so models produce comparable output
- Request source citations so synthesis can assess source quality
- Structure the ask so each model's output covers the same sections

## Adding Results Manually
If you have results from browser-only models (ChatGPT Deep Research, Gemini Deep Research),
drop them in the inbox directory with the naming convention:
`{model}-{topic}-{date}.md`
Then run: `python research_orchestrator.py synthesize --inbox <path> --outbox <path> --topic "<topic>"`

## API Key Strategy
- API keys are loaded from `.env` file via python-dotenv (NEVER set ANTHROPIC_API_KEY as shell env var — it conflicts with Claude Code OAuth)
- `.env` file lives in repo root, is gitignored
- Gemini/OpenAI keys can also come from shell env vars (no conflict)

## Adding a New Model Provider
1. Add a `call_<provider>()` async function in `research_orchestrator.py`
2. Register it in the `PROVIDERS` dict
3. Add a config block in `config.yaml`
