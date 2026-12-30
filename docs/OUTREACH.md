# Outreach drafts

Review each draft, edit it to sound like you, and post it yourself from your own account. Disclose that you built the tool. Reply to every answer for a few hours after posting.

Rules I'm following:
- Only post where the question is already being asked. Don't post in unrelated threads.
- Don't ask anyone for stars or likes.
- Name the alternatives. Readers trust a tool that compares itself fairly.

## 1. Hugging Face forum: "How do you reproduce LLM agent failures?"

Thread: https://discuss.huggingface.co/t/how-do-you-reproduce-llm-agent-failures-i-built-an-open-source-python-tool-for-offline-replay-and-pytest-testing/190525
Check the thread first and adjust the wording if it has changed.

> I built a small open-source tool for this: replaydbg. It records each LLM and tool call to a JSONL file, then replays the run with every call answered from the recording. If the code changes and a call's name or arguments no longer match, replay stops at that call and says where. It's Python with no dependencies and MIT licensed. It has limits: single-threaded loops only, and no streaming yet. There are other tools in this space (agentrr, agrepl, reeltime, Docker cagent's session recording), and I'd rather you compare them than take my word for it. Repo: https://github.com/vsusa2-oss/Replaydgb. Feedback on what breaks would be very useful.

## 2. Show HN (once the repo is public and you're ready to post)

Title: Show HN: Record an AI agent run once, then replay it deterministically

> AI agent bugs are hard to reproduce because the model and the tools answer differently each run. replaydbg records every LLM and tool call from a live run to a local JSONL file. Replaying runs your agent code again, but each call is answered from the recording, so the run matches the original, failures included. If your code changes, replay stops at the first call whose name or arguments changed and tells you where.
>
> Limits: Python only, single-threaded loops, JSON-serializable requests, no web UI, no streaming. Traces store requests in plain text, so scrub secrets before sharing them. Other tools cover related ground (agentrr, agrepl, reeltime, Docker's cagent); the main difference here is the small dependency-free core and the per-call check. Feedback on the API is especially welcome.
>
> Repo: https://github.com/vsusa2-oss/Replaydgb

## 3. r/LocalLLaMA or r/MachineLearning

Check each subreddit's self-promotion rules first.

Title: I built a record-and-replay tool for debugging flaky AI agents (Python, no dependencies)

> Same description as the Show HN post, plus this example:
>
> ```python
> with Tape("run.jsonl", RECORD) as tape:
>     run_agent(tape, question)      # the run that failed
> with Tape("run.jsonl", REPLAY) as tape:
>     run_agent(tape, question)      # same answers, same failure, no model or tool calls
> ```
>
> Looking for feedback on which SDK adapter people need first (currently: a decorator for any function, plus a TypeScript middleware for the Vercel AI SDK).

## 4. Discord or Slack for agent frameworks

Only post in channels where people discuss agent debugging, and follow the channel's rules.

> I made a small open-source tool that records an agent run and replays it deterministically, so intermittent tool failures can be reproduced. Python, MIT, no dependencies. Happy to take feedback on the API: https://github.com/vsusa2-oss/Replaydgb

## 5. LinkedIn post (from your account)

> When an AI agent fails in production, the hardest part is often reproducing the failure. The model answers differently each time, and the tools return different data.
>
> I built replaydbg, a small open-source tool that records an agent run and replays it with every model and tool call answered from the recording. If the code changes, replay stops at the first call that no longer matches. It's Python, MIT licensed, with no dependencies.
>
> It's early, and there are other tools in this space. I'd value feedback from anyone building agents: https://github.com/vsusa2-oss/Replaydgb

## 6. Comment for an issue where someone describes this exact problem

Only use this when a specific person describes the problem in their own words. Link the issue and answer their question first. Mention the tool only if it's relevant to what they asked.

> This is the problem replaydbg is meant for (I built it). Recording the run and replaying it with the same model and tool responses usually makes the failure reproducible. The limits are real: single-threaded loops only, and no streaming yet. If it's useful, here's a minimal example: [link]. Tell me if it doesn't fit your setup.
