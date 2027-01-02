"""The `pythonite` command."""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

from . import __version__
from .errors import CompileErrors, CompileError, PythoniteError, did_you_mean
from .project import NEWEST, Project, fabric_for, groups, look_up
from .versions import compare, number

HERE = Path(__file__).parent


def say(*a):
    print(*a, flush=True)


def toolchain(p: Project | None = None, mc: str | None = None):
    """For one version of a mod, or for any Minecraft version when there is no mod."""
    from .toolchain import Toolchain
    p = p or project_or_none()
    if mc and not (p and any(compare(x.minecraft, "==", mc) for x in p.versions)):
        return Toolchain(*fabric_for(mc)[:3])
    p = p.pick(mc) if p else Project(Path.cwd(), minecraft=NEWEST).main
    return Toolchain(p.minecraft, p.loader, p.fabric_api)


def project_or_none():
    try:
        return Project.find(Path.cwd())
    except PythoniteError:
        return None


# ---------------------------------------------------------------------- commands

def new(a):
    """makes a new, empty mod"""
    root = create(a.name.strip(), versions=wanted(a))
    say(f"Made {root.name}/\n\n  cd {root.name}\n  pythonite run      start Minecraft with your mod\n\nYour code goes in {root.name}/src/main.py. For a mod that already does something, see: pythonite template")


def wanted(a) -> list[str]:
    """The Minecraft versions for a new mod: from --mc, or by asking."""
    from .ask import can_ask, checklist, words
    said = words(a.mc)
    for v in said:
        fabric_for(v)               # says so if it can't be
    if said or not can_ask():
        return said or [NEWEST]
    rows = groups()
    ticked = [rows[i][0] for i in checklist("Which Minecraft versions is it for?", rows, {0})]
    say()
    return ticked[::-1]


# the order pythonite template lists them in; a group that isn't here comes after these
GROUPS = ["Items and blocks", "Creatures and bosses", "Screens and containers"]


def templates() -> dict:
    """The name of each template -> (folder, what it shows, its group), group by group.

    about.txt is the name, what it shows, and then maybe "group: ...", each on a line of its own."""
    found = []
    for f in sorted((HERE / "templates").glob("*/about.txt")):
        name, about, *more = f.read_text(encoding="utf-8").strip().split("\n")
        group = next((line.split(":", 1)[1].strip() for line in more if line.startswith("group:")), "") or "Other"
        found.append((name, (f.parent, about.strip(), group)))
    order = lambda t: (t[1][2] == "Other", GROUPS.index(t[1][2]) if t[1][2] in GROUPS else len(GROUPS), t[1][2], t[0])
    return dict(sorted(found, key=order))


def template(a):
    """makes a mod from a ready-made one, or lists those: pythonite template "Magic Wands\""""
    have = templates()
    plain = lambda s: re.sub(r"[^a-z0-9]", "", s.lower())
    if not a.template:
        say("Ready-made mods to start from:")
        wide, last = max(map(len, have)), None
        for n, (_, about, group) in have.items():
            if group != last:
                say(f"\n{group}")
                last = group
            say(f"  {n:<{wide}}  {about}")
        say(f"\nMake one with:  pythonite template \"{next(iter(have))}\"\nOr with a name of your own:  pythonite template \"{next(iter(have))}\" \"My Mod\"")
        return
    hit = next((n for n in have if plain(n) == plain(a.template)), None)
    if not hit:
        s = did_you_mean(a.template.title(), have)
        raise PythoniteError(f"there is no template called \"{a.template}\"" + (f". Did you mean \"{s}\"?" if s else "") + "\nThere are: " + ", ".join(have))
    root = create((a.name or hit).strip(), have[hit][0], wanted(a))
    say(f"Made {root.name}/ from {hit}: {have[hit][1]}\n\n  cd {root.name}\n  pythonite run      start Minecraft with it\n\nThe code is in {root.name}/src/. Change anything you like.")


