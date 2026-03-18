#!/usr/bin/env python3
"""
Multi-Model Research Pipeline Orchestrator

Dispatches research prompts to multiple AI models in parallel,
collects results, and optionally synthesizes findings.

Usage:
    python research_orchestrator.py dispatch --prompt <path> --inbox <path>
    python research_orchestrator.py synthesize --inbox <path> --outbox <path> --topic <topic>
    python research_orchestrator.py run --prompt <path> --inbox <path> --outbox <path>
"""

import argparse
import asyncio
import os
import re
import sys
import time
from datetime import date
from pathlib import Path

import httpx
import yaml
from dotenv import load_dotenv

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

DEFAULT_CONFIG = "config.yaml"
DEFAULT_TIMEOUT = 300
DEFAULT_MAX_TOKENS = 16000
TEMPLATE_DIR = Path(__file__).parent / "templates"


def load_config(config_path: str | None) -> dict:
    """Load YAML config, falling back to config.yaml in repo root."""
    path = Path(config_path) if config_path else Path(__file__).parent / DEFAULT_CONFIG
    if not path.exists():
        print(f"[WARN] Config not found at {path}, using defaults.")
        return {"models": {}, "pipeline": {}, "output": {}}
    with open(path) as f:
        return yaml.safe_load(f) or {}


def get_api_key(model_cfg: dict) -> str | None:
    """Get API key from .env (via python-dotenv) or shell environment."""
    env_var = model_cfg.get("api_key_env")
    if not env_var:
        return None
    return os.environ.get(env_var)


def slugify(text: str) -> str:
    """Convert text to a filename-safe slug."""
    slug = re.sub(r"[^\w\s-]", "", text.lower())
    return re.sub(r"[\s_]+", "-", slug).strip("-")


# ---------------------------------------------------------------------------
# Model Dispatch Functions
# ---------------------------------------------------------------------------

async def call_anthropic(prompt: str, cfg: dict, api_key: str, timeout: int) -> dict:
    """Call Anthropic Claude API."""
    model = cfg.get("model", "claude-sonnet-4-20250514")
    max_tokens = cfg.get("max_tokens", DEFAULT_MAX_TOKENS)

    headers = {
        "x-api-key": api_key,
        "anthropic-version": "2023-06-01",
        "content-type": "application/json",
    }

    body = {
        "model": model,
        "max_tokens": max_tokens,
        "messages": [{"role": "user", "content": prompt}],
    }

    # Enable web search if configured
    if cfg.get("web_search"):
        body["tools"] = [{"type": "web_search_20250305"}]

    async with httpx.AsyncClient(timeout=timeout) as client:
        resp = await client.post(
            "https://api.anthropic.com/v1/messages",
            headers=headers,
            json=body,
        )
        resp.raise_for_status()
        data = resp.json()

    # Extract text from content blocks
    text_parts = []
    for block in data.get("content", []):
        if block.get("type") == "text":
            text_parts.append(block["text"])
    text = "\n\n".join(text_parts)

    usage = data.get("usage", {})
    tokens = usage.get("input_tokens", 0) + usage.get("output_tokens", 0)

    return {"text": text, "tokens_used": tokens, "model": model}


async def call_openai(prompt: str, cfg: dict, api_key: str, timeout: int) -> dict:
    """Call OpenAI API."""
    model = cfg.get("model", "gpt-4o")
    max_tokens = cfg.get("max_tokens", DEFAULT_MAX_TOKENS)

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }

    body = {
        "model": model,
        "max_completion_tokens": max_tokens,
        "input": prompt,
    }

    # Enable web search if configured
    if cfg.get("web_search"):
        body["tools"] = [{"type": "web_search_preview"}]

    async with httpx.AsyncClient(timeout=timeout) as client:
        resp = await client.post(
            "https://api.openai.com/v1/responses",
            headers=headers,
            json=body,
        )
        resp.raise_for_status()
        data = resp.json()

    # Extract text from output
    text_parts = []
    for item in data.get("output", []):
        if item.get("type") == "message":
            for block in item.get("content", []):
                if block.get("type") == "output_text":
                    text_parts.append(block["text"])
    text = "\n\n".join(text_parts)

    usage = data.get("usage", {})
    tokens = usage.get("input_tokens", 0) + usage.get("output_tokens", 0)

    return {"text": text, "tokens_used": tokens, "model": model}


