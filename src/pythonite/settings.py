"""Settings of this computer, and the cache that all your mods share."""
from __future__ import annotations

import json
import os
import shutil
import sys
from pathlib import Path

from .errors import PythoniteError

# Everything Pythonite puts in the cache. Nothing else in that folder is ever moved or deleted.
PARTS = ("assets", "downloads", "envs", "extra", "extracted", "java.txt", "jdk", "libraries", "minecraft", "natives", "prepared", "projects.txt", "tool", "typings", "versions")


def base() -> tuple[Path, Path]:
    """(folder of the settings file, default cache)"""
    h = Path.home()
    if os.name == "nt":
        d = Path(os.environ.get("LOCALAPPDATA") or h / "AppData/Local") / "pythonite"
        return d, d / "cache"
    if sys.platform == "darwin":
        return h / "Library/Application Support/pythonite", h / "Library/Caches/pythonite"
    return Path(os.environ.get("XDG_CONFIG_HOME") or h / ".config") / "pythonite", Path(os.environ.get("XDG_CACHE_HOME") or h / ".cache") / "pythonite"


def load() -> dict:
    f = base()[0] / "config.json"
    try:
        return json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
    except ValueError:
        raise PythoniteError(f"{f} is damaged. Delete it to go back to the normal settings.")


def save(c: dict):
    f = base()[0] / "config.json"
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(c, indent=2), encoding="utf-8")


_old_checked = False


def home() -> Path:
    """The shared cache."""
    global _old_checked
    if os.environ.get("PYTHONITE_HOME"):
        return Path(os.environ["PYTHONITE_HOME"])
    where = load().get("cache_location")
    if where:
        p = Path(where)
        if not p.exists():
            try:
                p.mkdir(parents=True)
            except OSError as e:
                raise PythoniteError(f"the cache folder {p} can't be used ({e.strerror}). Is the drive connected?\nTo choose another one: pythonite config cache_location FOLDER")
        return p
    p = base()[1]
    if not _old_checked:
        _old_checked = True
        old = Path.home() / ".pythonite"        # where versions before 0.2 kept it
        if (old / "prepared").is_dir() and not p.exists():
            print(f"Moving Pythonite's downloads from {old} to {p}", flush=True)
            move(old, p)
    return p


def size(p: Path) -> int:
    n = 0
    for x in PARTS:
        for d, _, files in os.walk(p / x):
            for f in files:
                try:
                    n += os.stat(os.path.join(d, f), follow_symlinks=False).st_size
                except OSError:
                    pass
    return n


def move(a: Path, b: Path):
    """Moves the cache. The old one is only deleted when the new one is complete."""
    b.mkdir(parents=True, exist_ok=True)
    parts = [x for x in PARTS if (a / x).exists() and x != "java.txt"]
    made = []
    try:
        for x in parts:
            src, to = a / x, b / x
            if to.exists():
                shutil.copytree(src, to, symlinks=True, dirs_exist_ok=True) if src.is_dir() else shutil.copy2(src, to)
                continue
            try:
                os.rename(src, to)          # the same drive: nothing has to be copied
            except OSError:
                made.append(to)
                shutil.copytree(src, to, symlinks=True) if src.is_dir() else shutil.copy2(src, to)
    except (OSError, shutil.Error) as e:
        for x in parts:                     # put back what was only renamed
            if not (a / x).exists() and (b / x).exists():
                os.rename(b / x, a / x)
        for x in made:
            shutil.rmtree(x, ignore_errors=True)
        raise PythoniteError(f"the cache could not be moved to {b}: {e}\nNothing was lost; it is still in {a}. Close Minecraft and your editor if they are open, and check the free space.")
    for x in PARTS:
        shutil.rmtree(a / x, ignore_errors=True) if (a / x).is_dir() else (a / x).unlink(missing_ok=True)
    try:
        a.rmdir()
    except OSError:
        pass


def cache_folder(text: str) -> Path:
    """What the person typed, as a folder that is safe to use."""
    if text == "default":
        return base()[1]
    if len(text) == 2 and text[1] == ":":
        text += "\\"
    p = Path(os.path.expandvars(text)).expanduser().absolute()
    if p == Path(p.anchor):                 # a whole drive: D:\ becomes D:\pythonite\cache
        p = p / "pythonite" / "cache"
    if p.is_file():
        raise PythoniteError(f"{p} is a file, not a folder")
    if p.is_dir() and any(p.iterdir()) and not any((p / x).exists() for x in PARTS):
        raise PythoniteError(f"{p} already has other things in it. Use a folder of its own, such as {p / 'pythonite'}")
    try:
        p.mkdir(parents=True, exist_ok=True)
        t = p / ".write-test"
        t.write_text("")
        t.unlink()
    except OSError as e:
        raise PythoniteError(f"{p} can't be used: {e.strerror}")
    return p


# ---------------------------------------------------------------------- links from projects to the cache

def is_link(p: Path) -> bool:
    if p.is_symlink():
        return True
    if os.name != "nt":
        return False
    try:
        return os.lstat(p).st_reparse_tag == 0xA0000003      # a junction
    except (OSError, AttributeError):
        return False


def unlink(p: Path):
    """Removes a link, never what it points to."""
    p.unlink() if p.is_symlink() else os.rmdir(p)


def link(target: Path, at: Path) -> bool:
    """Makes `at` another name for the folder `target`. Windows needs no special permission for a junction."""
    try:
        if os.name == "nt":
            import _winapi
            _winapi.CreateJunction(str(target), str(at))
        else:
            at.symlink_to(target, target_is_directory=True)
        return True
    except OSError:
        return False


def share(target: Path, at: Path) -> bool:
    """Shows a folder of the cache inside a project."""
    if is_link(at):
        if at.exists() and at.resolve() == target.resolve():
            return True
        unlink(at)
    elif at.exists():
        shutil.rmtree(at, ignore_errors=True)
        if at.exists():
            print(f"{at} is in use, so it was not updated. Close your editor and run: pythonite editor", flush=True)
            return False
    if not link(target, at):
        shutil.copytree(target, at)         # for example a USB stick that has no links
    return True


def projects() -> list[Path]:
    f = home() / "projects.txt"
    return [Path(x) for x in f.read_text(encoding="utf-8").splitlines() if x] if f.exists() else []


def remember(root: Path):
    have = [p for p in projects() if (p / "pythonite.toml").exists()]
    if root not in have or len(have) != len(projects()):
        (home() / "projects.txt").write_text("\n".join(map(str, dict.fromkeys([*have, root]))), encoding="utf-8")


def tidy_typings(keep: Path):
    """Deletes type files that no project uses any more."""
    used = {keep.resolve()} | {(p / "typings").resolve() for p in projects() if (p / "typings").exists()}
    for d in keep.parent.iterdir():
        if d.is_dir() and d.resolve() not in used:
            shutil.rmtree(d, ignore_errors=True)