def create(name: str, extra: Path | None = None, versions=(NEWEST,)) -> Path:
    modid = re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")
    if not re.fullmatch(r"[a-z][a-z0-9_]{1,63}", modid):
        raise PythoniteError(f"\"{name}\" can't be used as a mod name. Start with a letter, and use at least two letters or numbers")
    if modid in ("minecraft", "fabric", "pythonite", "java"):
        raise PythoniteError(f"\"{modid}\" is already taken by the game or by Pythonite")
    root = Path.cwd() / modid
    if root.exists() and any(root.iterdir()):
        raise PythoniteError(f"there is already a folder called {modid} here. Delete it, or choose another name")
    if root.exists():
        root.rmdir()
    title = name if name != name.lower() or " " in name else name.replace("_", " ").replace("-", " ").title()
    title = title.replace('"', "'")
    for base in (HERE / "templates/new", extra):
        if base:
            copy_files(base, root, modid, title)
    toml = root / "pythonite.toml"
    quoted = [f'"{v}"' for v in versions]
    toml.write_text(toml.read_text(encoding="utf-8").replace("{{minecraft}}", quoted[0] if len(quoted) == 1 else f"[{', '.join(quoted)}]"), encoding="utf-8")
    copy_files(HERE / "templates/editor", root, modid, title)
    for d in ("textures", "sounds"):
        (root / d).mkdir(exist_ok=True)
    p = Project.load(root)
    # ty doesn't load a project at all when a folder in its settings is missing
    (root / "typings").mkdir()
    (root / "typings/made-for.txt").write_text("nothing yet: pythonite build", encoding="utf-8")
    here = [t for t in map(toolchain, p.versions) if t.ready or (t.vdir / "client.jar").exists()]
    if here:
        for t in here:      # already downloaded, but maybe for an older Pythonite
            t.prepare()
        write_stubs(p)
    else:
        say("The first build or run downloads Minecraft and Fabric, which takes a few minutes.\nAfter that, your editor can complete Minecraft's names too.\n")
    return root


def copy_files(base: Path, root: Path, modid: str, title: str, keep=False):
    for f in sorted(base.rglob("*")):
        n = f.relative_to(base).as_posix().replace("dot_", ".")
        if f.is_file() and f.suffix != ".pyc" and n != "about.txt":
            t = root / n.removesuffix(".txt")
            if keep and t.exists():
                continue
            t.parent.mkdir(parents=True, exist_ok=True)
            if f.suffix in (".png", ".ogg"):
                t.write_bytes(f.read_bytes())
                continue
            t.write_text(f.read_text(encoding="utf-8").replace("{{id}}", modid).replace("{{name}}", title).replace("{{root}}", root.resolve().as_posix()), encoding="utf-8")


def editor_files(p: Project):
    """Settings that tell each editor where typings/ is. Yours are never changed."""
    copy_files(HERE / "templates/editor", p.root, p.id, p.name, keep=True)


def do_build(p: Project, testing=False):
    """Builds one version."""
    from .builder import build as make
    t = time.time()
    tc = toolchain(p)
    if p.tag:
        say(f"Minecraft {p.tag}")
    b = make(p, tc, testing)
    if not testing:
        missing = b.compiler.assets.stand_ins
        if missing:
            say("Using stand-in pictures for:\n" + "\n".join(f"  {x}" for x in missing))
        for picture, creature in b.compiler.assets.zombies.items():
            say(f"{creature} looks like a zombie, because there is no {picture}")
        n = len(unhinted(b.compiler))
        if n:
            say(f"{n} parameter{'s have' if n > 1 else ' has'} no type hint, so editors can't complete {'them' if n > 1 else 'it'}. To add what is known: pythonite hints")
        say(f"Built {b.jar.relative_to(p.root)} in {time.time() - t:.1f} s")
        if p.older:
            works = [v for v in (*p.older, p.minecraft) if number(v) >= number(b.since)]
            say(f"  works in Minecraft {', '.join(works)}" + (f"\n  {b.problem}" if b.problem else ""))
    return b, tc


