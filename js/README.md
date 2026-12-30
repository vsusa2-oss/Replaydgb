# replaydbg-ai-sdk

Record and replay [Vercel AI SDK](https://ai-sdk.dev) model calls deterministically. This is the TypeScript companion to the Python `replaydbg` package in the parent folder, and it writes the same JSONL trace format.

```ts
import { generateText, wrapLanguageModel } from 'ai';
import { openai } from '@ai-sdk/openai';
import { Tape, replayMiddleware } from 'replaydbg-ai-sdk';

// 1. Record the live run (this is the run that failed)
const rec = new Tape('run.jsonl', 'record');
const recorded = wrapLanguageModel({ model: openai('gpt-4o'), middleware: replayMiddleware(rec) });
await generateText({ model: recorded, prompt: 'What changed in Q3?' });

// 2. Replay it: same answer, no model call
const rep = new Tape('run.jsonl', 'replay');
const replayed = wrapLanguageModel({ model: openai('gpt-4o'), middleware: replayMiddleware(rep) });
await generateText({ model: replayed, prompt: 'What changed in Q3?' });
rep.assertComplete();
```

If the prompt or parameters change, replay throws `DivergenceError` at the first call that no longer matches.

## Limits

- Covers `generateText`-style calls (`wrapGenerate`). Streaming (`streamText`) is not covered yet.
- Responses are stored as JSON. Values such as `Date` come back as strings on replay.
- Traces store requests in plain text. Scrub secrets before sharing them.
- The bundled tests use the AI SDK's mock model. They have not been run against a live provider.

## Development

```bash
npm install
npm test
```
