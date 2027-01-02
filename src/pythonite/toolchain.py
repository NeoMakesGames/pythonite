"""Finds or downloads what a build needs: a JDK, Minecraft, Fabric and the class index."""
from __future__ import annotations

import concurrent.futures as cf
import hashlib
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tarfile
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

from .errors import PythoniteError
from .index import Index
from .settings import home
from .versions import java_for

HERE = Path(__file__).parent
MOJANG = "https://piston-meta.mojang.com/mc/game/version_manifest_v2.json"
FABRIC = "https://maven.fabricmc.net/"
WINDOWS = os.name == "nt"
JAVA = 25


def say(text):
    print(text, flush=True)


# ---------------------------------------------------------------------- downloads

def fetch(url: str, dest: Path, sha1: str | None = None, quiet=False) -> Path:
    """Downloads a file once. Partial downloads never end up in the cache."""
    if dest.exists() and (sha1 is None or dest.stat().st_size):
        return dest
    if os.environ.get("PYTHONITE_OFFLINE"):
        raise PythoniteError(f"{dest.name} is not downloaded yet, and PYTHONITE_OFFLINE is set")
    if not quiet:
        say(f"  downloading {dest.name}")
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_name(dest.name + f".{os.getpid()}.part")
    err = None
    for _ in range(3):
        try:
            h = hashlib.sha1()
            req = urllib.request.Request(url, headers={"User-Agent": "pythonite"})
            with urllib.request.urlopen(req, timeout=60) as r, open(tmp, "wb") as f:
                while b := r.read(1 << 16):
                    h.update(b)
                    f.write(b)
            if sha1 and h.hexdigest() != sha1:
                raise OSError("the file arrived damaged")
            tmp.replace(dest)
            return dest
        except (OSError, urllib.error.URLError) as e:
            err = e
            tmp.unlink(missing_ok=True)
            if isinstance(e, urllib.error.HTTPError) and e.code == 404:
                break
    raise PythoniteError(f"could not download {url}\n  {err}\n  Check your internet connection and try again.")


def fetch_all(jobs, what):
    jobs = [j for j in jobs if not j[1].exists()]
    if not jobs:
        return
    say(f"  downloading {len(jobs)} {what}")
    with cf.ThreadPoolExecutor(16) as ex:
        done = 0
        for f in cf.as_completed([ex.submit(fetch, *j, quiet=True) for j in jobs]):
            f.result()
            done += 1
            if done % 500 == 0:
                say(f"    {done} of {len(jobs)}")


# ---------------------------------------------------------------------- Java

def java_version(home_: Path) -> int:
    exe = home_ / "bin" / ("java.exe" if WINDOWS else "java")
    if not exe.exists() or not (home_ / "bin" / ("javac.exe" if WINDOWS else "javac")).exists():
        return 0
    try:
        out = subprocess.run([exe, "-version"], capture_output=True, text=True, timeout=30)
        m = re.search(r'version "(\d+)', out.stderr + out.stdout)
        return int(m[1]) if m else 0
    except (OSError, subprocess.SubprocessError):
        return 0


def find_java() -> Path:
    """A JDK 25, the version Minecraft uses: the cached choice, an installed one, or a fresh download."""
    memo = home() / "java.txt"
    if memo.exists():
        p = Path(memo.read_text().strip())
        if (p / "bin").exists() and java_version(p) == JAVA:
            return p
    spots = [Path(os.environ[v]) for v in ("PYTHONITE_JAVA", "JAVA_HOME") if os.environ.get(v)]
    w = shutil.which("javac")
    if w:
        spots.append(Path(w).resolve().parent.parent)
    roots = [home() / "jdk", Path.home() / ".jdks", Path("/usr/lib/jvm"), Path("/Library/Java/JavaVirtualMachines")]
    if WINDOWS:
        for v in ("ProgramFiles", "LOCALAPPDATA"):
            b = Path(os.environ.get(v, "C:/Program Files"))
            roots += [b / n for n in ("Java", "Eclipse Adoptium", "Microsoft", "Zulu", "BellSoft", "Amazon Corretto", "Programs/Eclipse Adoptium")]
    for r in roots:
        if r.is_dir():
            spots += [y for x in sorted(r.iterdir(), reverse=True) for y in (x, x / "Contents/Home")]
    for p in spots:
        if java_version(p) == JAVA:
            memo.parent.mkdir(parents=True, exist_ok=True)
            memo.write_text(str(p))
            return p
    return install_java()


