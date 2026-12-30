import { test } from 'node:test';
import assert from 'node:assert/strict';
import { mkdtempSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { generateText, wrapLanguageModel } from 'ai';
import { MockLanguageModelV4 } from 'ai/test';
import { Tape, replayMiddleware, DivergenceError } from '../dist/index.js';

const tracePath = () => join(mkdtempSync(join(tmpdir(), 'rd-')), 'trace.jsonl');

function liveModel(counter) {
  return new MockLanguageModelV4({
    doGenerate: async () => {
      counter.n++;
      return {
        content: [{ type: 'text', text: `answer #${counter.n}` }],
        finishReason: { unified: 'stop', raw: 'stop' },
        usage: {
          inputTokens: { total: 3, noCache: 3, cacheRead: undefined, cacheWrite: undefined },
          outputTokens: { total: 2, text: 2, reasoning: undefined },
        },
        warnings: [],
      };
    },
  });
}

test('record then replay returns the same text without calling the live model', async () => {
  const path = tracePath();
  const live = { n: 0 };

  const rec = new Tape(path, 'record');
  const recModel = wrapLanguageModel({ model: liveModel(live), middleware: replayMiddleware(rec) });
  const first = await generateText({ model: recModel, prompt: 'hello' });
  assert.equal(live.n, 1);

  const rep = new Tape(path, 'replay');
  const replayCounter = { n: 0 };
  const repModel = wrapLanguageModel({ model: liveModel(replayCounter), middleware: replayMiddleware(rep) });
  const second = await generateText({ model: repModel, prompt: 'hello' });
  rep.assertComplete();

  assert.equal(replayCounter.n, 0, 'live model must not run during replay');
  assert.equal(second.text, first.text);
});

test('changed prompt raises DivergenceError at the call that changed', async () => {
  const path = tracePath();
  const live = { n: 0 };
  const rec = new Tape(path, 'record');
  await generateText({
    model: wrapLanguageModel({ model: liveModel(live), middleware: replayMiddleware(rec) }),
    prompt: 'hello',
  });

  const rep = new Tape(path, 'replay');
  await assert.rejects(
    generateText({
      model: wrapLanguageModel({ model: liveModel({ n: 0 }), middleware: replayMiddleware(rep) }),
      prompt: 'goodbye',
    }),
    DivergenceError,
  );
});
