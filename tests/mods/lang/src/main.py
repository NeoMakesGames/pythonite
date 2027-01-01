from pythonite import *
from typing import Callable
from helpers import Point, Mode, double, LIMIT
import helpers
import math
import random
from java.util import ArrayList, HashMap
from java.lang import StringBuilder

mod = Mod()
counter = 0
names: list[str] = []


class Animal:
    legs = 4

    def __init__(self, name: str, sounds: list[str] | None = None):
        self.name = name
        self.count = 0
        self.sounds = sounds or ["?"]

    def speak(self) -> str:
        self.count += 1
        return f"{self.name} says {self.sounds[0]}"

    def __str__(self):
        return f"<{self.name}>"


class Dog(Animal):
    def __init__(self, name: str):
        super().__init__(name, ["woof"])
        self.tricks: dict[str, int] = {}

    def speak(self) -> str:
        return super().speak().upper()

    @staticmethod
    def kind() -> str:
        return "dog"

    @property
    def loud(self) -> bool:
        return True


def bump(by: int = 1):
    global counter
    counter += by
    return counter


def classify(x: object) -> str:
    match x:
        case 1 | 2:
            return "small"
        case str() as s:
            return "text " + s
        case None:
            return "none"
        case _:
            return "other"


def find(items: list[int], want: int):
    for i, v in enumerate(items):
        if v == want:
            return i
    return None


def risky(n: int) -> int:
    try:
        if n == 0:
            raise ValueError("zero")
        if n == 1:
            return [1, 2][5]
        return 100 // (n - 2)
    except ValueError as e:
        assert str(e.getMessage()) == "zero"
        return -1
    except (IndexError, ZeroDivisionError) as e:
        return -2
    finally:
        bump()


def apply(f: Callable[[int], int], n: int) -> int:
    return f(n)


@mod.test
def text(test):
    s = "Hello World"
    assert s.upper() == "HELLO WORLD" and s[0] == "H" and s[-1] == "d" and s[1:4] == "ell"
    assert s[::-1] == "dlroW olleH"
    assert "World" in s and "x" not in s
    assert s.split() == ["Hello", "World"]
    assert "-".join(["a", "b"]) == "a-b"
    assert f"{3.14159:.2f}|{7:03d}|{'a':>3}|{1234567:,}" == "3.14|007|  a|1,234,567"
    assert "ab" * 3 == "ababab"
    assert str(1.5) + str(True) + str(None) == "1.5TrueNone"
    assert "  x ".strip() == "x" and "a,b".split(",")[1] == "b"
    assert "é✓" == "é✓"
    assert repr("it's") == "'it\\'s'"


@mod.test
def numbers(test):
    assert 7 / 2 == 3.5 and 7 // 2 == 3 and 2 ** 10 == 1024 and 2 ** 0.5 > 1.41
    assert int(3.9) == 3 and float("2.5") == 2.5 and int("42") == 42 and round(2.5) == 2 and round(3.14159, 2) == 3.14
    assert min(3, 1, 2) == 1 and max([4, 9, 2]) == 9 and sum([1, 2, 3]) == 6 and sum([0.5, 0.5]) == 1.0
    assert abs(-3) == 3 and 5 % 3 == 2 and (5 & 3) == 1 and (1 << 4) == 16
    x = 5
    assert 1 < x <= 5 and not (x > 5)
    assert math.floor(2.7) == 2 and math.hypot(3, 4) == 5.0 and math.pi > 3
    r = random.randint(1, 6)
    assert 1 <= r <= 6
    big: long = 3_000_000_000
    assert big + 1 == 3000000001
    y = 1
    y = y + 0.5
    assert y == 1.5
    n = 10
    n -= 3
    n *= 2
    assert n == 14