async def call_gemini(prompt: str, cfg: dict, api_key: str, timeout: int) -> dict:
    """Call Google Gemini API."""
    model = cfg.get("model", "gemini-2.5-pro")
    max_tokens = cfg.get("max_tokens", DEFAULT_MAX_TOKENS)

    headers = {
        "Content-Type": "application/json",
    }

    body = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"maxOutputTokens": max_tokens},
    }

    # Enable Google Search grounding if configured
    if cfg.get("grounding"):
        body["tools"] = [{"google_search": {}}]

    url = (
        f"https://generativelanguage.googleapis.com/v1beta/models/{model}"
        f":generateContent"
    )

    async with httpx.AsyncClient(timeout=timeout) as client:
        resp = await client.post(
            url, headers=headers, json=body, params={"key": api_key}
        )
        resp.raise_for_status()
        data = resp.json()

    # Extract text from candidates
    text_parts = []
    for candidate in data.get("candidates", []):
        content = candidate.get("content", {})
        for part in content.get("parts", []):
            if "text" in part:
                text_parts.append(part["text"])
    text = "\n\n".join(text_parts)

    usage = data.get("usageMetadata", {})
    tokens = usage.get("totalTokenCount", 0)

    return {"text": text, "tokens_used": tokens, "model": model}


async def call_ollama(prompt: str, cfg: dict, api_key: str | None, timeout: int) -> dict:
    """Call Ollama-compatible API (local or cloud)."""
    model = cfg.get("model", "deepseek-r1:70b")
    base_url = cfg.get("base_url", "http://localhost:11434")

    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"

    body = {
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "stream": False,
    }

    async with httpx.AsyncClient(timeout=timeout) as client:
        resp = await client.post(
            f"{base_url}/api/chat",
            headers=headers,
            json=body,
        )
        resp.raise_for_status()
        data = resp.json()

    text = data.get("message", {}).get("content", "")
    tokens = data.get("eval_count", 0) + data.get("prompt_eval_count", 0)

    return {"text": text, "tokens_used": tokens, "model": model}


# Map provider names to their dispatch functions
PROVIDERS = {
    "anthropic": call_anthropic,
    "openai": call_openai,
    "gemini": call_gemini,
    "ollama": call_ollama,
    "ollama_cloud": call_ollama,
}


# ---------------------------------------------------------------------------
# Dispatch
# ---------------------------------------------------------------------------

async def dispatch_to_model(
    provider: str, prompt: str, cfg: dict, timeout: int, retries: int
) -> dict:
    """Dispatch prompt to a single model with retry logic."""
    api_key = get_api_key(cfg)
    call_fn = PROVIDERS.get(provider)
    if not call_fn:
        return {"status": "error", "error": f"Unknown provider: {provider}", "model": provider}

    for attempt in range(1 + retries):
        try:
            start = time.time()
            result = await call_fn(prompt, cfg, api_key, timeout)
            duration = round(time.time() - start, 1)
            return {
                "status": "complete",
                "model": result["model"],
                "provider": provider,
                "text": result["text"],
                "tokens_used": result["tokens_used"],
                "duration_seconds": duration,
            }
        except httpx.HTTPStatusError as e:
            error_msg = f"HTTP {e.response.status_code}: {e.response.text[:200]}"
            # Sanitize any leaked API keys from error messages
            if api_key:
                error_msg = error_msg.replace(api_key, "***")
        except httpx.TimeoutException:
            error_msg = f"Timeout after {timeout}s"
        except Exception as e:
            error_msg = str(e)
            if api_key:
                error_msg = error_msg.replace(api_key, "***")

        if attempt < retries:
            print(f"  [RETRY] {provider} attempt {attempt + 1} failed: {error_msg}")
            await asyncio.sleep(2)

    return {
        "status": "error",
        "error": error_msg,
        "model": cfg.get("model", provider),
        "provider": provider,
    }


