import { createHash } from 'node:crypto';
import { existsSync, readFileSync, writeFileSync, appendFileSync } from 'node:fs';
import type { LanguageModelMiddleware } from 'ai';

export type Mode = 'record' | 'replay';

export class DivergenceError extends Error {
  constructor(message: string) {
    super(message);
    this.name = 'DivergenceError';
  }
}

interface TraceEvent {
  seq: number;
  kind: 'llm';
  name: string;
  fingerprint: string;
  request: unknown;
  response?: unknown;
  error?: { type: string; message: string };
}

/** JSON-stable serialization: sorted keys, functions and signals dropped. */
function canonical(value: unknown): string {
  return JSON.stringify(value, (_key, v) => {
    if (typeof v === 'function' || typeof v === 'symbol') return undefined;
    if (v && typeof v === 'object' && !Array.isArray(v)) {
      return Object.fromEntries(Object.keys(v).sort().map(k => [k, (v as Record<string, unknown>)[k]]));
    }
    return v;
  });
}

export function fingerprint(name: string, request: unknown): string {
  return createHash('sha256').update(canonical({ kind: 'llm', name, request })).digest('hex');
}

/**
 * A file-backed trace in the same JSONL format as the Python replaydbg package.
 * Record mode overwrites the file; replay mode reads it and refuses any call
 * that does not match the next recorded event.
 */
export class Tape {
  private events: TraceEvent[] = [];
  private cursor = 0;

  constructor(readonly path: string, readonly mode: Mode) {
    if (mode === 'record') {
      writeFileSync(path, '');
    } else {
      if (!existsSync(path)) throw new Error(`no trace at ${path}`);
      this.events = readFileSync(path, 'utf8')
        .split('\n')
        .filter(line => line.trim() !== '')
        .map(line => JSON.parse(line) as TraceEvent);
    }
  }

  /** Record: run `live` and store its result. Replay: return the stored result. */
  async run<T>(name: string, request: unknown, live: () => Promise<T>): Promise<T> {
    if (this.mode === 'record') {
      const seq = this.events.length;
      const fp = fingerprint(name, request);
      try {
        const response = await live();
        this.append({ seq, kind: 'llm', name, fingerprint: fp, request, response });
        return response;
      } catch (err) {
        const e = err instanceof Error ? err : new Error(String(err));
        this.append({ seq, kind: 'llm', name, fingerprint: fp, request, error: { type: e.name, message: e.message } });
        throw err;
      }
    }
    return this.replay<T>(name, request);
  }

  /** Replay mode only: fail if the run stopped before using the whole trace. */
  assertComplete(): void {
    if (this.mode === 'replay' && this.cursor !== this.events.length) {
      throw new DivergenceError(
        `run ended after ${this.cursor} of ${this.events.length} recorded calls`,
      );
    }
  }

  private append(event: TraceEvent): void {
    this.events.push(event);
    appendFileSync(this.path, JSON.stringify(event) + '\n');
  }

  private replay<T>(name: string, request: unknown): T {
    const i = this.cursor;
    if (i >= this.events.length) {
      throw new DivergenceError(`call #${i} ${name} is beyond the recorded trace of ${this.events.length} calls`);
    }
    const expected = this.events[i];
    if (expected.name !== name) {
      throw new DivergenceError(`call #${i}: recorded ${expected.name}, replay asked for ${name}`);
    }
    if (expected.fingerprint !== fingerprint(name, request)) {
      throw new DivergenceError(
        `call #${i} ${name}: arguments changed since recording\n` +
          `  recorded request: ${canonical(expected.request)}\n` +
          `  replay request:   ${canonical(request)}`,
      );
    }
    this.cursor++;
    if (expected.error) {
      const err = new Error(expected.error.message);
      err.name = expected.error.type;
      throw err;
    }
    return expected.response as T;
  }
}

/**
 * AI SDK middleware that records or replays every model call.
 * Use with wrapLanguageModel({ model, middleware: replayMiddleware(tape) }).
 *
 * Only generateText-style calls (wrapGenerate) are covered in this version.
 * Streaming (wrapStream) is not yet supported.
 */
export function replayMiddleware(tape: Tape, name = 'generate'): LanguageModelMiddleware {
  return {
    specificationVersion: 'v4',
    wrapGenerate: async ({ doGenerate, params }) => {
      // Drop transport details (abort signals, headers) that are not part of the request.
      const { abortSignal: _abort, headers: _headers, ...request } = params as Record<string, unknown>;
      return await tape.run(name, request, async () => await doGenerate());
    },
  };
}
