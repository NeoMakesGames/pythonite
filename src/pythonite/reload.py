"""`pythonite run` puts your changes into the game while it is running.

The game runs your mod from a folder (build/dev) instead of the jar. After a change the mod is built again, and
what is different goes into the game: code through a small Java agent, pictures and other files into the folder.
What runs only once, when the game starts, needs a restart, and `Watch.plan` is where that is decided.
"""
from __future__ import annotations

import json
import re
import shutil
import time
import zipfile
from pathlib import Path

from .errors import CompileErrors, PythoniteError
from .helpers import snake

CHAT = "§7[Pythonite] "
# data that Minecraft reads only when a world is opened
WITH_THE_WORLD = re.compile(r"data/[^/]+/(worldgen|dimension|dimension_type|enchantment|enchantment_provider|villager_trade|trade_set|timeline|world_clock|damage_type|painting_variant|jukebox_song|instrument|trim_material|trim_pattern|banner_pattern|\w+_variant)/|data/[^/]+/tags/(worldgen|enchantment|damage_type|painting_variant|instrument|banner_pattern)/")


# a method of a generated class: its header at one level in, its body up to the brace at the same level
METHOD = re.compile(r"^    (?:@Override )?(?:public|private|protected) [^=\n(]*?\b(\w+)\([^\n]*\{(?:[^\n]*\}$|\n.*?^    \}$)", re.M | re.S)


def methods(path: str, text: str):
    """((file, name), code) of every function and method in one of the Java files."""
    owner = path.rsplit("/", 1)[-1]
    for m in METHOD.finditer(text):
        if m[1] != "init":
            name = m[1].removesuffix("_async").removesuffix("_")      # double_ is double: Java has that word already
            yield (path, name if owner in ("Common", "Client") else owner if name == owner else f"{owner}.{snake(name)}"), m[0]


def bare(text: str) -> str:
    """Java from the compiler, without the marks that say which Python line it is from."""
    return re.sub(r"\x01\d*\x02", "", text)


class Snapshot:
    """One build: everything that is compared with the next."""
    def __init__(self, built):
        c, self.jar = built.compiler, built.jar
        with zipfile.ZipFile(built.jar) as z:
            files = {n: z.read(n) for n in z.namelist() if not n.endswith("/")}
        own = f"{c.base.replace('.', '/')}/"
        self.classes = {n[:-6]: b for n, b in files.items() if n.endswith(".class") and not n.startswith((own + "rt/", own + "mixin/", "META-INF/"))}
        self.files = {n: b for n, b in files.items() if not n.endswith(".class")}
        # what the game does once, as it starts
        self.steps = [(s.module.name, s.client, bare("\n".join(t for _, t, _ in s.lines)), getattr(s.node, "lineno", 0), getattr(s.node, "name", ""))
                      for s in c.d.steps if s.lines]
        self.fields = {(m.name, g.jname, str(g.type)) for m in c.prog.modules.values() for g in m.globals.values() if g.type is not None}
        self.fields |= {(mod, n, str(t)) for (mod, n), t in c.d.fields.items()}
        self.mixins = {p: t for p, t in built.java.items() if p.startswith(own + "mixin/")}
        # variables of a class, and the members of an enum, are also made only once
        self.statics = {(p, x.strip()) for p, t in built.java.items() if p.startswith(own) and not p.endswith(("/Common", "/Client")) and "/mixin/" not in p
                        for lines in [t.split("\n")] for i, x in enumerate(lines)
                        if x.startswith("    public static ") and " = " in x or i and lines[i - 1].startswith("public enum ")}
        # read from the Java, which has every function: those of items, commands and creatures too
        self.java = {path: text for path, text in built.java.items() if path.startswith(own) and not path.startswith(own + "mixin/")}
        self.functions = {k: v for path, text in self.java.items() if not path.endswith(("/ModMain", "/ModClient")) for k, v in methods(path, text)}

    def meta(self) -> dict:
        m = json.loads(self.files["fabric.mod.json"])
        m["depends"].pop("minecraft", None)     # a reload does not look for older versions that also work
        return m

    def unpack(self, to: Path, names):
        for n in names:
            f = to / n
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_bytes(self.classes[n[:-6]] if n.endswith(".class") else self.files[n])