async def dispatch_all(prompt: str, config: dict) -> list[dict]:
    """Dispatch prompt to all enabled models in parallel."""
    models_cfg = config.get("models", {})
    pipeline_cfg = config.get("pipeline", {})
    timeout = pipeline_cfg.get("timeout_seconds", DEFAULT_TIMEOUT)
    retries = pipeline_cfg.get("retry_on_failure", 1)
    parallel = pipeline_cfg.get("parallel", True)

    enabled = {k: v for k, v in models_cfg.items() if v.get("enabled", False)}
    if not enabled:
        print("[ERROR] No models enabled in config.")
        return []

    print(f"[DISPATCH] Sending prompt to {len(enabled)} models: {', '.join(enabled.keys())}")

    if parallel:
        tasks = [
            dispatch_to_model(provider, prompt, cfg, timeout, retries)
            for provider, cfg in enabled.items()
        ]
        results = await asyncio.gather(*tasks)
    else:
        results = []
        for provider, cfg in enabled.items():
            result = await dispatch_to_model(provider, prompt, cfg, timeout, retries)
            results.append(result)

    return list(results)


# ---------------------------------------------------------------------------
# File I/O
# ---------------------------------------------------------------------------

def save_result(result: dict, topic: str, inbox: Path) -> Path:
    """Save a model result to the inbox as a markdown file with frontmatter."""
    today = date.today().isoformat()
    model_slug = slugify(result.get("model", result.get("provider", "unknown")))
    topic_slug = slugify(topic)
    filename = f"{model_slug}-{topic_slug}-{today}.md"
    filepath = inbox / filename

    if result["status"] == "complete":
        frontmatter = (
            f"---\n"
            f"model: {result['model']}\n"
            f"provider: {result.get('provider', 'unknown')}\n"
            f"topic: {topic}\n"
            f"date: {today}\n"
            f"tokens_used: {result.get('tokens_used', 0)}\n"
            f"duration_seconds: {result.get('duration_seconds', 0)}\n"
            f"status: complete\n"
            f"---\n\n"
        )
        content = frontmatter + result["text"]
    else:
        content = (
            f"---\n"
            f"model: {result.get('model', result.get('provider', 'unknown'))}\n"
            f"provider: {result.get('provider', 'unknown')}\n"
            f"topic: {topic}\n"
            f"date: {today}\n"
            f"status: error\n"
            f"error: \"{result.get('error', 'Unknown error')}\"\n"
            f"---\n"
        )

    filepath.write_text(content)
    status_icon = "✓" if result["status"] == "complete" else "✗"
    print(f"  [{status_icon}] {result.get('model', result.get('provider'))}: {filepath.name}")
    return filepath


def load_inbox_results(inbox: Path, topic: str | None = None) -> list[dict]:
    """Load all result files from the inbox, optionally filtering by topic."""
    results = []
    for f in sorted(inbox.glob("*.md")):
        text = f.read_text()
        # Parse frontmatter
        if text.startswith("---"):
            parts = text.split("---", 2)
            if len(parts) >= 3:
                try:
                    meta = yaml.safe_load(parts[1])
                except yaml.YAMLError:
                    meta = {}
                body = parts[2].strip()
            else:
                meta, body = {}, text
        else:
            meta, body = {}, text

        if meta.get("status") == "error":
            continue

        if topic and meta.get("topic", "").lower() != topic.lower():
            continue

        results.append({"meta": meta, "body": body, "filename": f.name, "path": f})

    return results


# ---------------------------------------------------------------------------
# Synthesis
# ---------------------------------------------------------------------------