@mod.test
def collections(test):
    a = [3, 1, 2]
    a.append(5)
    a.sort()
    assert a == [1, 2, 3, 5] and len(a) == 4 and a[1:] == [2, 3, 5] and a[-1] == 5
    a.remove(5)
    a.insert(0, 9)
    assert a.pop() == 3 and a == [9, 1, 2]
    a[0] += 1
    assert a[0] == 10
    d = {"a": 1, "b": 2}
    d["c"] = 3
    total = 0
    for k, v in d.items():
        total += v
    assert total == 6 and "a" in d and d.get("z") is None and d.get("z", 7) == 7
    del d["a"]
    assert sorted(d.keys()) == ["b", "c"] and list(d.values()) == [2, 3]
    s = {1, 2, 2}
    s.add(3)
    assert len(s) == 3 and 2 in s and (s & {1, 9}) == {1}
    sq = [i * i for i in range(6) if i % 2 == 0]
    assert sq == [0, 4, 16]
    m = {w: len(w) for w in ["aa", "b"]}
    assert m["aa"] == 2
    pairs = [(1, "x"), (2, "y")]
    for num, letter in pairs:
        assert num > 0 and letter in "xy"
    assert [p[1] for p in pairs] == ["x", "y"]
    grid = [[0] * 3 for _ in range(2)]
    grid[1][2] = 7
    assert grid == [[0, 0, 0], [0, 0, 7]]
    people = [("bob", 30), ("al", 25)]
    people.sort(key=lambda p: p[1])
    assert people[0][0] == "al"
    assert sorted([3, 1, 2], reverse=True) == [3, 2, 1] and max(["a", "ccc"], key=len2) == "ccc"
    assert any(x > 2 for x in [1, 3]) and all([True, 1 == 1])
    assert list(zip([1, 2], ["a", "b"]))[1][1] == "b"
    empty = []
    for q in range(3):
        empty.append(q)
    assert empty == [0, 1, 2] and not {} and [1]
    f, g = 1, 2
    f, g = g, f
    assert (f, g) == (2, 1)
    names.clear()       # another test adds to it too
    names.append("x")
    assert names == ["x"]


def len2(s: str) -> int:
    return len(s)


@mod.test
def control(test):
    out = []
    i = 0
    while True:
        i += 1
        if i == 2:
            continue
        if i > 4:
            break
        out.append(i)
    assert out == [1, 3, 4]
    for i in range(10, 0, -3):
        out.append(i)
    assert out[-1] == 1
    for x in [1, 2]:
        pass
    else:
        out.append(99)
    assert out[-1] == 99
    for x in ["re", "used"]:
        out.append(len(x))
    if i == 1:
        label = "one"
    else:
        label = "many"
    assert label == "one"
    best = None
    for v in [3, 8, 5]:
        if best is None or v > best:
            best = v
    assert best == 8
    assert classify(2) == "small" and classify("hi") == "text hi" and classify(None) == "none" and classify(9) == "other"
    assert find([5, 6], 6) == 1 and find([5], 1) is None
    before = counter
    assert risky(0) == -1 and risky(1) == -2 and risky(2) == -2 and risky(12) == 10
    assert counter == before + 4
    assert ("a" if i > 5 else "b") == "b"
    name = "" or "default"
    assert name == "default" and (None or "z") == "z" and ("a" and "b") == "b"
    if (n := len(out)) > 3:
        assert n == len(out)


@mod.test
def functions(test):
    total = 0

    def add(n: int):
        nonlocal total
        total += n

    add(2)
    add(3)
    assert total == 5
    assert apply(lambda n: n + 1, 4) == 5 and apply(double, 4) == 8
    fs: list[Callable[[], int]] = []
    for i in range(3):
        fs.append(lambda: i * 10)
    assert fs[1]() == 10
    k = 3
    assert [k * v for v in [1, 2]] == [3, 6]
    twice: Callable[[int], int] = lambda n: n * 2
    assert twice(4) == 8
    assert bump(by=2) == counter


@mod.test
def classes(test):
    d = Dog("Rex")
    assert d.speak() == "REX SAYS WOOF" and d.count == 1 and d.legs == 4 and str(d) == "<Rex>"
    d.tricks["sit"] = 1
    assert Dog.kind() == "dog" and d.loud and isinstance(d, Animal)
    pets: list[Animal] = [d, Animal("Cat")]
    for p in pets:
        if isinstance(p, Dog):
            assert p.tricks["sit"] == 1
    a = Point(3.0, 4.0)
    assert a.length() == 5.0 and a + Point(1) == Point(4.0, 6.0) and Point(1).y == 2
    assert Mode.HARD.value == 3 and Mode.HARD.times(2) == 6 and helpers.double(LIMIT) == 20
    a.x += 1
    assert a.x == 4 and str(a) == "Point(x=4.0, y=4.0, tags=[])"