def startup_change(started: Snapshot, new: Snapshot) -> str:
    """Why the game has to be started again, or "" if it doesn't."""
    key = lambda s: (s[0], s[1], s[2])
    old_steps, new_steps = [key(s) for s in started.steps], [key(s) for s in new.steps]
    if old_steps != new_steps:
        for steps, others, what in ((new.steps, old_steps, "changed or added"), (started.steps, new_steps, "removed")):
            rest = list(others)
            for s in steps:
                if key(s) in rest:
                    rest.remove(key(s))
                    continue
                where = f"{s[0].replace('.', '/')}.py line {s[3]}"
                return f"you {what} `{s[4]}` ({where})" if s[4] else f"you {what} {where}"
        return "you changed the order of the top lines"
    if new.fields - started.fields:
        return f"there is a new variable, `{sorted(new.fields - started.fields)[0][1]}`"
    if new.statics != started.statics:
        return "you changed a variable of a class"
    if new.mixins != started.mixins:
        return "you changed a mixin"
    if new.meta() != started.meta():
        return "the mod's settings changed"
    for n in sorted({*started.files, *new.files}):
        if started.files.get(n) != new.files.get(n) and (n.startswith(("pythonite-python/", "META-INF/")) or n.endswith((".mixins.json", ".accesswidener"))):
            return "you changed a @python function" if n.startswith("pythonite-python/") else f"{n.rsplit('/', 1)[-1]} changed"
    return ""


def some(names: list) -> str:
    shown = ", ".join(names[:3])
    return shown + (f" and {len(names) - 3} more" if len(names) > 3 else "")


class Plan:
    """What a new build changes in the running game."""
    def __init__(self, running: Snapshot, new: Snapshot):
        changed = {n for n in {*running.files, *new.files} if running.files.get(n) != new.files.get(n) and n.startswith(("assets/", "data/"))}
        self.files = sorted(changed)
        self.assets = any(n.startswith("assets/") for n in changed)
        self.world = sorted(n for n in changed if WITH_THE_WORLD.match(n))
        self.data = any(n.startswith("data/") and n not in self.world for n in changed)
        self.functions = list(dict.fromkeys(name for (path, name), code in new.functions.items() if running.functions.get((path, name)) != code))
        gone = [k for k in running.functions if k not in new.functions]
        # also when only lines moved, so that errors in the game name the right ones
        self.code = running.classes != new.classes
        self.quiet = not self.files and running.java == new.java
        what = [f"`{n}`" for n in self.functions]
        for folder, word in (("textures", "texture"), ("models", "model"), ("sounds", "sound"), ("lang", "translation"), ("recipe", "recipe"), ("loot_table", "loot table"), ("advancement", "advancement"), ("tags", "tag")):
            n = sum(f"/{folder}/" in x for x in changed)
            if n:
                what.append(f"{n} {word}{'s' * (n > 1)}")
        self.what = some(what) or ("your code" if self.code else f"{len(changed)} file{'s' * (len(changed) > 1)}")

    def __bool__(self):
        return bool(self.code or self.files)


