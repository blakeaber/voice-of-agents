# AGENTS.md — voice-of-agents

The agent entrypoint for this repo. Read this first; it is the single source of
truth for how voice-of-agents is built and how to work in it.

---

## What it is

**voice-of-agents** (`voa`, v0.1.0, MIT) turns market research into validated product
workflows via **synthetic agentic personas**. A 4-stage Claude pipeline (subjects →
personas → workflows → journey redesign) generates typed personas from a research
question, then **seeds them into a live browser vision-agent eval** that drives your
real product and reports where those personas fail to adopt it.

Its worldview is enforced, not advisory: **synthetic data is a hypothesis, not a
finding.** Every run emits a non-suppressible `SYNTHETIC-DATA-NOTICE.md`.

Pure Python (≥3.11), Click CLI (`voa`), Pydantic v2 + Anthropic + Playwright.

## Flow at a glance

```
research_question
   ▼  research/pipeline.py::run_full_pipeline  (resume-safe; persists session per stage)
Stage 1 hypotheses + 2D sampling frame
   ▼  parallel subjects (asyncio.gather)        SubjectRecord
Stage 2 personas                                UXWPersonaSidecar / UXWTaskCard
   ▼
Stage 3 workflows                               EpisodeRecord / PWMWorkflow
   ▼
Stage 4 journey redesign                        JourneyRedesignOutput
   ▼  research/bridge.py  (UXWPersonaSidecar -> core.Persona)
eval/ live browser vision loop (Playwright + Claude) drives the real product at
      localhost:3000 and scores adoption per persona.
External: Anthropic Claude only (model default claude-opus-4-7).
```

## Module map

| Path | Role | Key files / symbols |
|---|---|---|
| `src/voice_of_agents/core/` | Canonical domain models, shared by design + eval. | `persona.py::Persona` (**single source of truth**), `VoiceProfile`, `pain.py` (`PainPoint`/`PainTheme`), `backlog.py::BacklogItem`, `capability.py`, `enums.py` (`Tier`/`Segment`/`ValidationStatus`), `io.py` |
| `src/voice_of_agents/research/` | The 4-stage synthetic pipeline; **sole owner of the Anthropic client.** | `client.py::get_async_client()` (the ONLY client factory) + `get_template_env()`, `config.py::ResearchConfig`, `models.py` (stage contracts), `pipeline.py::run_full_pipeline`, stage runners `product_research.py`/`personas_from_research.py`/`workflows_from_interviews.py`/`journey_redesign.py`, `bridge.py`, `session.py`, `replay.py`, `cost.py`, `notice.py`, `quick.py`, `prompts/*.j2` |
| `src/voice_of_agents/design/` | Persona/workflow authoring + gap analysis. | `persona_pipeline.py`, `workflow_pipeline.py`, `gap_analysis.py`, `validators.py`, `prompts.py` |
| `src/voice_of_agents/eval/` | Live browser eval. | `browser.py` (async Playwright + Claude vision explorer), `phase1..phase5_*.py`, `config.py::VoAConfig`, `seed.py`, `bridge.py`, `api.py`, `diff.py`, `migrate.py` |
| `src/voice_of_agents/cli/` | Click CLI (`voa`). | `main.py` (assembles groups `design`/`eval`/`bridge`/`research`/`doctor`) |
| `examples/` | 4 runnable scenarios. | `solo-founder/`, `product-engineer/`, `dx-practitioner/` (README + `research-config.yaml` + `run.sh`), `eval-harness/` |
| `demo/multi-agent-adoption/` | A full recorded end-to-end run (21 files). | `00-DEMO-INDEX.md` → config → decision report → seeded personas → exploration/eval YAMLs → focus-group → backlog |
| `tests/` | pytest `{unit,integration,e2e}`. | `conftest.py` (Persona fixtures maria/rachel/james) |

## Conventions (match these exactly)

