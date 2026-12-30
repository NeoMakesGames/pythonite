"""Finding versions and downloading them, against a small pretend internet."""
import hashlib
import http.server
import io
import json
import threading
import zipfile
from pathlib import Path

import pytest

from pythonite import cli, toolchain
from pythonite.errors import PythoniteError
from pythonite.versions import Versions


def jar(files):
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        for n, t in files.items():
            z.writestr(n, t)
    return b.getvalue()


@pytest.fixture
def web(tmp_path, monkeypatch, tc):
    """Serves tmp_path/web instead of Mojang and Fabric."""
    root = tmp_path / "web"
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), lambda *a: Quiet(*a, directory=str(root)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_port}/"
    sha = lambda b: hashlib.sha1(b).hexdigest()

    def put(path, data):
        data = data.encode() if isinstance(data, str) else data
        p = root / path
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)
        return {"url": base + path, "sha1": sha(data)}
    ids = ["26.4.1", "26.4", "26.3", "26.1.2", "26.1.10", "26.1", "1.21.11", "1.21"]
    out = [{"id": "26w14a", "type": "snapshot", "url": "", "sha1": ""}]
    for v in ids:
        idx = put(f"idx{v}.json", json.dumps({"objects": {}}))
        lib = put("libs/x.jar", jar({}))
        info = {"downloads": {"client": put(f"c{v}.jar", jar({"v": v}))}, "libraries": [{"name": "a:x:1", "downloads": {"artifact": {**lib, "path": "a/x.jar"}}}], "assetIndex": {**idx, "id": v}}
        out.append({"id": v, "type": "release", **put(f"{v}.json", json.dumps(info))})
    put("manifest.json", json.dumps({"latest": {"release": "26.4.1"}, "versions": out}))
    apis = ["0.99.0+26.3", "0.170.0+26.3", "0.5.0+26.1.10", "0.170.1+26.4.1"]
    f = "net/fabricmc/"
    put(f + "fabric-api/fabric-api/maven-metadata.xml", "".join(f"<version>{a}</version>" for a in apis))
    put(f + "fabric-loader/maven-metadata.xml", "<version>0.4.8+build.155</version><version>0.20.1</version><version>0.19.5</version>")
    put(f + "fabric-loader/0.20.1/fabric-loader-0.20.1.jar", jar({"fabric-installer.json": json.dumps({"libraries": {"common": []}})}))
    for a in apis:
        put(f + f"fabric-api/fabric-api/{a}/fabric-api-{a}.jar", jar({"META-INF/jars/m.jar": b"x"}))
        put(f + f"fabric-api/fabric-api/{a}/fabric-api-{a}.pom", "".join(f"<artifactId>{n}</artifactId> <version>1</version>" for n in ("fabric-gametest-api-v1", "fabric-client-gametest-api-v1")))
    for n in ("fabric-gametest-api-v1", "fabric-client-gametest-api-v1"):
        put(f + f"fabric-api/{n}/1/{n}-1.jar", jar({}))
    monkeypatch.setattr(toolchain, "MOJANG", base + "manifest.json")
    monkeypatch.setattr(toolchain, "FABRIC", base)
    monkeypatch.setattr(toolchain, "find_java", lambda: tc.java)
    monkeypatch.setenv("PYTHONITE_HOME", str(tmp_path / "cache"))
    monkeypatch.delenv("PYTHONITE_OFFLINE", raising=False)
    monkeypatch.setenv("no_proxy", "127.0.0.1")
    yield root
    server.shutdown()


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def test_choosing(web):
    v = Versions()
    assert v.lines() == ["26.1.10", "26.3", "26.4.1"]
    assert (v.newest("26.4"), v.newest("26.4.1"), v.newest("26.1")) == ("26.4.1", "26.4.1", "26.1.10")
    assert v.fabric("26.3") == ("0.20.1", "0.170.0+26.3")
    for bad in ("1.21", "26.9", "26.3.7", "26w14a"):
        with pytest.raises(PythoniteError):
            v.newest(bad)


def test_download(web, tmp_path, capsys):
    assert cli.main(["download"]) == 0
    for v in ("26.1.10", "26.3", "26.4.1"):
        assert (tmp_path / f"cache/minecraft/{v}/client.jar").exists()
    assert not (tmp_path / "cache/minecraft/26.4").exists()
    assert (tmp_path / "cache/extracted/client-gametest-0.170.1+26.4.1").is_dir()
    assert "Ready in" in capsys.readouterr().out
    (web / "manifest.json").unlink()        # now without internet
    assert cli.main(["download", "26.3"]) == 0
    assert cli.main(["download", "26.9"]) == 1
