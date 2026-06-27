# CLAUDE.md — voice-of-agents

**Read [`AGENTS.md`](AGENTS.md) first.** It is the single source of truth — the
4-stage synthetic-research → live-eval architecture, the exact house conventions to
match, the full `voa` CLI surface, the "how to add X" recipes, and the **Demo /
staged surfaces** table.

Claude-specific reminders:
- Green before commit: `python -m pytest tests/unit -q` (360 offline) + `ruff check src tests`.
- **Never instantiate `AsyncAnthropic` directly** — use `research/client.py::get_async_client()`.
- `_DEFAULT_MODEL = "claude-opus-4-7"` is intentional — do not "upgrade" it as a drive-by.
- The synthetic-data notice is non-suppressible by design — don't add a flag to silence it.
- Match the model idiom of the dir you edit: Pydantic v2 in `core/`+`research/`, `@dataclass` in `eval/`.
