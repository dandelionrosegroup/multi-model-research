# Multi-Model Research Pipeline

A research automation tool for [Claude Code](https://docs.anthropic.com/en/docs/claude-code) that dispatches the same research prompt to multiple AI models in parallel, collects results, and synthesizes findings into a single decision-ready document.

## Why

Different AI models have different training data, different biases, and different strengths. A question asked to one model gets one perspective. The same question asked to four models — then cross-referenced — produces higher-confidence findings than any single model alone. This pipeline automates the tedious parts (dispatching, waiting, collecting) so you can focus on the analysis.

## Prerequisites

- Python 3.10+
- API keys for at least 2 of: Anthropic, OpenAI, Google Gemini
- [Claude Code](https://docs.anthropic.com/en/docs/claude-code) (optional but recommended — enables fire-and-forget workflow)

## Quick Start

```bash
# Clone
git clone https://github.com/yourusername/multi-model-research.git
cd multi-model-research

# Install dependencies
pip install -r requirements.txt

# Configure
cp config.example.yaml config.yaml
cp .env.example .env
# Edit .env with your API keys
# Edit config.yaml to enable/disable models

# Run
python research_orchestrator.py run \
  --prompt /path/to/your-prompt.md \
  --inbox ./inbox/ \
  --outbox ./output/
```

## Usage with Claude Code

The pipeline integrates with Claude Code via the `CLAUDE.md` file. After setup:

1. Write a research prompt (use `templates/research-prompt-template.md` as a starting point)
2. Tell Claude Code: "Run the research pipeline on this prompt"
3. Walk away — results land in your outbox as a synthesis document

For browser-only models (ChatGPT Deep Research, Gemini Deep Research), drop their outputs into the inbox manually, then run synthesis:

```bash
python research_orchestrator.py synthesize \
  --inbox ./inbox/ \
  --outbox ./output/ \
  --topic "Your Topic"
```

## Commands

| Command | Description |
|---------|-------------|
| `dispatch` | Fan out prompt to all enabled models, save raw results to inbox |
| `synthesize` | Read inbox results, produce cross-model synthesis |
| `run` | Full pipeline: dispatch + synthesize |

### Options

| Flag | Description |
|------|-------------|
| `--prompt` | Path to research prompt markdown file |
| `--inbox` | Directory for raw model outputs |
| `--outbox` | Directory for synthesis output |
| `--topic` | Research topic (auto-detected from prompt filename if omitted) |
| `--config` | Path to config YAML (default: `config.yaml` in repo root) |

## Adding a New Model

1. Write an `async def call_yourmodel()` function in `research_orchestrator.py` following the pattern of existing providers
2. Add it to the `PROVIDERS` dict
3. Add a config block in `config.yaml`

See [docs/MODELS.md](docs/MODELS.md) for supported models and setup details.

## Architecture

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for how the pipeline works internally.

## API Key Strategy

API keys are loaded from a `.env` file in the repo root using `python-dotenv`. This is intentional — setting `ANTHROPIC_API_KEY` as a shell environment variable conflicts with Claude Code's OAuth authentication. The `.env` file is gitignored and never committed.

## License

MIT — see [LICENSE](LICENSE).
