import importlib.util
import json
import os
import sys
import tempfile
import unittest

ROOT = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, ROOT)

from replaydbg import (  # noqa: E402
    DivergenceError,
    RECORD,
    REPLAY,
    ReplayedError,
    Tape,
    first_difference,
    load_events,
)


def tmp_path(name="trace.jsonl"):
    return os.path.join(tempfile.mkdtemp(), name)


class RecordReplayTests(unittest.TestCase):
    def test_replay_returns_recorded_results_in_order(self):
        path = tmp_path()
        with Tape(path, RECORD) as t:
            a = t.call("llm", "plan", {"q": 1}, lambda: {"step": "search"})
            b = t.call("tool", "search", {"term": "x"}, lambda: ["hit1", "hit2"])
        self.assertEqual(a, {"step": "search"})

        with Tape(path, REPLAY) as t:
            # The live functions below must never run during replay.
            def boom():
                raise AssertionError("live call executed during replay")

            self.assertEqual(t.call("llm", "plan", {"q": 1}, boom), {"step": "search"})
            self.assertEqual(t.call("tool", "search", {"term": "x"}, boom), ["hit1", "hit2"])
            t.assert_complete()

    def test_recorded_error_is_reraised_on_replay(self):
        path = tmp_path()

        def fail():
            raise TimeoutError("slow upstream")

        with Tape(path, RECORD) as t:
            with self.assertRaises(TimeoutError):
                t.call("tool", "fetch", {"url": "u"}, fail)

        with Tape(path, REPLAY) as t:
            with self.assertRaises(ReplayedError) as ctx:
                t.call("tool", "fetch", {"url": "u"}, lambda: "unused")
            self.assertEqual(ctx.exception.error_type, "TimeoutError")
            self.assertEqual(ctx.exception.message, "slow upstream")

    def test_changed_arguments_raise_divergence_at_that_call(self):
        path = tmp_path()
        with Tape(path, RECORD) as t:
            t.call("tool", "search", {"term": "apples"}, lambda: [1])

        with Tape(path, REPLAY) as t:
            with self.assertRaises(DivergenceError) as ctx:
                t.call("tool", "search", {"term": "pears"}, lambda: [1])
            self.assertIn("arguments changed", str(ctx.exception))

    def test_different_call_name_raises_divergence(self):
        path = tmp_path()
        with Tape(path, RECORD) as t:
            t.call("tool", "search", {}, lambda: 1)

        with Tape(path, REPLAY) as t:
            with self.assertRaises(DivergenceError):
                t.call("tool", "delete", {}, lambda: 1)

    def test_extra_call_beyond_trace_raises_divergence(self):
        path = tmp_path()
        with Tape(path, RECORD) as t:
            t.call("llm", "plan", {}, lambda: "ok")

        with Tape(path, REPLAY) as t:
            t.call("llm", "plan", {}, lambda: "ok")
            with self.assertRaises(DivergenceError) as ctx:
                t.call("llm", "extra", {}, lambda: "ok")
            self.assertIn("beyond the recorded trace", str(ctx.exception))

    def test_run_that_stops_early_fails_assert_complete(self):
        path = tmp_path()
        with Tape(path, RECORD) as t:
            t.call("llm", "a", {}, lambda: 1)
            t.call("llm", "b", {}, lambda: 2)

        with Tape(path, REPLAY) as t:
            t.call("llm", "a", {}, lambda: 1)
            with self.assertRaises(DivergenceError):
                t.assert_complete()

    def test_record_mode_overwrites_an_existing_trace(self):
        path = tmp_path()
        with Tape(path, RECORD) as t:
            t.call("llm", "old", {}, lambda: 1)
        with Tape(path, RECORD) as t:
            t.call("llm", "new", {}, lambda: 2)
        events = load_events(path)
        self.assertEqual([e.name for e in events], ["new"])

    def test_trace_is_valid_jsonl_with_fingerprints(self):
        path = tmp_path()
        with Tape(path, RECORD) as t:
            t.call("tool", "x", {"k": "v"}, lambda: {"ok": True})
        with open(path, encoding="utf-8") as fh:
            row = json.loads(fh.readline())
        self.assertEqual(row["kind"], "tool")
        self.assertEqual(row["response"], {"ok": True})
        self.assertEqual(len(row["fingerprint"]), 64)

    def test_invalid_mode_is_rejected(self):
        with self.assertRaises(ValueError):
            Tape(tmp_path(), mode="playback")


class DiffTests(unittest.TestCase):
    def _record(self, responses):
        path = tmp_path()
        with Tape(path, RECORD) as t:
            for name, value in responses:
                t.call("tool", name, {}, lambda v=value: v)
        return load_events(path)

    def test_identical_traces_have_no_difference(self):
        a = self._record([("x", 1), ("y", 2)])
        b = self._record([("x", 1), ("y", 2)])
        self.assertIsNone(first_difference(a, b))

    def test_different_result_is_reported_at_its_index(self):
        a = self._record([("x", 1), ("y", 2)])
        b = self._record([("x", 1), ("y", 3)])
        diff = first_difference(a, b)
        self.assertEqual(diff["index"], 1)
        self.assertEqual(diff["reason"], "same call, different result")

    def test_different_length_is_reported(self):
        a = self._record([("x", 1)])
        b = self._record([("x", 1), ("y", 2)])
        self.assertEqual(first_difference(a, b)["reason"], "trace length differs")


class AdapterTests(unittest.TestCase):
    def test_traced_decorator_records_then_replays_without_live_calls(self):
        from replaydbg.adapters import traced

        path = tmp_path()
        live_calls = []

        def price(item):
            live_calls.append(item)
            return {"item": item, "price": 1.5}

        with Tape(path, RECORD) as t:
            self.assertEqual(traced(t, "tool")(price)("w"), {"item": "w", "price": 1.5})
        with Tape(path, REPLAY) as t:
            self.assertEqual(traced(t, "tool")(price)("w"), {"item": "w", "price": 1.5})
            t.assert_complete()
        self.assertEqual(live_calls, ["w"])  # only the recording run called price()


class DemoAgentTests(unittest.TestCase):
    def test_replay_reproduces_a_live_run_including_failures(self):
        spec = importlib.util.spec_from_file_location(
            "flaky_agent", os.path.join(ROOT, "examples", "flaky_agent.py"))
        demo = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(demo)

        import random
        question = "What is the price of the widget?"
        for seed in range(20):
            random.seed(seed)  # cover runs where the tool both succeeds and fails
            path = tmp_path()
            with Tape(path, RECORD) as t:
                live = demo.run_agent(t, question)
            with Tape(path, REPLAY) as t:
                replayed = demo.run_agent(t, question)
                t.assert_complete()
            self.assertEqual(live, replayed, f"seed {seed} diverged on replay")


if __name__ == "__main__":
    unittest.main()
