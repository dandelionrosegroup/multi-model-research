# Architecture

## Overview

The pipeline is a single Python script (`research_orchestrator.py`) with three phases:

```
Prompt → [Dispatch] → [Collect] → [Synthesize] → Synthesis Document
              ↓            ↓
         Model APIs    Inbox (raw .md files)
```

## Dispatch Phase

1. Reads a research prompt from a markdown file
2. Loads config to determine which models are enabled
3. Sends the prompt to all enabled models in parallel using `asyncio` + `httpx`
4. Each model call is independent — a timeout or failure on one doesn't block others

## Collection Phase

Each model response is saved as a markdown file in the inbox directory with YAML frontmatter:

```yaml
---
model: gemini-2.5-pro
provider: gemini
topic: WordPress Hosting
date: 2026-03-18
tokens_used: 12450
duration_seconds: 45
status: complete
---
```

Failed calls produce error files (same frontmatter, `status: error`) so you can see what happened.

## Synthesis Phase

1. Reads all successful result files from the inbox matching the topic
2. Loads the synthesis template from `templates/synthesis-framework.md`
3. Injects the results into the template
4. Calls the configured synthesis model (default: Claude Sonnet)
5. Saves the synthesis to the outbox with metadata frontmatter

## Config

YAML-based. Models are configured with provider-specific settings. API keys reference environment variable names (loaded from `.env` via python-dotenv).

## Key Design Decisions

- **One file, no framework.** The orchestrator is a single script. Adding a model means adding one function and one config block.
- **Markdown in, markdown out.** Everything is plain markdown with YAML frontmatter. Works natively with Obsidian, git, and any text editor.
- **Parallel by default.** Models are called concurrently. A 5-minute timeout per model means the whole dispatch phase takes ~5 minutes regardless of model count.
- **Graceful degradation.** If 1 of 4 models fails, synthesis proceeds with 3 results. Error files document what went wrong.
- **`.env` for API keys.** The Anthropic API key must NOT be a shell env var (conflicts with Claude Code OAuth). All keys are loaded from `.env` using python-dotenv.
