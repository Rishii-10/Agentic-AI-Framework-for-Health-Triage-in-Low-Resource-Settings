# Beyond Triage / Rural Health Triage POC

All project documentation is in [`docs/`](docs/README.md).

| Document | What it covers |
|---|---|
| [`docs/README.md`](docs/README.md) | Project overview, architecture diagrams, implementation status |
| [`triage-poc/rule_engine_design_final.md`](triage-poc/rule_engine_design_final.md) | Rule engine: CP gate, AHP scorer, adaptive follow-up, validation results |
| [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) | System-wide architecture and repository structure |
| [`docs/AGENT1_README.md`](docs/AGENT1_README.md) | Agent 1 LLM extraction layer deep-dive |

## Quick start

```
cd triage-poc
./.venv/bin/python -m pytest tests/ -v
```

The app (`python -m streamlit run triage-poc/streamlit_app.py`) first asks for a role and a password: set `APP_LOGIN_PASSWORD` in `.env`. `triage-poc/.env.example` lists every setting, including the optional road-routing and SMS keys.
