"""Changes a mod while a real server runs it, the way `pythonite run` does while the game runs."""
import subprocess
import threading
import time
import zipfile

from conftest import toolchain

from pythonite import cli
from pythonite.builder import build
from pythonite.project import Project
from pythonite.reload import Watch
from pythonite.toolchain import java_env

MOD = '''from pythonite import *

mod = Mod()

SEEN: list[int] = []


class Counter:
    def __init__(self):
        self.n = 0

    def next(self):
        self.n += 1
        return f"counter {self.n}"


COUNTER = Counter()


def word():
    return "one"


@mod.command
def hello():
    SEEN.append(1)
    print(f"SAID {word()} after {len(SEEN)} and {COUNTER.next()}")


@mod.every(ticks=2)
def beat(server: Server):
    pass


@mod.item
def wand(player: Player):
    player.tell("zap")
'''


class Server:
    def __init__(self, root, mc):
        self.root, self.main, self.lines = root, root / "src/main.py", []
        p = Project.load(root).pick(mc)
        b, tc = cli.do_build(p)
        self.watch = Watch(p, b)
        agent, helper = tc.reloader()
        run = root / "run"
        props = cli.mods_folder(p, run, None, tc, self.watch.mod, *self.watch.libraries, helper)
        (run / "eula.txt").write_text("eula=true", encoding="utf-8")
        (run / "server.properties").write_text("server-port=0\nonline-mode=false\nlevel-type=flat\npause-when-empty-seconds=0\n", encoding="utf-8")
        self.game = subprocess.Popen(tc.server_command(f"-javaagent:{agent}", f"-Dpythonite.reload={self.watch.folder}", "-Dpythonite.mod.id=demo", "-Dpythonite.mod.name=Demo", *props), cwd=run, env=java_env(),
                                     stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
        threading.Thread(target=lambda: [self.lines.append(x) for x in self.game.stdout], daemon=True).start()
        self.watch.alive = lambda: self.game.poll() is None
        self.again = lambda: build(Project.load(root).pick(mc), tc, reloading=True)

    def wait(self, text, since=0, timeout=300):
        end = time.time() + timeout
        while time.time() < end:
            for x in self.lines[since:]:
                if text in x:
                    return x.split(text, 1)[1].strip()
            time.sleep(0.1)
        raise AssertionError(f"no {text!r} in:\n" + "".join(self.lines[-80:]))

    def command(self, text, answer):
        since = len(self.lines)
        self.game.stdin.write(text + "\n")
        self.game.stdin.flush()
        return self.wait(answer, since, 60)

    def hello(self):
        return self.command("hello", "SAID ")

    def change(self, text, file=None):
        f = file or self.main
        f.write_text(text, encoding="utf-8")
        assert self.watch.changed()
        return self.watch.reload(self.again)


def library(jar, tc, build):
    """A plain Java library with one class."""
    (build / "demo/lib").mkdir(parents=True)
    (build / "demo/lib/Greet.java").write_text('package demo.lib; public class Greet { public static String hi() { return "zap"; } }', encoding="utf-8")
    subprocess.run([str(tc.java / "bin/javac"), "-d", str(build / "out"), str(build / "demo/lib/Greet.java")], env=java_env(), check=True)
    jar.parent.mkdir(parents=True)
    with zipfile.ZipFile(jar, "w") as z:
        z.write(build / "out/demo/lib/Greet.class", "demo/lib/Greet.class")
        z.comment = str(jar).encode()       # each test its own file, as tests run side by side


def test_reload(mc, tmp_path, monkeypatch, tmp_path_factory):
    (tmp_path / "src").mkdir()
    mod = MOD.replace("mod = Mod()\n", "from demo.lib import Greet\n\nmod = Mod()\n").replace('player.tell("zap")', "player.tell(Greet.hi())")
    mod = mod.replace("SEEN.append(1)\n", "SEEN.append(1)\n    Greet.hi()\n")      # a library has to be there in the game
    (tmp_path / "src/main.py").write_text(mod, encoding="utf-8")
    (tmp_path / "pythonite.toml").write_text(f'id = "demo"\nname = "Demo"\nminecraft = "{mc}"\nlibraries = ["libs/greet.jar"]\n', encoding="utf-8")
    library(tmp_path / "libs/greet.jar", toolchain(mc), tmp_path_factory.mktemp("library"))
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(cli, "write_stubs", lambda *a, **k: None)
    s = Server(tmp_path, mc)
    try:
        s.wait("Done (")
        assert s.hello() == "one after 1 and counter 1"

        # the body of a function. The variables keep what they had
        now = mod.replace('return "one"', 'return "two"')
        assert s.change(now) == "Reloaded `word`"
        assert s.hello() == "two after 2 and counter 2"

        # a new function and a new lambda, which Java alone can't add to a running class
        now = now.replace("def word():", "def double(n: int):\n    return n * 2\n\n\ndef word():")
        now = now.replace('return "two"', 'return str(sorted([double(1), double(2)], key=lambda v: -v))')
        assert s.change(now) == "Reloaded `double`, `word`"
        assert s.hello() == "[4, 2] after 3 and counter 3"

        # a second time, and a method of a class
        now = now.replace("double(2)]", "double(3)]").replace('f"counter {self.n}"', 'f"count {self.n}"')
        assert s.change(now) == "Reloaded `word`, `Counter.next`"
        assert s.hello() == "[6, 2] after 4 and count 4"

        # a new file
        (tmp_path / "src/extra.py").write_text('def twice(text: str):\n    return text * 2\n', encoding="utf-8")
        now = now.replace("mod = Mod()\n", "from extra import twice\n\nmod = Mod()\n").replace("return str(sorted([double(1), double(3)], key=lambda v: -v))", 'return twice("ha")')
        assert s.change(now).startswith("Reloaded ")
        assert s.hello() == "haha after 5 and count 5"

        # the function of an item
        now = now.replace("player.tell(Greet.hi())", 'player.tell("zapped")')
        assert s.change(now) == "Reloaded `wand`"

        # a mistake that shows only while playing: said once, and the game goes on
        since = len(s.lines)
        broken = now.replace("def beat(server: Server):\n    pass", "def beat(server: Server):\n    SEEN[99] += 0")
        assert s.change(broken) == "Reloaded `beat`"
        s.wait("A @mod.every function failed", since, 30)
        time.sleep(1)
        assert sum("function failed" in x for x in s.lines[since:] if not x.startswith("\x02")) == 1
        assert s.change(now) == "Reloaded `beat`"
        assert s.hello() == "haha after 6 and count 6"

        # mistakes and changes to what happens at startup leave the old code running
        assert "`nope` is not defined" in s.change(now.replace('twice("ha")', "nope"))
        for old, new in (("@mod.item\n", "@mod.item(max_count=1)\n"), ("SEEN: list[int] = []", "SEEN: list[int] = []\nMORE = 3"), ("def hello():", "def hello(player: Player):")):
            assert s.change(now.replace(old, new)).startswith("Restart needed: "), new
        assert s.hello() == "haha after 7 and count 7"
        assert s.change(now) == ""
        assert s.change("\n" + now) == ""       # lines that moved: nothing to say
        assert s.change(now) == ""

        since = len(s.lines)
        assert s.change(now + '\nmod.shapeless(wand, ["stick", "stick"])\n') == "Reloaded 1 recipe"
        s.wait("Loaded ", since, 60)
        # what `pythonite run` shows: what the mod says, not what Minecraft does
        shown = [x for x in s.lines if x.startswith("\x02")]
        assert "\x02SAID one after 1 and counter 1\n" in shown
        assert all(x.startswith(("\x02SAID ", "\x02error: A @mod.every function failed", "\x02  ")) for x in shown), shown
        assert s.hello() == "haha after 8 and count 8"
        s.game.stdin.write("stop\n")
        s.game.stdin.flush()
        assert s.game.wait(120) == 0
        assert not [x for x in s.lines if "pythonite.reload" in x]
    finally:
        s.game.kill()