def write_stubs(p: Project, force=False):
    """The typings/ folder, which lets editors complete Minecraft's names. It is a link to the shared cache.
    With several versions it has the names of all that are downloaded, and says which are not in every one."""
    from .settings import home, is_link, remember, share, tidy_typings
    from .toolchain import digest
    at = p.root / "typings"
    mark = at / "made-for.txt"
    if at.exists() and not is_link(at) and not mark.exists() and any(at.iterdir()):
        return      # somebody else's folder
    every = Project.load(p.root).versions
    have = [(v, toolchain(v)) for v in every]
    have = [x for x in have if x[1].ready or len(every) == 1] or [(p.main, toolchain(p.main))]
    names = [v.label if len(have) > 1 else v.minecraft for v, _ in have]
    want = f"{'+'.join(names)}-{digest(HERE / 'stubs.py', HERE / 'explain.py', HERE / 'api.pyi', HERE / 'names.py', *sorted((HERE / 'notes').glob('*.txt')))}-{have[-1][1].key.rsplit('-', 1)[-1]}"
    if not force and mark.exists() and mark.read_text(encoding="utf-8") == want:
        return
    shared = home() / "typings" / want
    if force or not (shared / "made-for.txt").exists():
        from .stubs import write
        ixs = [tc.index for _, tc in have]
        say(f"Writing the type files, so your editor knows the classes of Minecraft {', '.join(names)}" + (" (takes a while, only once)" if len(have) > 1 else ""))
        write(list(zip(names, ixs)) if len(have) > 1 else ixs[0], shared)
        (shared / "made-for.txt").write_text(want, encoding="utf-8")
    share(shared, at)
    remember(p.root)
    tidy_typings(shared)
    editor_files(p)


def config(a):
    """shows or changes the settings of this computer: pythonite config cache_location D:/pythonite"""
    from . import settings as S
    if a.key not in (None, "cache_location"):
        raise PythoniteError(f"there is no setting \"{a.key}\". There is: cache_location")
    now = S.home()
    if a.value is None:
        say(f"cache_location = {now}   ({S.size(now) / 1e6:.0f} MB, shared by all your mods)")
        if not a.key:
            say(f"\nTo change it:  pythonite config cache_location FOLDER\nTo go back:    pythonite config cache_location default\nSettings file: {S.base()[0] / 'config.json'}")
        return
    if os.environ.get("PYTHONITE_HOME"):
        raise PythoniteError("the environment variable PYTHONITE_HOME decides where the cache is. Remove it first.")
    new = S.cache_folder(a.value)
    if new.resolve() == now.resolve():
        say(f"The cache is already in {now}")
    elif now.resolve() in new.resolve().parents or new.resolve() in now.resolve().parents:
        raise PythoniteError(f"one of the folders is inside the other: {now} and {new}")
    else:
        if any((now / x).exists() for x in S.PARTS):
            say(f"Moving {S.size(now) / 1e6:.0f} MB from {now} to {new}")
            mods = [(r, (r / "typings").resolve().relative_to(now.resolve())) for r in S.projects() if S.is_link(r / "typings") and (r / "typings").exists() and (r / "typings").resolve().is_relative_to(now.resolve())]
            S.move(now, new)
            for r, x in mods:
                if (new / x).is_dir():
                    S.share(new / x, r / "typings")
        say(f"The cache is now in {new}")
    c = S.load()
    c.pop("cache_location", None)
    if a.value != "default":
        c["cache_location"] = str(new)
    S.save(c)


def unhinted(c) -> list:
    from .hints import missing
    return [x for m in c.prog.modules.values() for x in missing(c.prog, m)]


def hints(a):
    """adds the type hints that are known to your files, so editors can complete everything"""
    from .hints import missing, rewrite
    from .output import Compiler
    p = Project.find(Path.cwd())
    write_stubs(p)
    total = 0
    for v in reversed(p.versions):          # each version may have code of its own
        c = Compiler(toolchain(v).with_extras(v)[0], p.id, p.name, p.root, True, v.label, bool(v.older))      # with the tests
        c.assets.game_jar = toolchain(v).client_jar
        c.compile(p.sources)
        for m in c.prog.modules.values():
            todo = missing(c.prog, m)
            if todo:
                raw = m.path.read_bytes()
                new = rewrite(m.src, todo)
                m.path.write_bytes((b"\xef\xbb\xbf" if raw[:3] == b"\xef\xbb\xbf" else b"") + (new.replace("\n", "\r\n") if b"\r\n" in raw else new).encode())
                say(f"{m.path.relative_to(p.root).as_posix()}: added {len(todo)}")
                total += len(todo)
    if not total:
        say("Nothing to add")
    if c.prog.errors:
        say(f"Your code has {len(c.prog.errors)} mistake{'s' * (len(c.prog.errors) > 1)}, so some hints may be missing. See them with: pythonite build")