def install_java() -> Path:
    osn = {"Windows": "windows", "Darwin": "mac"}.get(platform.system(), "linux")
    arch = "aarch64" if platform.machine().lower() in ("arm64", "aarch64") else "x64"
    say(f"No JDK {JAVA} found, so Pythonite gets one (Eclipse Temurin, about 200 MB, only for Pythonite).")
    a = fetch(f"https://api.adoptium.net/v3/binary/latest/{JAVA}/ga/{osn}/{arch}/jdk/hotspot/normal/eclipse", home() / f"downloads/jdk{JAVA}.{'zip' if WINDOWS else 'tar.gz'}")
    out = home() / "jdk"
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    if WINDOWS:
        with zipfile.ZipFile(a) as z:
            z.extractall(out)
    else:
        with tarfile.open(a) as t:
            t.extractall(out, filter="tar")
    a.unlink()
    return find_java()


def java_env():
    """Settings meant for other Java programs should not leak into ours."""
    return {k: v for k, v in os.environ.items() if k not in ("_JAVA_OPTIONS", "JAVA_TOOL_OPTIONS", "CLASSPATH")}


def run_java(java: Path, args, **kw):
    return subprocess.run([str(java / "bin" / "java"), *map(str, args)], env=java_env(), **kw)


# ---------------------------------------------------------------------- Minecraft and Fabric

def digest(*paths) -> str:
    h = hashlib.sha1()
    for p in paths:
        h.update(p.name.encode() + p.read_bytes())
    return h.hexdigest()[:12]


def maven(coord: str) -> str:
    g, a, v, *c = coord.split(":")
    return f"{g.replace('.', '/')}/{a}/{v}/{a}-{v}{'-' + c[0] if c else ''}.jar"


def allowed(rules) -> bool:
    if not rules:
        return True
    osn = {"Windows": "windows", "Darwin": "osx"}.get(platform.system(), "linux")
    ok = False
    for r in rules:
        o = r.get("os", {})
        arch = {"amd64": "x86_64", "arm64": "aarch64"}.get(platform.machine().lower(), platform.machine().lower())
        if o.get("name", osn) == osn and o.get("arch", arch) in (arch, "x86_64" if arch == "x86_64" else arch) and not r.get("features"):
            ok = r["action"] == "allow"
    return ok