def build_synthesis_prompt(results: list[dict], topic: str) -> str:
    """Build a synthesis prompt from the template and collected results."""
    template_path = TEMPLATE_DIR / "synthesis-framework.md"
    if template_path.exists():
        template = template_path.read_text()
    else:
        template = (
            "# Cross-Model Research Synthesis: {{TOPIC}}\n\n"
            "Synthesize the following {{NUM_MODELS}} research reports.\n\n"
            "{{MODEL_LIST_WITH_FILENAMES}}\n\n"
            "{{RESULTS}}\n"
        )

    model_list = "\n".join(
        f"- **{r['meta'].get('model', 'unknown')}** — `{r['filename']}`"
        for r in results
    )

    results_text = ""
    for r in results:
        model = r["meta"].get("model", "unknown")
        results_text += f"\n\n---\n## Report from: {model}\n_Source: {r['filename']}_\n\n{r['body']}"

    prompt = template
    prompt = prompt.replace("{{TOPIC}}", topic)
    prompt = prompt.replace("{{NUM_MODELS}}", str(len(results)))
    prompt = prompt.replace("{{MODEL_LIST_WITH_FILENAMES}}", model_list)
    prompt = prompt.replace("{{RESULTS}}", results_text)

    return prompt


async def run_synthesis(
    results: list[dict], topic: str, config: dict, outbox: Path
) -> Path | None:
    """Run the synthesis step — call the synthesis model with collected results."""
    output_cfg = config.get("output", {})
    synthesis_model_name = output_cfg.get("synthesis_model", "claude-sonnet-4-20250514")
    models_cfg = config.get("models", {})
    pipeline_cfg = config.get("pipeline", {})
    timeout = pipeline_cfg.get("timeout_seconds", DEFAULT_TIMEOUT)

    prompt = build_synthesis_prompt(results, topic)

    # Find which provider to use for synthesis
    synthesis_provider = None
    synthesis_cfg = None
    for provider, cfg in models_cfg.items():
        if cfg.get("model") == synthesis_model_name:
            synthesis_provider = provider
            synthesis_cfg = dict(cfg)
            break

    if not synthesis_provider:
        # Default to anthropic if synthesis model not found in config
        synthesis_provider = "anthropic"
        synthesis_cfg = {
            "model": synthesis_model_name,
            "api_key_env": "ANTHROPIC_API_KEY",
            "max_tokens": 16000,
        }

    # Override max_tokens for synthesis — responses can be long
    synthesis_cfg["max_tokens"] = max(synthesis_cfg.get("max_tokens", 16000), 16000)

    print(f"\n[SYNTHESIS] Using {synthesis_model_name} via {synthesis_provider}...")
    result = await dispatch_to_model(synthesis_provider, prompt, synthesis_cfg, timeout, retries=1)

    if result["status"] != "complete":
        print(f"[ERROR] Synthesis failed: {result.get('error')}")
        return None

    # Save synthesis
    today = date.today().isoformat()
    topic_slug = slugify(topic)
    filename = f"SYNTHESIS-{topic_slug}-{today}.md"
    filepath = outbox / filename

    frontmatter = (
        f"---\n"
        f"type: synthesis\n"
        f"topic: {topic}\n"
        f"date: {today}\n"
        f"models_synthesized: [{', '.join(r['meta'].get('model', '?') for r in results)}]\n"
        f"synthesis_model: {synthesis_model_name}\n"
        f"source_count: {len(results)}\n"
        f"---\n\n"
    )

    filepath.write_text(frontmatter + result["text"])
    print(f"[DONE] Synthesis saved: {filepath}")
    return filepath


# ---------------------------------------------------------------------------
# CLI Commands
# ---------------------------------------------------------------------------

def extract_topic_from_prompt(prompt_path: Path) -> str:
    """Try to extract a topic from the prompt file's name or content."""
    # Try filename first: PROMPT-Some-Topic-2026-03-18.md → Some Topic
    name = prompt_path.stem
    name = re.sub(r"^PROMPT-", "", name, flags=re.IGNORECASE)
    name = re.sub(r"-\d{4}-\d{2}-\d{2}$", "", name)
    if name:
        return name.replace("-", " ").strip()
    return "Research"


async def cmd_dispatch(args, config):
    """Handle 'dispatch' command."""
    prompt_path = Path(args.prompt)
    inbox = Path(args.inbox)
    inbox.mkdir(parents=True, exist_ok=True)

    if not prompt_path.exists():
        print(f"[ERROR] Prompt file not found: {prompt_path}")
        sys.exit(1)

    prompt_text = prompt_path.read_text()
    topic = args.topic or extract_topic_from_prompt(prompt_path)

    print(f"[PIPELINE] Topic: {topic}")
    print(f"[PIPELINE] Prompt: {prompt_path}")
    print(f"[PIPELINE] Inbox: {inbox}\n")

    results = await dispatch_all(prompt_text, config)
    for r in results:
        save_result(r, topic, inbox)

    complete = sum(1 for r in results if r["status"] == "complete")
    print(f"\n[RESULTS] {complete}/{len(results)} models responded successfully.")
    return results