def chosen(a) -> list[Project]:
    p = Project.find(Path.cwd())
    ps = [p.pick(a.mc)] if a.mc else p.versions
    for x in ps:
        toolchain(x).prepare()
    write_stubs(p)
    return ps


def build(a):
    """builds the jar, or one jar for each Minecraft version"""
    ps, bad, ok = chosen(a), {}, []
    for p in ps:
        try:
            do_build(p)
            ok.append(p.label)
        except CompileErrors as e:
            say(f"  {len(e.errors)} mistake{'s' * (len(e.errors) > 1)}")
            for x in e.errors:
                bad.setdefault((x.path, x.line, x.message), (x, []))[1].append(p.label)
    if bad:
        for x, on in bad.values():
            x.only = ", ".join(on) if len(on) < len(ps) else ""
        e = CompileErrors([x for x, _ in bad.values()])
        e.built = ", ".join(ok)
        raise e


def mods_folder(p: Project, run: Path, jar: Path, tc, *more):
    """Puts your mod into run/mods, next to other mods you put there. Returns Java options for the other jars it needs."""
    from .builder import other_mods
    mods = run / "mods"
    mods.mkdir(parents=True, exist_ok=True)
    mine = mods / ".pythonite.txt"
    for n in mine.read_text(encoding="utf-8").splitlines() if mine.exists() else ():
        try:
            (mods / n).unlink(missing_ok=True)
        except PermissionError:
            raise PythoniteError(f"{n} is in use. Close the Minecraft window from the last run first.")
    if jar:
        shutil.copy2(jar, mods / jar.name)
    mine.write_text(jar.name if jar else "", encoding="utf-8")
    # The rest is used from where it is, instead of being copied into each project.
    return [f"-Dfabric.addMods={os.pathsep.join(map(str, [tc.fabric_api_jar, *other_mods([p.root / x for x in p.libraries]), *more]))}", f"-Dpythonite.envs={tc.home / 'envs'}"]


def run(a):
    """starts Minecraft with your mod, and puts your changes into it while it runs"""
    p = Project.find(Path.cwd()).pick(a.mc)
    toolchain(p).prepare()
    write_stubs(p)
    b, tc = do_build(p)
    while play(a, p, b, tc):
        p = Project.find(Path.cwd()).pick(a.mc)
        toolchain(p).prepare()
        b, tc = do_build(p)


def show_game(out, last):
    """Prints the lines of the game that are marked as about the mod (see Console.java), and keeps the newest of the rest."""
    for raw in out:
        line = raw.decode("utf-8", "replace").rstrip("\r\n")
        if line.startswith("\x02"):
            say(re.sub("\u00a7.", "", line[1:]))
        elif line:
            last.append(line)


