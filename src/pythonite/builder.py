"""Builds a project into a jar."""
from __future__ import annotations

import io
import json
import os
import re
import shutil
import zipfile
from dataclasses import replace
from pathlib import Path

from .errors import CompileError, CompileErrors, PythoniteError
from .output import Compiler
from .project import Project
from .versions import number
from .toolchain import Toolchain, run_java


class Built:
    def __init__(self, jar: Path, compiler: Compiler):
        self.jar, self.compiler = jar, compiler


def build(p: Project, tc: Toolchain | None = None, testing=False, reloading=False) -> Built:
    p = p.pick(tc and tc.mc)
    tc = tc or Toolchain(p.minecraft, p.loader, p.fabric_api)
    index, libs = tc.with_extras(p)
    c = Compiler(index, p.id, p.name, p.root, testing, p.label, bool(p.older))
    c.assets.game_jar = tc.client_jar
    c.compile(p.sources)
    files = c.java_files()
    if c.prog.errors:
        raise CompileErrors(c.prog.errors)
    out = p.build / ("test" if testing else "work")
    shutil.rmtree(out, ignore_errors=True)
    src, classes = out / "java", out / "classes"
    classes.mkdir(parents=True)
    base = c.base.replace(".", "/")
    # Pythonite's helpers go into the mod itself, under its own name, so mods never clash.
    tc.helpers(out / "helpers" / base / "rt", f"{c.base}.rt")
    listing, maps, texts = [], [], {}
    for path, jf in files.items():
        t = src / f"{path}.java"
        t.parent.mkdir(parents=True, exist_ok=True)
        texts[path] = c.tidy(jf)
        t.write_text(texts[path], encoding="utf-8")
        listing.append(str(t))
        maps.append(f"S\t{path.rpartition('/')[0]}/{jf.name}.java\t{jf.py}")
        maps += [f"{a}\t{b}" for a, b in jf.map]
    own = p.root / "java"
    listing += [str(f) for f in sorted(own.rglob("*.java"))] if own.exists() else []
    w = lambda n, t: (out / n).write_text(t, encoding="utf-8")
    w("sources.txt", "\n".join(listing))
    w("lines.txt", "\n".join(maps))
    w("access.txt", c.widener())
    w("args.txt", "\n".join(f"{k}={v}" for k, v in {
        "out": classes, "cp": os.pathsep.join(map(str, [*tc.compile_path(), *libs])), "src": out / "sources.txt", "widener": out / "access.txt", "widened": out / "widened",
        "lines": out / "lines.txt", "sourcepath": os.pathsep.join([str(out / "helpers"), str(own)])}.items()))
    r = run_java(tc.java, ["-Xmx1g", "-cp", tc.tool, "PyTool", "build", out / "args.txt"], capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode:
        raise java_errors(r, files, src, p)
    since, problem = (p.minecraft, "") if testing or reloading else oldest(p, tc, classes, out / "access.txt")
    conf = replace(p, accepts=p.accepts if since == p.minecraft else f"~{since}")
    mods, plain = other_mods(libs), []
    for x in libs:
        if x not in mods:
            plain.append((f"META-INF/jars/{x.name}", wrapped(x)))
    res = c.resources(conf, mods.values(), [n for n, _ in plain])
    jar = p.build / "test/mod.jar" if testing else p.build / "reload/mod.jar" if reloading else p.jar
    jar.parent.mkdir(parents=True, exist_ok=True)
    tmp = jar.with_suffix(".tmp")
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
        for n in sorted({**{f.relative_to(classes).as_posix(): f for f in classes.rglob("*.class")}, **res}):
            i = zipfile.ZipInfo(n, (2026, 1, 1, 0, 0, 0))
            i.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(i, res[n] if n in res else (classes / n).read_bytes())
        for n, b in plain:
            z.writestr(n, b)
    try:
        tmp.replace(jar)
    except PermissionError:
        raise PythoniteError(f"{jar.name} is in use. Close Minecraft and build again.")
    b = Built(jar, c)
    b.since, b.problem, b.java = since, problem, texts
    return b


def oldest(p: Project, tc: Toolchain, classes: Path, access: Path) -> tuple[str, str]:
    """The oldest patch of the same line that has everything this mod uses, and why it is not an older one."""
    since = p.minecraft
    for mc in sorted(p.older, key=number, reverse=True):
        try:
            other = Toolchain(mc, p.loader, p.older[mc])
            bad = tc.fits(other, classes, access)
        except PythoniteError as e:
            return since, f"{mc} could not be checked: {str(e).splitlines()[0]}"
        if bad:
            return since, f"{mc} is different in " + ", ".join(bad[:3]) + (f" and {len(bad) - 3} more" if len(bad) > 3 else "")
        since = mc
    return since, ""


def other_mods(libs) -> dict:
    """The libraries that are Fabric mods, with their ids. Players install those themselves."""
    out = {}
    for x in libs:
        with zipfile.ZipFile(x) as z:
            if "fabric.mod.json" in z.namelist():
                out[x] = json.loads(z.read("fabric.mod.json").decode("utf-8"), strict=False)["id"]
    return out


def wrapped(x: Path) -> bytes:
    """A plain Java library, made loadable from inside a mod jar."""
    n = re.sub(r"[^a-z0-9_-]+", "_", x.stem.lower()).strip("_-")[:60]
    b = io.BytesIO()
    with zipfile.ZipFile(x) as old, zipfile.ZipFile(b, "w", zipfile.ZIP_DEFLATED) as new:
        for i in old.infolist():
            if not i.is_dir() and not i.filename.upper().endswith((".SF", ".RSA", ".DSA")):
                new.writestr(zipfile.ZipInfo(i.filename, i.date_time), old.read(i))
        new.writestr(zipfile.ZipInfo("fabric.mod.json", (2026, 1, 1, 0, 0, 0)), json.dumps({"schemaVersion": 1, "id": f"lib-{n}", "version": "1.0.0", "name": x.stem, "custom": {"fabric-loom:generated": True}}))
    return b.getvalue()


def java_errors(r, files, src, p: Project):
    """Turns javac's messages into messages about Python lines."""
    out, by_path = [], {str(src / f"{k}.java"): jf for k, jf in files.items()}
    for l in r.stdout.splitlines():
        t = l.split("\t", 3)
        if t[0] != "ERR":
            continue
        jf, n = by_path.get(t[1]), int(t[2])
        e = CompileError(t[3])
        if jf:
            hit = [b for a, b in jf.map if a <= n]
            e.line, e.path = hit[-1] if hit else None, p.root / "src" / jf.py
            e.message = f"Java did not accept this: {t[3]}"
            e.hint = f"the Java made from this line is at {t[1]}:{n}"
        else:
            e.path, e.line = Path(t[1]) if t[1] else None, n
        out.append(e)
    return CompileErrors(out) if out else PythoniteError("the Java compiler stopped:\n" + (r.stderr or r.stdout)[-3000:])
