# replaydbg

Record an AI agent run once. Replay it deterministically. Step through the failure.

AI agents fail in ways that are hard to reproduce: the model answers differently, a tool times out, a network call returns something new. `replaydbg` writes every LLM call and tool call from a live run to a local JSONL trace. Replaying the trace runs your agent code again, but every call is answered from the recording, so the run is identical, including the failure.

No server, no account, no telemetry. Traces stay on your disk.

## Quick start

```bash
pip install -e .        # or just copy the replaydbg/ folder
python examples/flaky_agent.py
```

The demo agent's price tool times out about half the time. The script records one live run, then replays it and checks that the output matches.

## Use it in your agent

```python
from replaydbg import Tape, RECORD, REPLAY

def run_agent(tape, question):
    messages = [{"role": "user", "content": question}]
    plan = tape.call("llm", "plan", {"messages": messages},
                     lambda: my_model(messages))          # live call
    result = tape.call("tool", "search", {"q": plan["q"]},
                       lambda: my_search(plan["q"]))      # live call
    return tape.call("llm", "answer", {"context": result},
                     lambda: my_model_answer(result))

# 1. Record a live run (this is the run that failed in production)
with Tape("run.jsonl", RECORD) as tape:
    run_agent(tape, "What changed in Q3?")

# 2. Replay it as often as you like. No model or tool calls are made.
with Tape("run.jsonl", REPLAY) as tape:
    run_agent(tape, "What changed in Q3?")
    tape.assert_complete()
```

Each `tape.call(kind, name, request, fn)` takes:

- `kind`: `"llm"` or `"tool"`
- `name`: a label you choose, such as `"plan"` or `"search"`
- `request`: the JSON-serializable input. It is hashed, so a change to it is detected.
- `fn`: a zero-argument function that makes the live call. It runs only while recording.

## Adapter: no rewrite needed

If you'd rather not wrap each call by hand, decorate the functions instead:

```python
from replaydbg.adapters import traced

@traced(tape, "tool", request_from=lambda item: {"item": item})
def price_lookup(item):
    ...  # live call, recorded on the first run and replayed afterwards
```

## Vercel AI SDK (TypeScript)

For `ai` (Vercel AI SDK) projects, see [`js/`](js/README.md). It provides `replayMiddleware` for `wrapLanguageModel` and writes the same trace format.

## What happens when code changes

If you edit the agent and replay an old trace, replaying stops at the first call that no longer matches and tells you exactly where:

```
DivergenceError: call #1 tool:search: arguments changed since recording
  recorded request: {"q": "Q3 revenue"}
  replay request:   {"q": "Q3 revenue (USD)"}
```

That is the point of the tool: it shows you where the new code departs from the run you are debugging.

## Command line

```bash
replaydbg show run.jsonl               # list every call with request and response
replaydbg show run.jsonl --upto 3      # stop after call #3
replaydbg diff good.jsonl bad.jsonl    # first call where two runs differ
```

## How it compares

Other tools do record-and-replay for agents too, including [agentrr](https://pypi.org/project/agentrr/0.1.0a1/), [agrepl](https://github.com/Taiwrash/agrepl), [reeltime](https://pypi.org/project/reeltime/), and Docker's [cagent session recording](https://www.docker.com/blog/deterministic-ai-testing-with-session-recording-in-cagent/). Pick the one that fits your stack.

replaydbg aims to be small: one Python file of core logic, no dependencies, and a local JSONL file you can read. Each replayed call is checked against the recording by kind, name, and arguments, so a changed call is caught where it happens rather than silently given a stale answer.

## Limits of the MVP

- Single-threaded agent loops only. Concurrent calls are recorded in the order they are made, and replay expects that same order.
- Requests and responses must be JSON-serializable. Other values are stored with `repr()`, so they cannot be replayed exactly.
- Replayed responses are JSON data. Tuples come back as lists.
- No web UI yet. Stepping is done through the CLI and your own code.
- Secrets: recorded requests and responses are stored in plain text. Scrub API keys and personal data before sharing a trace.

## Tests

```bash
python -m unittest discover -s tests -v
```

## License

Not yet chosen. Add a LICENSE file before publishing.