def play(a, p: Project, b, tc) -> bool:
    """One start of the game. True: start it again."""
    import collections
    import queue
    import threading
    from .builder import build as make
    from .reload import Watch
    from .toolchain import java_env
    folder = p.run
    watch = Watch(p, b)
    agent, helper = tc.reloader()
    # the mod is used from its folder, so that its files can change while the game runs
    props = mods_folder(p, folder, None, tc, watch.mod, *watch.libraries, helper)
    shutil.rmtree(folder / "natives", ignore_errors=True)       # versions before 0.2 kept them here
    cmd = tc.client_command(folder, a.name)
    cmd[1:1] = [f"-javaagent:{agent}", f"-Dpythonite.reload={watch.folder.resolve()}", f"-Dpythonite.mod.id={p.id}", f"-Dpythonite.mod.name={p.name}", *props]
    say(f"Starting Minecraft {p.minecraft}. Keep this open: when you save a file, the change goes into the game.")
    if not a.log:
        say(f"Only what is about your mod is shown here. Minecraft's whole log is in {(folder / 'logs/latest.log').relative_to(p.root).as_posix()}, or use: pythonite run --log")
    game = subprocess.Popen(cmd, cwd=folder, env=java_env(), **({} if a.log else {"stdout": subprocess.PIPE, "stderr": subprocess.STDOUT}))
    last: collections.deque = collections.deque(maxlen=30)       # in case it stops before it can say why
    reader = None
    if not a.log:
        reader = threading.Thread(target=show_game, args=(game.stdout, last), daemon=True)
        reader.start()
    watch.alive = lambda: game.poll() is None
    typed: queue.Queue = queue.Queue()
    if sys.stdin:
        threading.Thread(target=lambda: [typed.put(line.strip().lower()) for line in iter(sys.stdin.readline, "")], daemon=True).start()

    def again():
        now = Project.find(Path.cwd()).pick(a.mc)
        return make(now, toolchain(now), reloading=True)

    restart = False
    try:
        while game.poll() is None:
            time.sleep(0.3)
            if watch.changed():
                told = watch.reload(again)
                if told:
                    say(f"[Pythonite] {told}")
            if not typed.empty() and typed.get() == "r":
                try:
                    again()
                except PythoniteError as e:
                    say((e.render() if hasattr(e, "render") else f"error: {e}") + "\nFix this first, then type r again.")
                    continue
                say("[Pythonite] Restarting Minecraft")
                restart = True
                watch.ask(quit=True)
                game.wait(120)
    except KeyboardInterrupt:
        game.wait(60)
    finally:
        if game.poll() is None:
            game.kill()
    r = game.returncode
    if reader:
        reader.join(5)
    if not restart and r not in (0, 130, 143, -2):
        crash = sorted((folder / "crash-reports").glob("*.txt"), key=lambda f: f.stat().st_mtime) if (folder / "crash-reports").exists() else []
        if crash and time.time() - crash[-1].stat().st_mtime < 120:
            raise PythoniteError(f"Minecraft crashed.\n{explain(crash[-1].read_text(encoding='utf-8', errors='replace'))}\nThe whole report: {crash[-1]}")
        tail = "".join(f"\n  {x}" for x in last)
        raise PythoniteError(f"Minecraft stopped with an error (code {r}). The log is in {folder / 'logs/latest.log'}{tail}")
    return restart


def explain(text: str) -> str:
    """The parts of a Java crash that matter to someone writing Python."""
    out, head = [], None
    for l in text.splitlines():
        if re.match(r"(Caused by: )?[\w.$]+(Exception|Error|Failed\w*)\b", l):
            head = l
        elif m := re.search(r"at (?:knot//)?pythonite\.mods\.([\w.$]+)\(([\w/]+\.py:\d+)\)", l):
            name = re.sub(r"lambda\$|\$\d+$", "", m[1].split(".")[-1])
            for x in (head, f"  at {m[2]} (in {name})"):
                if x and x not in out:
                    out.append(x)
            head = None
    return "\n".join(out[:12])


def test(a):
    """runs your @mod.test functions inside the game"""
    ps, bad = chosen(a), []
    for p in ps:
        try:
            test_one(p, a.timeout)
        except PythoniteError as e:
            if len(ps) == 1:
                raise
            bad.append(p.label)
            say("\n" + (e.render() if hasattr(e, "render") else f"error: {e}") + "\n")
    if bad:
        raise PythoniteError(f"the tests did not pass on Minecraft {', '.join(bad)}")