class Toolchain:
    def __init__(self, minecraft: str, loader: str, fabric_api: str):
        self.mc, self.loader, self.fapi = minecraft, loader, fabric_api
        self.home = home()
        self.lib = self.home / "libraries"
        self.vdir = self.home / "minecraft" / minecraft
        self.java = find_java()
        self._index = None

    # -- files
    @property
    def version_json(self) -> dict:
        f = self.vdir / f"{self.mc}.json"
        if not f.exists():
            m = self.vdir / "manifest.json"
            m.unlink(missing_ok=True)
            data = json.loads(fetch(MOJANG, m).read_text())
            v = next((v for v in data["versions"] if v["id"] == self.mc), None)
            if not v:
                raise PythoniteError(f"Minecraft {self.mc} does not exist. The newest release is {data['latest']['release']}.")
            fetch(v["url"], f, v["sha1"])
        return json.loads(f.read_text(encoding="utf-8"))

    @property
    def client_jar(self) -> Path:
        d = self.version_json["downloads"]["client"]
        return fetch(d["url"], self.vdir / "client.jar", d["sha1"])

    def libraries(self) -> list[Path]:
        jobs = []
        for l in self.version_json["libraries"]:
            a = l.get("downloads", {}).get("artifact")
            if a and allowed(l.get("rules")):
                jobs.append((a["url"], self.lib / a["path"], a["sha1"]))
        fetch_all(jobs, "Minecraft libraries")
        return [j[1] for j in jobs]

    def fabric_maven(self, coord, sha1=None) -> Path:
        p = maven(coord)
        return fetch(FABRIC + p, self.lib / p, sha1)

    def loader_libs(self) -> list[Path]:
        jar = self.fabric_maven(f"net.fabricmc:fabric-loader:{self.loader}")
        with zipfile.ZipFile(jar) as z:
            info = json.loads(z.read("fabric-installer.json"))
            extra = self.home / "extracted" / f"loader-{self.loader}"
            nested = [n for n in z.namelist() if n.startswith("META-INF/jars/") and n.endswith(".jar")]
            self.extras = []
            for n in nested:
                t = extra / Path(n).name
                if not t.exists():
                    t.parent.mkdir(parents=True, exist_ok=True)
                    t.write_bytes(z.read(n))
                self.extras.append(t)
        return [jar] + [self.fabric_maven(l["name"], l.get("sha1")) for l in info["libraries"]["common"]]

    @property
    def fabric_api_jar(self) -> Path:
        return self.fabric_maven(f"net.fabricmc.fabric-api:fabric-api:{self.fapi}")

    def fabric_modules(self) -> list[Path]:
        out = self.home / "extracted" / f"fabric-api-{self.fapi}"
        if not (out / "done").exists():
            out.mkdir(parents=True, exist_ok=True)
            with zipfile.ZipFile(self.fabric_api_jar) as z:
                for n in z.namelist():
                    if n.startswith("META-INF/jars/") and n.endswith(".jar"):
                        (out / Path(n).name).write_bytes(z.read(n))
            (out / "done").touch()
        return sorted(out.glob("*.jar"))

    @property
    def gametest_jar(self) -> Path:
        return self.test_module("gametest", "fabric-gametest-api-v1")

    def test_module(self, folder, name) -> Path:
        """Fabric's test modules are not part of the normal download; their versions are in the pom."""
        base = f"net/fabricmc/fabric-api/fabric-api/{self.fapi}/fabric-api-{self.fapi}.pom"
        local = sorted((self.home / "extracted" / f"{folder}-{self.fapi}").glob("*.jar"))
        if local:
            return local[0]
        pom = fetch(FABRIC + base, self.lib / base).read_text()
        m = re.search(rf"<artifactId>{name}</artifactId>\s*<version>([^<]+)</version>", pom)
        if not m:
            raise PythoniteError("this Fabric API version has no test module")
        p = maven(f"net.fabricmc.fabric-api:{name}:{m[1]}")
        return fetch(FABRIC + p, self.home / "extracted" / f"{folder}-{self.fapi}" / Path(p).name)

    def download(self):
        """Everything needed to build and test, without the game's sounds."""
        self.client_jar, self.libraries(), self.loader_libs(), self.fabric_modules(), self.gametest_jar
        self.test_module("client-gametest", "fabric-client-gametest-api-v1")
        self.assets(sounds=False)

    def helpers(self, to: Path, package="pythonite.rt") -> list[Path]:
        """Writes Pythonite's Java helpers for this Minecraft version."""
        to.mkdir(parents=True, exist_ok=True)
        out = []
        for f in sorted((HERE / "runtime/pythonite/rt").glob("*.java")):
            t = java_for(f.read_text(encoding="utf-8"), self.mc).replace("package pythonite.rt;", f"package {package};").replace("pythonite.rt.", f"{package}.")
            (to / f.name).write_text(t, encoding="utf-8")
            out.append(to / f.name)
        return out

    # -- prepared once per version
    @property
    def tool(self) -> Path:
        src = HERE / "javatool/PyTool.java"
        out = self.home / "tool" / digest(src)
        if not (out / "PyTool.class").exists():
            tmp = out.with_name(out.name + ".tmp")
            shutil.rmtree(tmp, ignore_errors=True)
            tmp.mkdir(parents=True)
            r = subprocess.run([str(self.java / "bin" / "javac"), "-encoding", "UTF-8", "-d", str(tmp), str(src)], env=java_env(), capture_output=True, text=True, encoding="utf-8", errors="replace")
            if r.returncode:
                raise PythoniteError("could not prepare the build tool:\n" + r.stderr)
            tmp.replace(out)
        return out

    def reloader(self) -> tuple[Path, Path]:
        """The Java agent and the little mod that let `pythonite run` change a game that is running."""
        src = sorted((HERE / "javatool/reload").glob("*.java"))
        out = self.home / "reload" / f"{self.key}-{digest(*src)}"
        jars = out / "agent.jar", out / "mod.jar"
        if all(x.exists() for x in jars):
            return jars
        tmp = out.with_name(f"{out.name}.{os.getpid()}.tmp")
        shutil.rmtree(tmp, ignore_errors=True)
        classes = tmp / "classes"
        classes.mkdir(parents=True)
        cp = os.pathsep.join(map(str, self.compile_path()))
        (tmp / "javac.txt").write_text("\n".join(["-nowarn", "-proc:none", "-encoding", "UTF-8", "-d", quote(classes), "-cp", quote(cp), *map(quote, src)]), encoding="utf-8")
        r = subprocess.run([str(self.java / "bin" / "javac"), f"@{tmp / 'javac.txt'}"], env=java_env(), capture_output=True, text=True, encoding="utf-8", errors="replace")
        if r.returncode:
            raise PythoniteError("could not prepare reloading for this Minecraft version:\n" + r.stderr[:3000])
        meta = {"schemaVersion": 1, "id": "pythonite-reload", "version": "1.0.0", "name": "Pythonite Reload", "environment": "*",
                "entrypoints": {"preLaunch": ["pythonite.reload.Console"], "main": ["pythonite.reload.Reload"], "client": ["pythonite.reload.ReloadClient"]}}
        with zipfile.ZipFile(tmp / "agent.jar", "w") as z:
            z.writestr("META-INF/MANIFEST.MF", "Manifest-Version: 1.0\nPremain-Class: pythonite.reload.Agent\nCan-Redefine-Classes: true\n\n")
            z.write(classes / "pythonite/reload/Agent.class", "pythonite/reload/Agent.class")
        with zipfile.ZipFile(tmp / "mod.jar", "w") as z:
            z.writestr("fabric.mod.json", json.dumps(meta))
            for f in sorted(classes.rglob("*.class")):
                if f.name != "Agent.class":
                    z.write(f, f.relative_to(classes).as_posix())
        shutil.rmtree(classes)
        (tmp / "javac.txt").unlink()
        try:
            tmp.replace(out)
        except OSError:
            if not all(x.exists() for x in jars):
                raise
            shutil.rmtree(tmp, ignore_errors=True)      # another Pythonite was faster
        return jars

    @property
    def key(self) -> str:
        rt = sorted((HERE / "runtime/pythonite/rt").glob("*.java"))
        return f"{self.mc}-{self.loader}-{self.fapi}-{digest(HERE / 'javatool/PyTool.java', HERE / 'index.py', HERE / 'toolchain.py', HERE / 'versions.py', *rt)}"

    @property
    def ready(self) -> bool:
        """Has everything been downloaded and prepared already?"""
        return (self.home / "prepared" / self.key / "index.db").exists()

    def prepare(self) -> Path:
        """Makes the widened game jar and the class index. Takes a few seconds, once per version."""
        done = self.home / "prepared" / self.key
        if (done / "index.db").exists():
            return done
        say(f"Getting Minecraft {self.mc} and Fabric ready (only the first time)")
        jar, libs = self.client_jar, self.libraries() + self.loader_libs()
        mods = self.fabric_modules() + self.extras + [self.gametest_jar]
        out = done.with_name(f"{done.name}.{os.getpid()}.tmp")       # so that nobody sees it half made
        out.mkdir(parents=True, exist_ok=True)
        rules = []
        for m in mods:
            with zipfile.ZipFile(m) as z:
                for n in z.namelist():
                    if n.endswith((".classtweaker", ".accesswidener")) and "/" not in n:
                        rules += [l for l in z.read(n).decode().splitlines() if l.startswith("transitive-")]
        (out / "rules.txt").write_text("\n".join(rules))
        self.tool_run("widen", jar, out / "minecraft.jar", out / "rules.txt")
        rt = out / "rt"
        rt.mkdir(exist_ok=True)
        cp = os.pathsep.join(map(str, [out / "minecraft.jar", *mods, *libs]))
        src = self.helpers(out / "helpers/pythonite/rt")
        (out / "javac.txt").write_text("\n".join(["-parameters", "-nowarn", "-proc:none", "-encoding", "UTF-8", "-d", quote(rt), "-cp", quote(cp), *map(quote, src)]), encoding="utf-8")
        r = subprocess.run([str(self.java / "bin" / "javac"), f"@{out / 'javac.txt'}"], env=java_env(), capture_output=True, text=True, encoding="utf-8", errors="replace")
        if r.returncode:
            raise PythoniteError("Pythonite's helpers do not fit this Minecraft version yet:\n" + r.stderr[:3000])
        self.tool_run("index", out / "index.tsv", "jdk:java.base,java.desktop,java.net.http,java.logging", out / "minecraft.jar", rt, *mods, *libs)
        ids: dict = {"item": set(), "block": set(), "entity": set(), "effect": set(), "attribute": set(), "particle": set()}
        with zipfile.ZipFile(jar) as z:      # the English texts name everything in the game
            for k in json.loads(z.read("assets/minecraft/lang/en_us.json")):
                p = k.split(".")
                if len(p) == 3 and p[1] == "minecraft" and p[0] in ids:
                    ids[p[0]].add(p[2])
                elif p[:2] == ["attribute", "name"] and len(p) == 3:
                    ids["attribute"].add(p[2])
            ids["particle"] |= {Path(n).stem for n in z.namelist() if n.startswith("assets/minecraft/particles/")}
            ids["item"] |= {Path(n).stem for n in z.namelist() if n.startswith("assets/minecraft/items/")}
            ids["block"] |= {Path(n).stem for n in z.namelist() if n.startswith("assets/minecraft/blockstates/")}
        self.tool_run("facts", out / "facts.tsv", os.pathsep.join(map(str, [self.client_jar, *self.fabric_modules()])))
        Index.build(out / "index.tsv", out / "index.db", ids, out / "facts.tsv")
        (out / "index.tsv").unlink()
        (out / "facts.tsv").unlink()
        if done.exists() and not (done / "index.db").exists():
            shutil.rmtree(done, ignore_errors=True)
        try:
            out.replace(done)
        except OSError:
            if not (done / "index.db").exists():
                raise
            shutil.rmtree(out, ignore_errors=True)      # another Pythonite was faster
        for old in done.parent.glob(f"{self.mc}-{self.loader}-{self.fapi}-*"):      # made by another version of Pythonite
            if old != done and old.suffix != ".tmp":
                shutil.rmtree(old, ignore_errors=True)
        return done

    def tool_run(self, *args):
        r = run_java(self.java, ["-Xmx1g", "-cp", self.tool, "PyTool", *args], capture_output=True, text=True, encoding="utf-8", errors="replace")
        if r.returncode:
            raise PythoniteError(f"{args[0]} failed:\n{r.stderr[-3000:]}")
        return r.stdout

    @property
    def index(self) -> Index:
        if self._index is None:
            self._index = Index(self.prepare() / "index.db")
        return self._index

    def with_extras(self, p) -> tuple[Index, list[Path]]:
        """The index plus the classes of a project's libraries and its java/ folder."""
        libs = [p.root / x for x in p.libraries]
        for x in libs:
            if not x.exists():
                raise PythoniteError(f"pythonite.toml lists {x.name} under libraries, but {x} does not exist")
        own = p.root / "java"
        files = sorted(own.rglob("*.java")) if own.exists() else []
        if not libs and not files:
            return self.index, []
        ix = Index(self.prepare() / "index.db")
        cache = self.home / "extra"
        for x in libs:
            self.attach(ix, cache / digest(x, HERE / "javatool/PyTool.java"), x)
        if files:
            out = cache / f"java-{digest(*files, *libs)}-{self.key}"
            if not (out / "index.db").exists():
                shutil.rmtree(out, ignore_errors=True)
                (out / "classes").mkdir(parents=True)
                (out / "javac.txt").write_text("\n".join(["-parameters", "-nowarn", "-proc:none", "-encoding", "UTF-8", "-d", quote(out / "classes"), "-cp", quote(os.pathsep.join(map(str, [*self.compile_path(), *libs]))), *map(quote, files)]), encoding="utf-8")
                r = subprocess.run([str(self.java / "bin" / "javac"), f"@{out / 'javac.txt'}"], env=java_env(), capture_output=True, text=True, encoding="utf-8", errors="replace")
                if r.returncode:
                    shutil.rmtree(out, ignore_errors=True)
                    raise PythoniteError(f"your java/ folder does not compile with Minecraft {self.mc}:\n" + r.stderr[-4000:])
            self.attach(ix, out, out / "classes")
        return ix, libs

    def attach(self, ix: Index, out: Path, what: Path):
        if not (out / "index.db").exists():
            out.mkdir(parents=True, exist_ok=True)
            self.tool_run("index", out / "index.tsv", what)
            Index.build(out / "index.tsv", out / "index.db", {})
            (out / "index.tsv").unlink()
        ix.attach(out / "index.db")

    def compile_path(self) -> list[Path]:
        p = self.prepare()
        libs = self.libraries() + self.loader_libs()
        return [p / "minecraft.jar", *self.fabric_modules(), *self.extras, self.gametest_jar, *libs]

    def fits(self, other: "Toolchain", classes: Path, access: Path) -> list[str]:
        """What a mod made for this version uses that another version doesn't have. Empty: it works in both."""
        if self.packs != other.packs:
            return ["how recipes, models and other data are written"]
        a, b = ([t.client_jar, *t.fabric_modules()] for t in (self, other))
        out = self.tool_run("fits", classes, access, *(os.pathsep.join(map(str, x)) for x in (a, b)))
        return [re.sub(r".*/", "", x).replace("$", ".") for x in out.splitlines()]

    @property
    def packs(self) -> tuple:
        with zipfile.ZipFile(self.client_jar) as z:
            v = json.loads(z.read("version.json"))["pack_version"]
        return v["data_major"], v["resource_major"]

    # -- running
    def assets(self, sounds=True) -> tuple[Path, str]:
        a = self.version_json["assetIndex"]
        root = self.home / "assets"
        idx = json.loads(fetch(a["url"], root / f"indexes/{a['id']}.json", a["sha1"]).read_text())
        fetch_all([(f"https://resources.download.minecraft.net/{o['hash'][:2]}/{o['hash']}", root / f"objects/{o['hash'][:2]}/{o['hash']}", o["hash"]) for o in {v["hash"]: v for k, v in idx["objects"].items() if sounds or not k.endswith(".ogg")}.values()], "game sounds and textures")
        return root, a["id"]

    def game_path(self) -> str:
        return os.pathsep.join(map(str, [*self.loader_libs(), self.client_jar, *self.libraries()]))

    def client_command(self, run: Path, name: str) -> list[str]:
        root, idx = self.assets()
        nat = self.home / "natives" / self.mc
        nat.mkdir(parents=True, exist_ok=True)
        v = {"natives_directory": nat, "launcher_name": "pythonite", "launcher_version": "1", "classpath": self.game_path(), "auth_player_name": name, "version_name": self.mc,
             "game_directory": run, "assets_root": root, "assets_index_name": idx, "auth_uuid": "0" * 32, "auth_access_token": "0", "clientid": "0", "auth_xuid": "0", "version_type": "release"}

        def fill(args):
            out = []
            for a in args:
                if isinstance(a, dict):
                    if not allowed(a.get("rules")) or any(r.get("features") for r in a.get("rules", ())):
                        continue
                    a = a["value"]
                out += [a] if isinstance(a, str) else a
            return [re.sub(r"\$\{(\w+)\}", lambda m: str(v.get(m[1], "")), x) for x in out]
        a = self.version_json["arguments"]
        return [str(self.java / "bin" / "java"), "-Xmx3G", *fill(a["jvm"]), "net.fabricmc.loader.impl.launch.knot.KnotClient", *fill(a["game"])]

    def server_command(self, *props, args=("nogui",)) -> list[str]:
        return [str(self.java / "bin" / "java"), "-Xmx2G", "--enable-native-access=ALL-UNNAMED", *props, "-cp", self.game_path(), "net.fabricmc.loader.impl.launch.knot.KnotServer", *args]


def quote(p) -> str:
    return '"' + str(p).replace("\\", "\\\\") + '"'
