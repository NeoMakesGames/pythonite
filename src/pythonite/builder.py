"""Builds a project into a jar."""
from __future__ import annotations

import os
import shutil
import zipfile
from pathlib import Path

from .errors import CompileError, CompileErrors, PythoniteError
from .output import Compiler
from .project import Project
from .toolchain import HERE, Toolchain, run_java


class Built:
    def __init__(self, jar: Path, compiler: Compiler):
        self.jar, self.compiler = jar, compiler


def build(p: Project, tc: Toolchain | None = None, testing=False) -> Built:
    tc = tc or Toolchain(p.minecraft, p.loader, p.fabric_api)
    c = Compiler(tc.index, p.id, p.name, p.root, testing)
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
    rt = out / "helpers" / base / "rt"
    rt.mkdir(parents=True)
    for f in (HERE / "runtime/pythonite/rt").glob("*.java"):
        t = f.read_text(encoding="utf-8").replace("package pythonite.rt;", f"package {c.base}.rt;").replace("pythonite.rt.", f"{c.base}.rt.")
        (rt / f.name).write_text(t, encoding="utf-8")
    listing, maps = [], []
    for path, jf in files.items():
        t = src / f"{path}.java"
        t.parent.mkdir(parents=True, exist_ok=True)
        t.write_text(c.tidy(jf), encoding="utf-8")
        listing.append(str(t))
        maps.append(f"S\t{path.rpartition('/')[0]}/{jf.name}.java\t{jf.py}")
        maps += [f"{a}\t{b}" for a, b in jf.map]
    own = p.root / "java"
    listing += [str(f) for f in sorted(own.rglob("*.java"))] if own.exists() else []
    w = lambda n, t: (out / n).write_text(t, encoding="utf-8")
    w("sources.txt", "\n".join(listing))
    w("lines.txt", "\n".join(maps))
    w("access.txt", c.widener())
    libs = [p.root / x for x in p.libraries]
    for x in libs:
        if not x.exists():
            raise PythoniteError(f"pythonite.toml lists {x.name} under libraries, but {x} does not exist")
    w("args.txt", "\n".join(f"{k}={v}" for k, v in {
        "out": classes, "cp": os.pathsep.join(map(str, [*tc.compile_path(), *libs])), "src": out / "sources.txt", "widener": out / "access.txt", "widened": out / "widened",
        "lines": out / "lines.txt", "sourcepath": os.pathsep.join([str(out / "helpers"), str(own)])}.items()))
    r = run_java(tc.java, ["-Xmx1g", "-cp", tc.tool, "PyTool", "build", out / "args.txt"], capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode:
        raise java_errors(r, files, src, p)
    res = c.resources(p)
    jar = p.build / (f"{p.id}-{p.version}.jar" if not testing else "test/mod.jar")
    tmp = jar.with_suffix(".tmp")
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
        for n in sorted({**{f.relative_to(classes).as_posix(): f for f in classes.rglob("*.class")}, **res}):
            i = zipfile.ZipInfo(n, (2026, 1, 1, 0, 0, 0))
            i.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(i, res[n] if n in res else (classes / n).read_bytes())
        for x in libs:
            z.write(x, f"META-INF/jars/{x.name}")
    try:
        tmp.replace(jar)
    except PermissionError:
        raise PythoniteError(f"{jar.name} is in use. Close Minecraft and build again.")
    return Built(jar, c)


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