def test_one(p: Project, timeout: int):
    from .toolchain import java_env
    b, tc = do_build(p, testing=True)
    if not b.compiler.d.tests:
        raise PythoniteError("there are no tests yet. Write one like this:\n\n@mod.test\ndef works(test):\n    assert 1 + 1 == 2")
    run_ = p.build / "test/run"
    props = mods_folder(p, run_, b.jar, tc, tc.gametest_jar)
    report, log = run_ / "report.xml", run_ / "log.txt"
    say(f"Running {len(b.compiler.d.tests)} tests in Minecraft")
    with open(log, "wb") as f:
        try:
            subprocess.run(tc.server_command(*props, "-Dfabric-api.gametest", f"-Dfabric-api.gametest.report-file={report}"), cwd=run_, stdout=f, stderr=f, env=java_env(), timeout=timeout)
        except subprocess.TimeoutExpired:
            raise PythoniteError(f"the tests took longer than {timeout} seconds and were stopped. The log is in {log}")
    text = log.read_text(encoding="utf-8", errors="replace")
    if not report.exists():
        raise PythoniteError(f"Minecraft stopped before the tests ran.\n{explain(text)}\nThe log is in {log}")
    bad = n = 0
    for t in ET.parse(report).iter("testcase"):
        if not t.get("name").startswith(p.id + ":"):
            continue
        n += 1
        name = t.get("name").split("tests_", 1)[-1]
        f = t.find("failure")
        bad += f is not None
        why = re.sub(r"^\([-\d, ]+\) (.*?) on tick \d+$", r"\1", f.get("message")) if f is not None else ""
        say(f"  {'FAIL' if f is not None else 'ok  '} {name}{': ' + why if why else ''}")
    if bad:
        w = explain(text)
        raise PythoniteError(f"{bad} of {n} tests failed.\n{w}\nEverything the game printed is in {log}")
    for x in ("world", ".fabric", "logs"):      # about 15 MB that nobody needs now
        shutil.rmtree(run_ / x, ignore_errors=True)
    say(f"All {n} tests passed")


def download(a):
    """gets Minecraft versions ready in the cache: pythonite download 26.2 26.4"""
    from .settings import home
    from .toolchain import Toolchain
    from .versions import Versions
    v = Versions()
    todo = list(dict.fromkeys(v.newest(x) for x in a.versions)) or v.lines()
    say(f"Getting {', '.join(todo)}")
    bad = []
    for mc in todo:
        try:
            _, loader, api, _ = look_up(mc, v)
            say(f"Minecraft {mc}, Fabric Loader {loader}, Fabric API {api}")
            Toolchain(mc, loader, api).download()
        except PythoniteError as e:
            bad.append(mc)
            say(f"  problem: {e}")
    say(f"\nReady in {home()}: {', '.join(x for x in todo if x not in bad) or 'nothing'}")
    if bad:
        raise PythoniteError(f"not complete: {', '.join(bad)}. Run the same command again; it continues where it stopped.")


def install(a):
    """copies the jar into your normal Minecraft's mods folder"""
    p = Project.find(Path.cwd()).pick(a.mc)
    b, _ = do_build(p)
    if a.to:
        mods = Path(a.to).expanduser()
        mods = mods if mods.name == "mods" else mods / "mods"
    elif os.name == "nt":
        mods = Path(os.environ["APPDATA"]) / ".minecraft/mods"
    elif sys.platform == "darwin":
        mods = Path.home() / "Library/Application Support/minecraft/mods"
    else:
        mods = Path.home() / ".minecraft/mods"
    if not mods.parent.exists():
        raise PythoniteError(f"there is no Minecraft folder at {mods.parent}. If your launcher keeps it elsewhere, use: pythonite install --to FOLDER")
    mods.mkdir(exist_ok=True)
    for old in mods.glob(f"{p.id}-*.jar"):
        with zipfile.ZipFile(old) as z:
            same = "fabric.mod.json" in z.namelist() and json.loads(z.read("fabric.mod.json").decode("utf-8"), strict=False).get("id") == p.id
        if same:
            old.unlink()
    shutil.copy2(b.jar, mods / b.jar.name)
    say(f"Copied to {mods}")
    if not any("fabric-api" in f.name for f in mods.glob("*.jar")):
        say(f"This folder has no Fabric API. You also need Fabric Loader and Fabric API for Minecraft {p.minecraft}: https://fabricmc.net/use")


def java(a):
    """shows where the Java made from your code is"""
    p = Project.find(Path.cwd()).pick(a.mc)
    do_build(p)
    out = p.build / "work/java"
    for f in sorted(out.rglob("*.java")):
        say(f.relative_to(p.root))