@mod.test
def java_things(test):
    l = ArrayList()
    l.add("x")
    assert l.size() == 1 and len(l) == 1
    m: HashMap[str, int] = HashMap()
    m.put("a", 1)
    m["b"] = 2
    assert m["a"] + m["b"] == 3
    sb = StringBuilder()
    sb.append("a").append(5)
    assert sb.toString() == "a5"
    l2 = [3, 1, 2]
    l2.stream().filter(lambda x: x > 1).forEach(lambda x: names.append(str(x)))
    assert "3" in names
    p = BlockPos(1, 2, 3) + (0, 1, 0)
    x, y, z = p
    assert y == 3 and p == BlockPos(1, 3, 3) and p.up(2).y == 5
    v = Vec3(1, 2, 3) * 2 - (1, 0, 0)
    assert v.x == 1.0 and v.y == 4.0


async def later(n: int) -> int:
    await ticks(2)
    if n < 0:
        raise ValueError("bad")
    return n * 2


@mod.test
async def asyncs(test):
    a = await later(4)
    assert a == 8
    b = await later(1) + await later(2)
    assert b == 6
    out = []
    for i in range(4):
        if i == 1:
            continue
        if i == 3:
            break
        out.append(await later(i))
    assert out == [0, 4]
    r = await background(lambda: 6 * 7)
    assert r == 42
    thing: object = "text"
    assert isinstance(thing, str)
    assert thing.upper() == "TEXT"      # an assert tells the type in an async function too
    done = False
    if a > 3:
        await sleep(0.1)
        done = True
    assert done


def same(n: int) -> int:
    return n


@mod.test
async def chains_after_await(test):
    assert await later(1) == 2
    assert 1 <= same(2) <= 3
    assert same(1000) == same(1000) == same(1000)
    assert str(1) < str(2) < str(3)
    assert (str("") or str("b")) == "b"
    assert 1 <= await later(1) <= 3
    i = 0
    while 0 <= same(i) < 3:
        await ticks(1)
        i += 1
    assert i == 3


from java.io import StringReader, BufferedReader

STASH = mod.data("stash", type=ItemStack)
SCORES: dict[str, int] = {}


@mod.test
def claims(test):
    for x in range(3):
        if x == 5:
            break
    else:
        SCORES["end"] = 1
    assert SCORES["end"] == 1
    n = 0
    while n < 3:
        n += 1
    else:
        n = 10
    assert n == 10
    with BufferedReader(StringReader("one\ntwo")) as f:
        assert f.read_line() == "one"
    big = 2147483647
    assert big + 1 < 0 and long(big) + 1 == 2147483648
    assert len("🐷") == 2
    p = test_player(test)
    STASH[p] = "diamond"
    held = STASH[p]
    assert held is not None and held.item == "diamond"
    STASH.reset(p)
    assert STASH[p] is None
    assert Text.literal("a") + "b" == Text.literal("a") + "b"
    pos = BlockPos(1, 2, 3)
    assert pos + (1, 0, 0) == BlockPos(2, 2, 3) and pos * 2 == BlockPos(2, 4, 6)
    a, *rest = [1, 2, 3]
    first, *mid, last = [1, 2, 3, 4]
    assert mid == [2, 3] and last + first == 5
    assert rest == [2, 3] and [1, 2, 3, 4][1:3] == [2, 3] and {1, 2} | {3} == {1, 2, 3}
    p.name = "Bob"
    p.set_item_in_hand("main_hand", "stick")
    assert p.held_item.item == "stick" and p.held_item.item == Items.STICK
    assert test.world.get_state(test.at(0, 9, 0)) == "air"
    p.tell("&&cnot red, &cred, Tom & Jerry")
    assert p.has("stick") and not p.on_cooldown("stick")
    p.set_cooldown("stick", 2)
    assert p.on_cooldown("stick")
    server().run("time set 500")
    test.world.raining = True