class Watch:
    """The state of one running game."""
    def __init__(self, project, built):
        self.p = project
        self.mod = project.build / "dev"
        for x in (project.build / "reload", self.mod):
            shutil.rmtree(x, ignore_errors=True)
        # a folder of its own, so that a game left open from an earlier run does not take this one's requests
        self.folder = project.build / "reload" / str(time.time_ns())
        self.folder.mkdir(parents=True)
        self.started = self.running = Snapshot(built)
        with zipfile.ZipFile(built.jar) as z:
            z.extractall(self.mod)
        # Fabric does not look inside a folder for the jars a mod brings with it, so the game is given them too
        self.libraries = sorted((self.mod / "META-INF/jars").glob("*.jar"))
        self.round = 0
        self.seen = self.look()
        self.alive = lambda: True

    def look(self) -> dict:
        """The time every file of the project was last written, except what Pythonite and Minecraft make."""
        out = {}
        skip = {"build", "run", "typings", "__pycache__"}
        for top in self.p.root.iterdir():
            if top.name in skip or top.name.startswith("."):
                continue
            for f in [top, *(top.rglob("*") if top.is_dir() else ())]:
                if "__pycache__" in f.parts or f.name.startswith(".") or f.name.endswith("~"):
                    continue
                try:
                    if f.is_file():
                        out[f] = f.stat().st_mtime_ns
                except OSError:
                    pass
        return out

    def changed(self) -> bool:
        now = self.look()
        if now == self.seen:
            return False
        while True:             # wait until the editor has finished writing
            time.sleep(0.2)
            again = self.look()
            if again == now:
                break
            now = again
        self.seen = now
        return True

    def ask(self, **request) -> list[str]:
        """Leaves a request for the game, and waits for its answer: ["ok"] or ["restart" or "error", why]."""
        self.round += 1
        request = {"round": self.round, **request}
        esc = lambda v: str(v).replace("\\", "\\\\").replace("\n", "\\n")
        part = self.folder / "request.tmp"
        part.write_text("".join(f"{k}={''.join(c if c < chr(128) else f'{chr(92)}u{ord(c):04x}' for c in esc(v))}\n" for k, v in request.items()), encoding="latin-1")
        part.replace(self.folder / "request.txt")
        answer, late = self.folder / f"result-{self.round}.txt", time.time() + 30
        while not answer.exists():
            if not self.alive():
                return ["gone"]
            if late and time.time() > late:
                print(CHAT[3:] + "waiting for Minecraft to answer...", flush=True)
                late = 0
            time.sleep(0.1)
        return answer.read_text(encoding="utf-8").split("\n", 1)

    def reload(self, build) -> str:
        """Builds again and puts the changes into the game. Returns what to tell the person."""
        try:
            new = Snapshot(build())
        except (CompileErrors, PythoniteError) as e:
            errors = getattr(e, "errors", None)
            first = errors[0] if errors else None
            where = f"{Path(first.path).name}{f' line {first.line}' if first.line else ''}: {first.message}" if first and first.path else str(first.message if first else e).split("\n")[0]
            self.ask(chat=f"{CHAT}§cMistake in {where}. The game still has the old code.")
            return (e.render() if hasattr(e, "render") else f"error: {e}") + "\nThe game still has the old code."
        why = startup_change(self.started, new)
        if why:
            self.ask(chat=f"{CHAT}§eRestart needed: {why}. Type r and press Enter where you ran pythonite.")
            return f"Restart needed: {why}. Type r and press Enter to restart Minecraft. The game still has the old code."
        plan = Plan(self.running, new)
        if not plan:
            return ""
        request = {"chat_failed": f"{CHAT}§cCould not reload, see where you ran pythonite."}
        if not plan.quiet:
            request["chat"] = f"{CHAT}§aReloaded {plan.what}"
        if plan.world:
            request["chat"] += ". §eLeave the world and join it again to see all of it."
        if plan.code:
            fresh = self.folder / str(self.round + 1)
            shutil.rmtree(fresh, ignore_errors=True)
            names = [n for n, b in new.classes.items() if n.endswith(("/Common", "/Client")) or self.running.classes.get(n) != b]
            new.unpack(fresh, [n + ".class" for n in names])
            (fresh / "names.txt").write_text("".join(n + "\n" for n in names), encoding="utf-8")
            request |= {"classes": fresh.resolve(), "names": (fresh / "names.txt").resolve(), "started": self.mod.resolve()}
        # the files first, so that they are there when the game looks
        new.unpack(self.mod, [n for n in plan.files if n in new.files])
        for n in plan.files:
            if n not in new.files:
                (self.mod / n).unlink(missing_ok=True)
        if plan.assets:
            request["assets"] = True
        if plan.data:
            request["data"] = True
        answer = self.ask(**request)
        if answer[0] == "gone":
            return ""
        if answer[0] == "ok":
            self.running = new
            return "" if plan.quiet else f"Reloaded {plan.what}" + (". Leave the world and join it again to see all of it." if plan.world else "")
        if answer[0] == "restart":
            return f"Restart needed: {answer[1]}. Type r and press Enter to restart Minecraft."
        return f"Could not reload: {answer[-1]}\nType r and press Enter to restart Minecraft."
