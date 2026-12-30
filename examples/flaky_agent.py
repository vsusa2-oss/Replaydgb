"""A small agent whose tool fails at random, recorded and then replayed.

Run:  python examples/flaky_agent.py

The live run is non-deterministic: the price tool times out about half the
time. The recording captures whatever happened. The replay then reproduces the
exact same run, including the failure, without calling the tool or the model.
"""

import os
import random
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from replaydbg import Tape, ReplayedError, REPLAY, RECORD  # noqa: E402


def fake_llm(messages):
    """Stand-in for a model call. Decides whether to use the price tool."""
    question = messages[-1]["content"]
    if "price" in question.lower():
        return {"action": "tool", "tool": "price_lookup", "item": "widget"}
    return {"action": "answer", "text": "I can't help with that."}


def price_lookup(item):
    """Live tool: unreliable on purpose."""
    if random.random() < 0.5:
        raise TimeoutError("price service timed out")
    return {"item": item, "price": 19.99}


def run_agent(tape, question):
    messages = [{"role": "user", "content": question}]

    plan = tape.call("llm", "plan", {"messages": messages},
                     lambda: fake_llm(messages))

    if plan["action"] != "tool":
        return plan["text"]

    try:
        result = tape.call("tool", plan["tool"], {"item": plan["item"]},
                           lambda: price_lookup(plan["item"]))
    except (TimeoutError, ReplayedError) as exc:
        return f"Sorry, I could not check the price ({exc})."

    answer = tape.call(
        "llm", "answer",
        {"messages": messages + [{"role": "tool", "content": result}]},
        lambda: {"text": f"The {result['item']} costs ${result['price']:.2f}."},
    )
    return answer["text"]


def main():
    question = "What is the price of the widget?"
    path = os.path.join(tempfile.mkdtemp(prefix="replay-demo-"), "run.jsonl")

    with Tape(path, mode=RECORD) as tape:
        live_answer = run_agent(tape, question)
    print("Live run :", live_answer)

    with Tape(path, mode=REPLAY) as tape:
        replayed_answer = run_agent(tape, question)
        tape.assert_complete()
    print("Replay   :", replayed_answer)

    assert live_answer == replayed_answer, "replay diverged from the recording"
    print(f"\nTrace saved at {path}")
    print(f"Inspect it with:  python -m replaydbg.cli show {path}")


if __name__ == "__main__":
    main()
