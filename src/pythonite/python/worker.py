"""Runs a mod's @python functions. The game writes one JSON request per line; answers go back the same way."""
import asyncio
import inspect
import json
import os
import sys
import threading
import traceback

answers = os.fdopen(os.dup(1), "w", encoding="utf-8")
os.dup2(2, 1)               # print() inside a mod goes to the game log, not into the protocol
sys.stdout = sys.stderr
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
lock = threading.Lock()


def plain(x):
    """Turns NumPy values and other containers into plain JSON types."""
    if hasattr(x, "tolist"):
        return x.tolist()
    if isinstance(x, (set, frozenset)):
        return list(x)
    raise TypeError(f"a @python function can return numbers, text, lists and dicts, not {type(x).__name__}")


def run(request):
    out = {"id": request["id"]}
    try:
        import functions
        result = getattr(functions, request["fn"])(*request["args"])
        if inspect.isawaitable(result):
            result = asyncio.run(result)
        out["result"] = result
        text = json.dumps(out, default=plain)
    except BaseException:
        text = json.dumps({"id": request["id"], "error": traceback.format_exc()})
    with lock:
        answers.write(text + "\n")
        answers.flush()


for line in sys.stdin:
    if line.strip():
        threading.Thread(target=run, args=(json.loads(line),), daemon=True).start()
