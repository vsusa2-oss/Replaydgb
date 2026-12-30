# Launch kit (draft, not posted)

Post these yourself from your own accounts, after checking each community's self-promotion rules. Stay in the thread to answer questions.

## Show HN

Title: Show HN: Record an AI agent run once, then replay it deterministically

Text:
AI agent bugs are hard to reproduce because the model and the tools answer differently each run. replaydbg records every LLM and tool call from a live run to a local JSONL file. Replaying it runs your agent code again, but every call is answered from the recording, so the run matches the original, failures included. When your code changes, replay stops at the first call whose arguments changed and tells you where.

Limits: Python only, single-threaded agent loops, JSON-serializable requests, no web UI. Traces store requests in plain text, so scrub secrets before sharing them. Feedback on the API is especially welcome.

Repo: https://github.com/vsusa2-oss/Replaydgb

## r/LocalLLaMA or r/MachineLearning

Title: I built a record-and-replay tool for debugging flaky AI agents (Python, no dependencies)

Body: Same description as above, plus a short example:

```python
with Tape("run.jsonl", RECORD) as tape:
    run_agent(tape, question)      # the run that failed
with Tape("run.jsonl", REPLAY) as tape:
    run_agent(tape, question)      # same answers, same failure, no model or tool calls
```

Looking for feedback on what adapters people need first.

## Agent-framework Discord or Slack

Short message: "I made a small open-source tool that records an agent run and replays it deterministically, so intermittent tool failures can be reproduced. Python, MIT, no dependencies. Happy to take feedback on the API: https://github.com/vsusa2-oss/Replaydgb"

## LinkedIn or blog

Write one real failure story: what broke, how long it took to reproduce, and how the replay found it. Then link the repo. A concrete story travels better than a feature list.

## Awesome-lists

After the repo has real users and a few issues, open a pull request to relevant agent-tooling lists. Follow each list's contribution rules.
