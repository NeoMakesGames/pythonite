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
from .project import Project

HERE = Path(__file__).parent


def say(*a):
    print(*a, flush=True)


def toolchain(p: Project | None = None):
    from .toolchain import Toolchain
    p = p or project_or_none() or Project(Path.cwd())
    return Toolchain(p.minecraft, p.loader, p.fabric_api)


def project_or_none():
    try:
        return Project.find(Path.cwd())
    except PythoniteError:
        return None


# ---------------------------------------------------------------------- commands

def new(a):
    """makes a new mod"""
    name = a.name.strip()
    modid = re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")
    if not re.fullmatch(r"[a-z][a-z0-9_]{1,63}", modid):
        raise PythoniteError(f"\"{name}\" can't be used as a mod name. Start with a letter, and use at least two letters or numbers")
    if modid in ("minecraft", "fabric", "pythonite", "java"):
        raise PythoniteError(f"\"{modid}\" is already taken by the game or by Pythonite")
    root = Path.cwd() / modid
    if root.exists() and any(root.iterdir()):
        raise PythoniteError(f"there is already a folder called {modid} here. Delete it, or choose another name")
    title = name if name != name.lower() or " " in name else name.replace("_", " ").replace("-", " ").title()
    for f in sorted((HERE / "templates/new").rglob("*")):
        if f.is_file() and f.suffix != ".pyc":
            t = root / f.relative_to(HERE / "templates/new").as_posix().replace("dot_", ".").removesuffix(".txt")
            t.parent.mkdir(parents=True, exist_ok=True)
            t.write_text(f.read_text(encoding="utf-8").replace("{{id}}", modid).replace("{{name}}", title.replace('"', "'")), encoding="utf-8")
    for d in ("textures", "sounds"):
        (root / d).mkdir()
    say(f"Made {modid}/\n\n  cd {modid}\n  pythonite run      start Minecraft with your mod\n\nYour code is in {modid}/src/main.py. The first run downloads Minecraft and Fabric, which takes a few minutes.")


def do_build(p: Project, testing=False):
    from .builder import build as make
    from .toolchain import Toolchain
    t = time.time()
    tc = Toolchain(p.minecraft, p.loader, p.fabric_api)
    write_stubs(p, tc)
    b = make(p, tc, testing)
    if not testing:
        missing = b.compiler.assets.stand_ins
        if missing:
            shown = ", ".join(missing[:6]) + (f" and {len(missing) - 6} more" if len(missing) > 6 else "")
            say(f"Using stand-in pictures for {shown}")
        say(f"Built {b.jar.relative_to(p.root)} in {time.time() - t:.1f} s")
    return b, tc


def write_stubs(p: Project, tc, force=False):
    """The typings/ folder, which lets editors complete Minecraft's names."""
    mark = p.root / "typings" / "made-for.txt"
    from .toolchain import digest
    want = f"{tc.key} {digest(HERE / 'stubs.py', HERE / 'api.pyi', HERE / 'names.py')}"
    if not force and mark.exists() and mark.read_text() == want:
        return
    if not force and (p.root / "typings").exists() and not mark.exists() and any((p.root / "typings").iterdir()):
        return      # somebody else's folder
    from .stubs import write
    ix = tc.index
    say("Writing typings/ so your editor knows Minecraft's classes")
    write(ix, p.root / "typings")
    mark.write_text(want)


def build(a):
    """builds the jar"""
    do_build(Project.find(Path.cwd()))


def mods_folder(p: Project, run: Path, jar: Path, tc, *more):
    """Puts exactly the jars this run needs into run/mods, and keeps other mods you put there."""
    from .builder import other_mods
    mods = run / "mods"
    mods.mkdir(parents=True, exist_ok=True)
    mine = mods / ".pythonite.txt"
    for n in mine.read_text(encoding="utf-8").splitlines() if mine.exists() else ():
        try:
            (mods / n).unlink(missing_ok=True)
        except PermissionError:
            raise PythoniteError(f"{n} is in use. Close the Minecraft window from the last run first.")
    libs = [x for x in other_mods([p.root / x for x in p.libraries])]
    jars = [jar, tc.fabric_api_jar, *libs, *more]
    for j in jars:
        shutil.copy2(j, mods / j.name)
    mine.write_text("\n".join(j.name for j in jars), encoding="utf-8")


def run(a):
    """starts Minecraft with your mod"""
    from .toolchain import java_env
    p = Project.find(Path.cwd())
    b, tc = do_build(p)
    folder = p.root / "run"
    mods_folder(p, folder, b.jar, tc)
    cmd = tc.client_command(folder, a.name)
    say("Starting Minecraft. Your changes appear after you run this again.")
    r = subprocess.run(cmd, cwd=folder, env=java_env())
    if r.returncode not in (0, 130, 143):
        crash = sorted((folder / "crash-reports").glob("*.txt"), key=lambda f: f.stat().st_mtime) if (folder / "crash-reports").exists() else []
        if crash and time.time() - crash[-1].stat().st_mtime < 120:
            raise PythoniteError(f"Minecraft crashed.\n{explain(crash[-1].read_text(encoding='utf-8', errors='replace'))}\nThe whole report: {crash[-1]}")
        raise PythoniteError(f"Minecraft stopped with an error (code {r.returncode}). The log is in {folder / 'logs/latest.log'}")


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
    from .toolchain import java_env
    p = Project.find(Path.cwd())
    b, tc = do_build(p, testing=True)
    if not b.compiler.d.tests:
        raise PythoniteError("there are no tests yet. Write one like this:\n\n@mod.test\ndef works(test):\n    assert 1 + 1 == 2")
    run_ = p.build / "test/run"
    mods_folder(p, run_, b.jar, tc, tc.gametest_jar)
    report, log = run_ / "report.xml", run_ / "log.txt"
    say(f"Running {len(b.compiler.d.tests)} tests in Minecraft")
    with open(log, "wb") as f:
        try:
            subprocess.run(tc.server_command("-Dfabric-api.gametest", f"-Dfabric-api.gametest.report-file={report}"), cwd=run_, stdout=f, stderr=f, env=java_env(), timeout=a.timeout)
        except subprocess.TimeoutExpired:
            raise PythoniteError(f"the tests took longer than {a.timeout} seconds and were stopped. The log is in {log}")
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
    say(f"All {n} tests passed")


