# 12. Python packages

Your mod becomes a normal Java mod, and that is why it is fast and works everywhere Fabric does. But then how do you use NumPy, or a language model, or a web service with a Python library?

Mark a function with `@python`. It runs in real Python, in a separate process next to the game:

```python
from pythonite import *

mod = Mod()


@python
def analyse(heights: list[int]) -> dict[str, float]:
    import numpy as np
    a = np.array(heights)
    return {"mean": a.mean(), "highest": a.max(), "bumpy": a.std()}


@mod.command
async def terrain(player: Player, size: int = 20):
    world = player.world
    x, z = player.block_pos.x, player.block_pos.z
    heights = [world.surface(x + i, z + j).y for i in range(size) for j in range(size)]
    r = await analyse(heights)
    player.tell(f"Average height {r['mean']:.1f}, highest {r['highest']:.0f}")
```

List the packages in `pythonite.toml`:

```toml
requirements = ["numpy>=2"]
```

## The rules

- **Calls need `await`.** The answer comes later, and the game goes on in the meantime.
- **Only data goes in and out:** numbers, text, `True`/`False`, lists and dicts. A `@python` function can't touch the player or the world. Read what you need first, send it, and use the answer.
- **Say the types** of the parameters and of the result.
- **Import inside the function**, or put your own `.py` files in a `python/` folder and import them by name.
- Variables of that Python program live as long as the game, so a model that you load once in a `python/` file stays loaded.

For example, with `python/brain.py`:

<!-- plain -->
```python
from transformers import pipeline

model = pipeline("sentiment-analysis")


def mood(text):
    return model(text)[0]["label"]
```

your mod can do this:

```python
@python
def mood_of(text: str) -> str:
    import brain
    return brain.mood(text)


@mod.on.chat
async def read_mood(player: Player, message: str):
    if await mood_of(message) == "NEGATIVE":
        player.tell("Cheer up! Have a cake.")
        player.give("cake")
```

## What players need

The computer that runs the function needs Python 3.9 or newer. On a server that is only the server. The first time, the mod installs your packages for itself inside the game's folder, and it needs an internet connection for that. If something goes wrong the error is in the game's log, and the `await` stops the function that was waiting.

This makes a mod heavier to install, so use it when a package really helps. For everyday work the compiled part has what you need: `math`, `random`, text, lists, dicts, and all of Java's libraries, such as `java.net.http` for web requests.

## Slow work without packages

`background` runs a compiled function away from the game, so a heavy calculation doesn't make it stutter. It must not touch the world either:

```python
def count_primes(limit: int) -> int:
    return len([n for n in range(2, limit) if all(n % d for d in range(2, int(n ** 0.5) + 1))])


@mod.command
async def primes(player: Player, limit: int):
    n = await background(lambda: count_primes(limit))
    player.tell(f"{n} primes below {limit}")
```

Next: [Testing and fixing](13-testing.md)
