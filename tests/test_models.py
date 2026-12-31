"""Blockbench projects: what comes out of bbmodel.py, posed by Model.java, is where Blockbench itself puts it."""
import json
import math
import os
import subprocess
from pathlib import Path

import pytest
from conftest import MCS, toolchain

from pythonite.bbmodel import Molang, convert, hitbox
from pythonite.errors import PythoniteError
from pythonite.toolchain import java_env

HERE = Path(__file__).parent
GOLEM = HERE.parent / "dev/t1/models/crystal_golem.bbmodel"
OLD = HERE / "models/old.bbmodel"


def converted(path):
    return convert(path, lambda i, data, name: f"test:{i}")


def test_old_files_have_the_other_signs(tmp_path):
    """Before Blockbench 5, x of positions and x and y of rotations were saved the other way around."""
    d = json.loads(OLD.read_text(encoding="utf-8"))
    d["meta"]["format_version"] = "5.0"
    (tmp_path / "new.bbmodel").write_text(json.dumps(d), encoding="utf-8")
    old, new = converted(OLD), converted(tmp_path / "new.bbmodel")
    tail = next(str(i) for i, b in enumerate(old["bones"]) if b["name"] == "tail")
    a, b = old["animations"]["wag"]["bones"][tail], new["animations"]["wag"]["bones"][tail]
    assert a["r"][:3] == [0, 30, 0] and b["r"][:3] == [0, -30, 0]
    for n, (x, y) in enumerate(zip(a["r"], b["r"])):
        assert x == pytest.approx(-y if n % 3 < 2 else y, abs=2e-4)
    for n, (x, y) in enumerate(zip(a["p"], b["p"])):
        assert x == pytest.approx(-y if n % 3 == 0 else y, abs=2e-4)


def test_formulas():
    assert Molang("math.sin(query.anim_time * 90) * 10", "x").at(1) == pytest.approx(10)
    assert Molang("", "x").at(5) == 0
    with pytest.raises(PythoniteError, match="can't work out"):
        Molang("__import__('os').system('x')", "x")


def test_a_hitbox_fits_the_model():
    wide, tall = hitbox(converted(GOLEM))
    assert 1 < wide < 2 and 2.5 < tall < 3.5


@pytest.mark.parametrize("model, poses", [(GOLEM, "golem_poses.json"), (OLD, "old_poses.json")], ids=["golem", "old"])
def test_poses_match_blockbench(model, poses, tmp_path):
    """The reference comes from tools/pose_reference.mjs, which works like Blockbench and uses the same 3D library."""
    tc = toolchain(MCS[-1])
    cp = os.pathsep.join(map(str, [tc.prepare() / "rt", *tc.compile_path()]))
    r = subprocess.run([str(tc.java / "bin/javac"), "-proc:none", "-d", str(tmp_path), "-cp", cp, str(HERE / "models/Pose.java")], env=java_env(), capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    (tmp_path / "model.json").write_text(json.dumps(converted(model)), encoding="utf-8")
    want = json.loads((HERE / "models" / poses).read_text(encoding="utf-8"))
    r = subprocess.run([str(tc.java / "bin/java"), "-cp", os.pathsep.join([str(tmp_path), cp]), "pythonite.rt.Pose", str(tmp_path / "model.json"), *want],
                       env=java_env(), capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    got = json.loads(r.stdout.splitlines()[-1])
    for moment, bones in want.items():
        assert got[moment].keys() == bones.keys(), moment
        for bone, corners in bones.items():
            mine = got[moment][bone]
            for points, others in ((mine, corners), (corners, mine)):
                worst = max(min(math.dist(p, q) for q in others) for p in points)
                assert worst < 0.004, f"{moment}: {bone} is {worst * 16:.2f} pixels away from where Blockbench has it"
