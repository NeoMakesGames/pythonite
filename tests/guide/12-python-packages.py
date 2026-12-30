@mod.test(seconds=60)
async def packages(test):
    r = await analyse([1, 2, 3])
    assert r["mean"] == 2 and r["highest"] == 3
    assert count_primes(20) == 8
    assert await background(lambda: count_primes(100)) == 25