async def cmd_synthesize(args, config):
    """Handle 'synthesize' command."""
    inbox = Path(args.inbox)
    outbox = Path(args.outbox)
    outbox.mkdir(parents=True, exist_ok=True)

    if not inbox.exists():
        print(f"[ERROR] Inbox not found: {inbox}")
        sys.exit(1)

    topic = args.topic
    if not topic:
        print("[ERROR] --topic is required for synthesis.")
        sys.exit(1)

    results = load_inbox_results(inbox, topic)
    if not results:
        print(f"[ERROR] No results found in {inbox} for topic '{topic}'.")
        sys.exit(1)

    print(f"[SYNTHESIS] Found {len(results)} results for '{topic}':")
    for r in results:
        print(f"  - {r['meta'].get('model', 'unknown')}: {r['filename']}")

    return await run_synthesis(results, topic, config, outbox)


async def cmd_run(args, config):
    """Handle 'run' command — full pipeline (dispatch + synthesize)."""
    # Dispatch
    results = await cmd_dispatch(args, config)

    complete = [r for r in results if r["status"] == "complete"]
    if not complete:
        print("[ERROR] No models returned results. Cannot synthesize.")
        sys.exit(1)

    # Synthesize
    outbox = Path(args.outbox)
    outbox.mkdir(parents=True, exist_ok=True)
    topic = args.topic or extract_topic_from_prompt(Path(args.prompt))

    inbox_results = load_inbox_results(Path(args.inbox), topic)
    synthesis_path = await run_synthesis(inbox_results, topic, config, outbox)

    if synthesis_path:
        print(f"\n[PIPELINE COMPLETE] Synthesis at: {synthesis_path}")
    else:
        print("\n[PIPELINE] Dispatch complete but synthesis failed.")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    # Load .env from repo root (critical for Anthropic key — avoids CC OAuth conflict)
    env_path = Path(__file__).parent / ".env"
    load_dotenv(env_path, override=True)

    parser = argparse.ArgumentParser(
        description="Multi-Model Research Pipeline Orchestrator"
    )
    parser.add_argument(
        "--config", default=None,
        help=f"Path to config YAML (default: {DEFAULT_CONFIG} in repo root)"
    )

    subparsers = parser.add_subparsers(dest="command", required=True)

    # dispatch
    p_dispatch = subparsers.add_parser("dispatch", help="Dispatch prompt to all models")
    p_dispatch.add_argument("--prompt", required=True, help="Path to research prompt file")
    p_dispatch.add_argument("--inbox", required=True, help="Directory to save raw results")
    p_dispatch.add_argument("--topic", default=None, help="Research topic (auto-detected from filename if omitted)")

    # synthesize
    p_synth = subparsers.add_parser("synthesize", help="Synthesize results from inbox")
    p_synth.add_argument("--inbox", required=True, help="Directory with raw model results")
    p_synth.add_argument("--outbox", required=True, help="Directory for synthesis output")
    p_synth.add_argument("--topic", required=True, help="Topic to synthesize")

    # run (dispatch + synthesize)
    p_run = subparsers.add_parser("run", help="Full pipeline: dispatch + synthesize")
    p_run.add_argument("--prompt", required=True, help="Path to research prompt file")
    p_run.add_argument("--inbox", required=True, help="Directory to save raw results")
    p_run.add_argument("--outbox", required=True, help="Directory for synthesis output")
    p_run.add_argument("--topic", default=None, help="Research topic (auto-detected from filename if omitted)")

    args = parser.parse_args()
    config = load_config(args.config)

    commands = {
        "dispatch": cmd_dispatch,
        "synthesize": cmd_synthesize,
        "run": cmd_run,
    }

    asyncio.run(commands[args.command](args, config))


if __name__ == "__main__":
    main()
