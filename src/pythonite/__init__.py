"""Pythonite: write Minecraft Fabric mods in Python."""
__version__ = "0.7.0-pre1"


def __getattr__(name):
    """`from pythonite import Mod` only means something to `pythonite build`."""
    if not name[:1].isalpha() or name == "names":
        raise AttributeError(name)
    import importlib
    names = importlib.import_module("pythonite.names")
    if name in names.TYPES or name in names.FUNCTIONS or name in names.SPECIAL:
        raise SystemExit("This is a Minecraft mod, so Python can't run it directly.\nIn a terminal, go to the mod's folder and use: pythonite run")
    raise AttributeError(f"module 'pythonite' has no attribute '{name}'")


__all__ = ["Mod"]