- **LLM client injection — never instantiate `AsyncAnthropic` directly.** `research/client.py::get_async_client()` is the sole factory ("All research functions call this factory"). Stage runners take `client: Optional[AsyncAnthropic] = None` + `model: str`; calls read `response.content[0].text`. Missing key raises `EnvironmentError` with the export hint.
- **`_DEFAULT_MODEL = "claude-opus-4-7"`** (config default too). This is **not** the latest id — **preserve it, don't "upgrade"** it as a drive-by.
- **Two model idioms — do not mix.** `core/` and `research/` use **Pydantic v2** `BaseModel` with `@model_validator(mode="after")` enforcing invariants (e.g. `UXWPersonaSidecar.min_two_subjects` ≥2, `ProductResearchInput.slug_max_six_words`). `eval/` (`config.py`, `browser.py`) uses **`@dataclass`**. Match the idiom of the dir you edit.
- **Epistemic framing is enforced in code.** `research/notice.py::SyntheticDataNotice` + `write_notice()` always emit `SYNTHETIC-DATA-NOTICE.md` ("treat every finding as a hypothesis to validate"); README: *"There is no option to suppress it."* `ResearchConfig.validate_before_run()` rejects market-description questions (prevents pre-biased sampling). Do not add a suppression flag.
- **Prompts are Jinja2 `.j2`** under `research/prompts/` (loaded via `get_template_env()`, `trim_blocks`/`lstrip_blocks`); shared sections in `_partials/` via `{% include %}`. Add prompts as templates, not inline strings.
- **LLM output is fenced YAML**, parsed via `_extract_yaml_block()` + `yaml.safe_load` with defensive defaults — never raise on a single bad subject.
- **Async + `*_sync` wrappers.** Public async fns ship an `asyncio.run` sync wrapper; parallelism via `asyncio.gather`. `eval/browser.py` is async Playwright.
- **Resume-safe pipeline:** each stage guarded by `is_stage_complete`; session persisted after every stage; on error `session.log_error(...)` + save then re-raise.
- **Logging:** library code uses stdlib `logging.getLogger(__name__)`; CLI/user output uses Rich `Console()`. **Don't `print`.**
- **Config:** `ResearchConfig` (Pydantic, `from_file/from_dict/from_plain_english`, `to_yaml`); `VoAConfig` (dataclass JSON). `cli/main.py` calls `load_dotenv(override=False)` (shell var wins) before subcommand imports.
- **Tests:** pytest `asyncio_mode = "auto"`, `testpaths=["tests"]`, layout `tests/{unit,integration,e2e}`. Fake the LLM with `MagicMock()` + `messages.create = AsyncMock(return_value=...)` shaped as `response.content[0].text` — never hit the network. Offline path = bundled cassette `fixtures/demo_result.yaml` via `replay.py`. ruff, `line-length=100`, `py311`.

## CLI surface

`pyproject.toml` installs the **`voa`** console script (`voice_of_agents.cli.main:cli`).

| Command | What it does |
|---|---|
| `voa doctor [--offline]` | Pre-flight: Python, API key, Playwright Chromium, disk (Rich table). |
| `voa research demo [--offline] [--save] [--model M]` | **Zero-key** showcase from the bundled cassette — the offline demo. |
| `voa research init` · `validate-config <f>` · `quickstart` | Scaffold / validate a research config. |
| `voa research run` | Run the full 4-stage pipeline (needs `ANTHROPIC_API_KEY`; `--dry-run` prints cost ~$0.06–$2.10). |
| `voa research status <session>` · `export <session> -o <out>` · `list-sessions <dir>` | Inspect / export / list sessions. |
| `voa bridge status` · `bridge sync-gaps <project>` | Research→eval bridge status / sync. |
| `voa eval init` · `migrate` · `import {personas,inventory}` · `phase1..phase5` · `run [--personas|--batch|--all]` | Seed + run the live browser eval (needs key + a target app at `localhost:3000` + Playwright). |
| `voa design init` · `persona {list,validate,generate-prompt,import}` · `workflow {list,generate-prompt,import}` · `analyze {gaps,coverage}` | Persona/workflow authoring + gap analysis. |

## How to add X

- **A research stage** → add a runner in `research/` (async, takes `client`+`model`), wire it into `pipeline.py::run_full_pipeline` behind an `is_stage_complete` guard, add its Pydantic contract to `models.py`, and a `.j2` prompt under `research/prompts/`.
- **A prompt** → a `.j2` template in `research/prompts/` (shared bits in `_partials/`), not an inline string.
- **An eval phase** → copy a `eval/phaseN_*.py`; register the `@eval_cli.command` in `cli/eval_cli.py`. Use `@dataclass` config (eval idiom).
- **A persona field** → extend `core/persona.py::Persona` (the SSOT); both design + eval consume it.

## Demo / staged surfaces (fidelity ground truth — READ before demoing)

| Surface | Status | Detail |
|---|---|---|
| `voa research demo --offline` | **real logic, cassette data** | Renders a bundled recorded result (`fixtures/demo_result.yaml`) — zero key, fresh clone, ~60s. Real findings/archetypes/scorecard, but the data is a fixture, not a live run. The **best low-risk reel**. |
| `voa doctor` | **LIVE, no network** | Real environment check. |
| `demo/multi-agent-adoption/` artifacts | **real recorded run** | A genuine end-to-end run captured to YAML/MD (0/4 would-pay, Trust 2/10, scored backlog). Static + readable. |
| `voa research run` / `quick_research_sync` | **LIVE** | Real Claude calls — needs `ANTHROPIC_API_KEY` (Claude only). |
| `voa eval run` | **LIVE** | Real Playwright + Claude vision loop — needs key **and** a running target app at `localhost:3000`. NOT a scripted Playwright run. |

## Testing & green-before-commit

```bash
python -m pytest tests/unit -q        # 360 offline unit tests (no network)
python -m pytest tests                 # + integration/e2e
ruff check src tests
```

## Docs index

[`README.md`](README.md) (comprehensive CLI + Python API) · [`docs/MANIFESTO.md`](docs/MANIFESTO.md) (synthetic data = hypothesis) · [`docs/BRIDGE-WORKFLOW.md`](docs/BRIDGE-WORKFLOW.md) · [`docs/DOCKER.md`](docs/DOCKER.md) · [`demo/multi-agent-adoption/00-DEMO-INDEX.md`](demo/multi-agent-adoption/00-DEMO-INDEX.md) · `examples/`.

<!-- agent-ready:baseline ba55dc3e51df6468e4308b4ca56a2904fd6766e8 2026-06-26 -->
