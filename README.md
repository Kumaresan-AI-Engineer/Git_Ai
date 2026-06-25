# git-ai

> AI-powered [Conventional Commit](https://www.conventionalcommits.org/) message
> generator for your terminal. Stage your changes, run one command, and get a
> clean, consistent commit message — every time.

`git-ai` reads your staged diff, learns your repository's commit style, and uses
Google Gemini to draft a high-quality commit message. You stay in control:
review, edit, regenerate, or commit with a single keystroke.

---

## ✨ Features

- **Conventional Commits** — `type(scope): summary` with an optional body and
  automatic `BREAKING CHANGE:` detection.
- **Repository-aware** — learns from your last 100 commits and mirrors the
  existing style and scope vocabulary.
- **Automatic scope inference** — derives the scope from the files you changed.
- **Beautiful TUI** — Rich-powered banner, spinner, syntax-highlighted diff
  summary, and a clean review panel.
- **Interactive workflow** — `[Y]` commit · `[E]` edit · `[R]` regenerate ·
  `[C]` cancel.
- **Pluggable providers** — Gemini today; OpenAI, Claude, and Ollama are
  designed for via a clean provider interface.
- **Friendly errors** — every failure (no repo, nothing staged, bad API key,
  timeout) comes with a clear message and a hint.

---

## 📦 Installation

Requires **Python 3.12+** and **git** on your `PATH`.

```bash
# From source (editable install)
git clone https://github.com/your-org/git-ai.git
cd git-ai
pip install -e .
```

This installs the `git-ai` command.

> 💡 Prefer an isolated install? Use [`pipx`](https://pipx.pypa.io/):
> `pipx install .`

---

## ⚙️ Configuration

Copy the example file and add your Gemini API key:

```bash
cp .env.example .env
```

```dotenv
# .env
GEMINI_API_KEY=your_api_key_here
PROVIDER=gemini
```

Get a free API key from
[Google AI Studio](https://aistudio.google.com/app/apikey).

| Variable                    | Default            | Description                                |
| --------------------------- | ------------------ | ------------------------------------------ |
| `GEMINI_API_KEY`            | _(required)_       | Your Google Gemini API key.                |
| `PROVIDER`                  | `gemini`           | Active provider.                           |
| `GIT_AI_MODEL`              | `gemini-2.5-flash` | Model identifier.                          |
| `GIT_AI_TEMPERATURE`        | `0.4`              | Sampling temperature.                      |
| `GIT_AI_MAX_OUTPUT_TOKENS`  | `1024`             | Max tokens returned.                       |
| `GIT_AI_REQUEST_TIMEOUT`    | `30`               | Per-request timeout (seconds).             |
| `GIT_AI_HISTORY_LIMIT`      | `100`              | Commits inspected for style learning.      |
| `GIT_AI_MAX_DIFF_CHARS`     | `12000`            | Max diff characters sent to the model.     |
| `GIT_AI_LOG_LEVEL`          | `WARNING`          | Logging verbosity.                         |

Environment variables always override values in `.env`.

---

## 🚀 Usage

Stage the changes you want to commit, then run:

```bash
git add .
git-ai commit
```

You'll see a summary of the staged changes and a proposed commit message:

```
╭──────────────────────────────────────────────╮
│ Proposed commit message                        │
│                                                │
│ feat(auth): add JWT refresh token support      │
│                                                │
│ - issue refresh tokens on successful login     │
│ - rotate access tokens without re-authenticating│
╰──────────────────────────────────────────────╯

What would you like to do?
  [Y] Commit   [E] Edit   [R] Regenerate   [C] Cancel
```

### Options

```bash
git-ai commit [OPTIONS]

  -y, --yes           Commit the first generated message without prompting.
      --dry-run       Generate and display a message but do not commit.
      --show-diff     Display the full staged diff before generating.
      --no-history    Do not learn the repository's commit style.
      --model TEXT    Override the model name.
      --provider TEXT Override the AI provider.
  -C, --path PATH     Path to the git repository (defaults to cwd).
  -v, --verbose       Enable verbose logging.

git-ai --version      Show the version and exit.
```

### Examples

```bash
# Generate and commit in one shot (great for scripts/CI)
git-ai commit --yes

# Preview a message without committing
git-ai commit --dry-run

# Review the full diff first, and ignore prior commit style
git-ai commit --show-diff --no-history
```

---

## 🖼️ Screenshots

> _Placeholders — drop your own captures in `docs/`._

| Welcome & diff summary            | Proposed commit panel                   |
| --------------------------------- | --------------------------------------- |
| ![banner](docs/screenshot-banner.png) | ![commit](docs/screenshot-commit.png) |

---

## 🧱 Architecture

`git-ai` follows Clean Architecture and SOLID principles. Each layer depends
only on abstractions of the layer beneath it.

```
git_ai/
├── cli.py            # Typer commands + interaction loop (composition root)
├── main.py           # console-script entry point
├── services/         # CommitService — use-case orchestration (no I/O)
├── ai/               # AIProvider interface, Gemini impl, PromptBuilder
├── git/              # GitRunner + focused readers (status/reader/history/commit)
├── ui/               # ConsoleUI — all Rich rendering
├── models/           # pure domain value objects (GitContext, CommitMessage)
├── config/           # pydantic-settings configuration
├── utils/            # typed error hierarchy + logging
└── prompts/          # packaged system-prompt template
```

- **Dependency Inversion** — the service depends on the `AIProvider` interface,
  not on Gemini. A `build_provider` factory selects the implementation.
- **Single Responsibility** — each git class wraps exactly one concern.
- **Open/Closed** — adding a provider is a new class plus one factory branch.
- **Testability** — the service performs no terminal I/O, so it is fully
  unit-testable with stubbed runners and providers.

---

## 🛠️ Development setup

```bash
# Install with dev dependencies
pip install -e ".[dev]"

# Run the test suite
pytest

# With coverage
pytest --cov=git_ai

# Lint & type-check
ruff check .
mypy git_ai
```

The tests are fully offline: the git layer is driven by a stub runner and the
Gemini SDK is replaced with fakes, so no API key or network is required.

---

## 🗺️ Roadmap

- [ ] OpenAI provider
- [ ] Anthropic Claude provider
- [ ] Local models via Ollama
- [ ] `git-ai install-hook` — optional `prepare-commit-msg` hook
- [ ] Commit message linting / validation against a configurable ruleset
- [ ] Multi-language commit summaries
- [ ] Per-repository config file (`.git-ai.toml`)

---

## 📄 License

MIT — see [`LICENSE`](LICENSE).
