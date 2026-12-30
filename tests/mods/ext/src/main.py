from pythonite import *
from plainlib import Calc
from helper import Speed

mod = Mod()


@mod.test
def libs(test):
    assert Calc.twice(4) == 8 and Calc().hello() == "hi"
    p = test_player(test)
    p.velocity = (0, 1, 0)
    assert Speed.of(p, lambda v: v + 1) == 2.0
