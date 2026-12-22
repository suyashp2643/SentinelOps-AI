# SentinelOps AI

**Evidence-led incident correlation and controlled recovery for small SRE teams.**

SentinelOps ingests operational events, groups related symptoms, retrieves a matching runbook, and guides an operator through an approval-gated *simulated* recovery followed by health verification.

## What it demonstrates

- Event ingestion with service, source, severity, timestamp and correlation key.
- Time-window correlation of events into incidents.
- Deterministic runbook retrieval and evidence-linked diagnosis.
- Optional OpenAI-compatible LLM explanation (advisory only).
- Allow-listed remediation actions with expiring, single-use approval tokens.
- Post-action health verification and Prometheus metrics.
- FastAPI, Pydantic, pytest and GitHub Actions.

## Quick start

```bash
python -m venv .venv
# Windows: .venv\\Scripts\\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Open http://127.0.0.1:8000/docs.

## Demo flow

1. POST an event to `/events` (repeat with the same service and correlation key).
2. Inspect `/incidents` and `/incidents/{id}/diagnosis`.
3. POST the evidence-backed recommended action to `/incidents/{id}/remediation/approve`.
4. Use the returned token with `/incidents/{id}/remediation/execute`.
5. Verify the outcome with `/incidents/{id}/verify`.
6. Inspect `/metrics`.

Example event:

```json
{
  "service": "auth-api",
  "source": "prometheus",
  "event_type": "http_5xx",
  "severity": "critical",
  "message": "API HTTP 500 errors from upstream dependency",
  "correlation_key": "auth-prod-demo"
}
```

## Optional LLM explanation

Set `LLM_BASE_URL`, `LLM_API_KEY` and `LLM_MODEL` for an OpenAI-compatible chat-completions endpoint. The deterministic diagnosis remains available without an LLM. LLM output cannot approve or execute actions.

## Tests

```bash
pytest -q
```

## Safety and scope

This is a portfolio reference implementation. Remediation is simulated in memory; no shell commands, production systems or external infrastructure are modified. Event and incident state is also in memory and resets when the process restarts. Before real deployment, add persistent storage, authentication and authorization, tenant isolation, durable audit logging, secrets management, ITSM/change integration, concurrency controls and security review.

## Architecture

```text
Monitoring / logs / synthetic checks
              |
          POST /events
              |
       Correlation engine
              |
       Incident evidence
              |
    Deterministic diagnosis ---- Optional LLM explanation
              |
       Runbook recommendation
              |
     Human approval + token
              |
       Simulated action
              |
       Health verification
```

## License

MIT