def show(a):
    """lists what a Minecraft class can do: pythonite show Player"""
    from .explain import Notes
    from .helpers import fits, helpers
    from .index import ABSTRACT, PROTECTED, PUBLIC, T, show as sh, simple
    from .names import TYPES
    from .helpers import snake
    p = project_or_none()
    tc = toolchain(p, a.mc)
    p = next((x for x in p.versions if x.minecraft == tc.mc), None) if p else None
    ix = tc.with_extras(p)[0] if p else tc.index
    name, _, member = a.name.partition(".") if not a.name.startswith(("net.", "com.", "java.", "org.")) else (a.name, "", "")
    full = name.replace(".", "/")
    hits = [full] if ix.get(full) else [TYPES[name]] if name in TYPES else [n for n in ix.by_simple_name(name) if ix.get(n).flags & PUBLIC]
    if len(hits) > 1:
        mc = [h for h in hits if h.startswith("net/minecraft/")]
        hits = mc if len(mc) == 1 else hits
    if not hits:
        ix.by_simple_name("")
        s = did_you_mean(name, [k for k in ix._simple if k[:1].isupper()])
        raise PythoniteError(f"there is no class `{name}`" + (f". Did you mean `{s}`?" if s else f". Try: pythonite find {name}"))
    if len(hits) > 1:
        say(f"There are {len(hits)} classes called {name}. Pick one:")
        for h in hits:
            say(f"  pythonite show {h.replace('/', '.').replace('$', '.')}")
        return
    t, notes = T("class", hits[0]), Notes(ix)

    def tell(rows):
        """Everything about a few, or the first sentence about many."""
        for line, note in rows:
            if len(rows) > 12:
                say(f"{line:<58}  {note.short}".rstrip())
            else:
                say("\n".join([line, *("      " + l for l in note.lines())]))
    say(f"from {hits[0].rpartition('/')[0].replace('/', '.')} import {simple(hits[0]).split('.')[0]}" if name not in TYPES else f"{name} (from pythonite; in Java it is {hits[0].replace('/', '.')})")
    if notes.about(t.name):
        say(notes.about(t.name))
    word = (member or a.filter or "").lower().replace("_", "")
    match = lambda n: word in n.lower().replace("_", "")
    mine = [h for h in helpers(ix) if fits(ix, t, h) and match(h.name)]
    if mine:
        say("\nEasy helpers")
        seen, rows = set(), []
        for h in mine:
            line = f"  {h.signature()}" + (f" -> {sh(h.m.ret)}" if h.m.ret.name != "void" else "")
            if h.prop and (h.name in seen or h.m.name[0] == "s" and any(x.prop == h.prop and x.m.name[0] == "g" for x in mine)):
                continue
            seen.add(h.name)
            rows.append((line, notes.helper(h)))
        tell(rows)
    done = set()
    for x in ix.walk(t):
        i = ix.get(x.name)
        if not i or x.name == "java/lang/Object" and not member:
            continue
        rows = []
        for f in i.fields.values():
            if f.flags & (PUBLIC | PROTECTED) and match(f.name) and "$" not in f.name:
                rows.append((f"  {snake(f.name)}: {sh(f.type)}", notes.attribute(x.name, snake(f.name), f.name)))
        for n, ms in i.methods.items():
            for m in ms:
                k = (n, m.desc)
                if k in done or not m.flags & (PUBLIC | PROTECTED) or not match(n.replace("<init>", simple(x.name))) or "$" in n or n == "<clinit>" or n == "<init>" and x is not t:
                    continue
                done.add(k)
                ps = ", ".join(f"{snake(b)}: {sh(c)}" for b, c in zip(m.names or [f"arg{j}" for j in range(len(m.params))], m.params))
                rows.append((f"  {simple(x.name) if n == '<init>' else snake(n)}({ps})" + (f" -> {sh(m.ret)}" if m.ret.name != "void" else "") + ("   (static)" if m.static else "") + ("   (override me)" if m.flags & ABSTRACT else ""), notes.method(x.name, m)))
        if rows:
            say(f"\n{'From ' if x.name != t.name else ''}{simple(x.name)}")
            tell(rows)


