# Recall notices

When a rule changes, can a record of which rules shaped each merged change find
affected code that search misses? Plan, decision rules and predictions, written
first: [PREDICTIONS.md](PREDICTIONS.md).

**Status: built and checked without a model. The pilot has not run yet.**

| File | What it is |
|---|---|
| `recall_world.py` | Rules, the 40 changes with hidden checks, older code, background |
| `recall_server.py` | Company memory for stage 1: five best matches by word overlap |
| `recall_worker.py` | One agent task in the signed-in Claude Code, file tools only |
| `recall_pilot.py` | Prepare, run with a spending limit, score |

```bash
python recall_pilot.py prepare OUT
python recall_pilot.py run OUT --worker '["/abs/python", "/abs/recall_worker.py", "/abs/claude"]' \
    --max-usd 14 --jobs 3
python recall_pilot.py score OUT
```

`run` calls a paid model. One pilot of up to $15 was approved on 2026-12-31.