def install(a):
    """copies the jar into your normal Minecraft's mods folder"""
    p = Project.find(Path.cwd())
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
    p = Project.find(Path.cwd())
    do_build(p)
    out = p.build / "work/java"
    for f in sorted(out.rglob("*.java")):
        say(f.relative_to(p.root))


def show(a):
    """lists what a Minecraft class can do: pythonite show Player"""
    from .helpers import docs, fits, helpers
    from .index import ABSTRACT, PROTECTED, PUBLIC, T, show as sh, simple
    from .names import TYPES
    from .helpers import snake
    p = project_or_none()
    tc = toolchain(p)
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
    t = T("class", hits[0])
    say(f"from {hits[0].rpartition('/')[0].replace('/', '.')} import {simple(hits[0]).split('.')[0]}" if name not in TYPES else f"{name} (from pythonite; in Java it is {hits[0].replace('/', '.')})")
    word = (member or a.filter or "").lower().replace("_", "")
    match = lambda n: word in n.lower().replace("_", "")
    mine = [h for h in helpers(ix) if fits(ix, t, h) and match(h.name)]
    if mine:
        say("\nEasy helpers")
        seen = set()
        for h in mine:
            line = f"  {h.signature()}" + (f" -> {sh(h.m.ret)}" if h.m.ret.name != "void" else "")
            if h.prop and (h.name in seen or h.m.name[0] == "s" and any(x.prop == h.prop and x.m.name[0] == "g" for x in mine)):
                continue
            seen.add(h.name)
            say(f"{line:<58} {h.doc}".rstrip())
    done = set()
    for x in ix.walk(t):
        i = ix.get(x.name)
        if not i or x.name == "java/lang/Object" and not member:
            continue
        rows = []
        for f in i.fields.values():
            if f.flags & (PUBLIC | PROTECTED) and match(f.name) and "$" not in f.name:
                rows.append(f"  {snake(f.name)}: {sh(f.type)}")
        for n, ms in i.methods.items():
            for m in ms:
                k = (n, m.desc)
                if k in done or not m.flags & (PUBLIC | PROTECTED) or not match(n.replace("<init>", simple(x.name))) or "$" in n or n == "<clinit>" or n == "<init>" and x is not t:
                    continue
                done.add(k)
                ps = ", ".join(f"{snake(b)}: {sh(c)}" for b, c in zip(m.names or [f"arg{j}" for j in range(len(m.params))], m.params))
                rows.append(f"  {simple(x.name) if n == '<init>' else snake(n)}({ps})" + (f" -> {sh(m.ret)}" if m.ret.name != "void" else "") + ("   (static)" if m.static else "") + ("   (override me)" if m.flags & ABSTRACT else ""))
        if rows:
            say(f"\n{'From ' if x.name != t.name else ''}{simple(x.name)}")
            say("\n".join(rows))


def find(a):
    """searches Minecraft's classes and ids: pythonite find lightning"""
    from .index import PUBLIC
    tc = toolchain()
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


def stubs(a):
    """writes typings/ again, for your editor"""
    p = Project.find(Path.cwd())
    write_stubs(p, toolchain(p), force=True)


def doctor(a):
    """checks that everything Pythonite needs is there"""
    from .toolchain import home, java_version
    say(f"Pythonite  {__version__}, Python {sys.version.split()[0]}, {sys.platform}")
    p = project_or_none()
    say(f"Mod        {p.id} {p.version} in {p.root}" if p else "Mod        none in this folder")
    tc = toolchain(p)
    say(f"Java       {java_version(tc.java)} in {tc.java}")
    say(f"Minecraft  {tc.mc}, Fabric Loader {tc.loader}, Fabric API {tc.fapi}")
    n = sum(1 for _ in tc.index.names())
    say(f"Classes    {n} known")
    size = sum(f.stat().st_size for f in home().rglob("*") if f.is_file())
    say(f"Downloads  {size / 1e6:.0f} MB in {home()}")
    say("Everything is ready")


def main(argv=None):
    for s in (sys.stdout, sys.stderr):
        if hasattr(s, "reconfigure"):
            s.reconfigure(errors="replace")
    ap = argparse.ArgumentParser(prog="pythonite", description="Write Minecraft mods in Python.")
    ap.add_argument("--version", action="version", version=f"pythonite {__version__}")
    sub = ap.add_subparsers(dest="cmd", metavar="command")
    for f in (new, run, build, test, install, show, find, java, stubs, doctor):
        c = sub.add_parser(f.__name__, help=f.__doc__, description=f.__doc__)
        c.set_defaults(f=f)
        if f is new:
            c.add_argument("name", help="the name of your mod, such as magic_wands")
        elif f is run:
            c.add_argument("--name", default="Dev", help="the player name to use")
        elif f is test:
            c.add_argument("--timeout", type=int, default=600, help="seconds before giving up (600)")
        elif f is install:
            c.add_argument("--to", help="another Minecraft folder, for launchers with instances")
        elif f is show:
            c.add_argument("name", help="a class, or Class.word")
            c.add_argument("filter", nargs="?", help="only names with this in them")
        elif f is find:
            c.add_argument("text")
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