def find(a):
    """searches Minecraft's classes and ids: pythonite find lightning"""
    from .index import PUBLIC
    tc = toolchain(mc=a.mc)
    ix, w = tc.index, a.text.lower().replace("_", "").replace(" ", "")
    ids = [(k, x) for k, v in ix.ids.items() for x in sorted(v) if w in x.replace("_", "")]
    if ids:
        say("Ids")
        for k, x in ids[:30]:
            say(f"  {k:<7} \"{x}\"")
        if len(ids) > 30:
            say(f"  and {len(ids) - 30} more")
    cs = sorted((n for n in ix.names() if w in n.rsplit("/", 1)[-1].lower() and n.startswith(("net/minecraft/", "net/fabricmc/fabric/api/")) and "$" not in n and ix.get(n).flags & PUBLIC), key=lambda n: (len(n.rsplit("/", 1)[-1]), n))
    if cs:
        say("Classes")
        for n in cs[:40]:
            pkg, _, c = n.rpartition("/")
            say(f"  from {pkg.replace('/', '.')} import {c}")
        if len(cs) > 40:
            say(f"  and {len(cs) - 40} more")
    if not ids and not cs:
        raise PythoniteError(f"nothing in Minecraft {tc.mc} is called \"{a.text}\"")


def editor(a):
    """sets up your editor again: typings/ and the settings that are missing"""
    p = Project.find(Path.cwd())
    write_stubs(p, force=True)


def doctor(a):
    """checks that everything Pythonite needs is there"""
    from .settings import home, size
    from .toolchain import java_version
    say(f"Pythonite  {__version__}, Python {sys.version.split()[0]}, {sys.platform}")
    p = project_or_none()
    say(f"Mod        {p.id} {p.version} in {p.root}" if p else "Mod        none in this folder")
    ts = [toolchain(x) for x in p.versions] if p else [toolchain()]
    say(f"Java       {java_version(ts[0].java)} in {ts[0].java}")
    for tc in ts:
        n = sum(1 for _ in tc.index.names())
        say(f"Minecraft  {tc.mc}, Fabric Loader {tc.loader}, Fabric API {tc.fapi}, {n} classes")
    say(f"Cache      {size(home()) / 1e6:.0f} MB in {home()}")
    say("Everything is ready")


def main(argv=None):
    for s in (sys.stdout, sys.stderr):
        if hasattr(s, "reconfigure"):
            s.reconfigure(errors="replace")
    ap = argparse.ArgumentParser(prog="pythonite", description="Write Minecraft mods in Python.")
    ap.add_argument("--version", action="version", version=f"pythonite {__version__}")
    sub = ap.add_subparsers(dest="cmd", metavar="command")
    for f in (new, template, run, build, test, install, download, hints, show, find, java, editor, config, doctor):
        c = sub.add_parser(f.__name__, help=f.__doc__, description=f.__doc__)
        c.set_defaults(f=f)
        if f in (new, template):
            c.add_argument("--mc", action="append", metavar="VERSIONS", help="the Minecraft versions, such as 26.1,26.4, instead of asking")
        if f is new:
            c.add_argument("name", help="the name of your mod, such as magic_wands")
        elif f is template:
            c.add_argument("template", nargs="?", help="which one; leave it out to see them all")
            c.add_argument("name", nargs="?", help="another name for your mod")
        elif f is config:
            c.add_argument("key", nargs="?", metavar="setting", help="cache_location")
            c.add_argument("value", nargs="?", help="a folder, or: default")
        elif f is run:
            c.add_argument("--name", default="Dev", help="the player name to use")
            c.add_argument("--log", action="store_true", help="show everything Minecraft writes, not only what is about your mod")
        elif f is test:
            c.add_argument("--timeout", type=int, default=600, help="seconds before giving up (600)")
        elif f is install:
            c.add_argument("--to", help="another Minecraft folder, for launchers with instances")
        elif f is show:
            c.add_argument("name", help="a class, or Class.word")
            c.add_argument("filter", nargs="?", help="only names with this in them")
        elif f is download:
            c.add_argument("versions", nargs="*", help="such as 26.4; leave it out for the newest of each line")
        elif f is find:
            c.add_argument("text")
        if f in (run, build, test, install, show, find, java):
            c.add_argument("--mc", metavar="VERSION", help="only this Minecraft version, such as 26.3")
    a = ap.parse_args(argv)
    if not a.cmd:
        ap.print_help()
        return 0
    try:
        a.f(a)
        return 0
    except (CompileErrors, CompileError) as e:
        print("\n" + e.render(), file=sys.stderr)
    except PythoniteError as e:
        print(f"\nerror: {e}", file=sys.stderr)
    except KeyboardInterrupt:
        print()
    except BrokenPipeError:
        os.dup2(os.open(os.devnull, os.O_WRONLY), 1)
    return 1
