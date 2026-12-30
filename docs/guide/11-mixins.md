# 11. Changing the game itself

Events tell you when something happens. When there is no event for what you need, a *mixin* runs your code inside one of Minecraft's own methods. It is the strongest tool there is, so check first that no event does the job.

## Doing something extra

```python
from pythonite import *
from net.minecraft.world.entity.monster import Creeper

mod = Mod()


@mixin(Creeper, "tick", at="tail")
def sparkle(self):
    if not self.world.is_client and self.tick_count % 20 == 0:
        self.world.particles("heart", self)
```

This runs at the end (`"tail"`) of `Creeper.tick`, so on every tick of every creeper. `self` is the creeper. `at="head"`, the default, is the start.

You can receive the parameters of the original method too, by their names. `pythonite show Creeper tick` shows them.

## Stopping a method

Ask for `ci` and cancel it. The rest of the original doesn't run:

```python
@mixin(Creeper, "explodeCreeper")
def no_explosion(self, ci):
    self.world.drop("cake", self)
    self.discard()
    ci.cancel()
```

If the method returns something, use `ci.return_value = ...` and it is cancelled with that answer.

## Changing the answer

```python
@mixin.modify_return(LivingEntity, "getMaxHealth")
def tougher_creepers(self: LivingEntity, result: float):
    if isinstance(self, Creeper):
        return result * 2
    return result
```

## Wrapping a method

`original(...)` runs the original with the parameters you choose:

```python
@mixin.wrap_method(LivingEntity, "heal")
def better_healing(self: LivingEntity, heal: float, original):
    original(heal * 1.5)
```

`@mixin.wrap_call(Class, "method", Other.method)` wraps one call that is made inside a method. There `original` takes the object first: `original(instance, ...)`. And `@mixin.modify_value(Class, "method", Other.method)` changes what that call returned.

## Good manners

Other mods may change the same method. `modify_return` and the wraps work well together with others. Cancelling a method from the start skips what other mods added after you, so do it only when you must.

Mixins depend on how the game is written inside, which changes between versions. When you update Minecraft, look at them first.

## When you need Java

Some rare mixins need more control. Put a normal Java mixin in the `java/` folder of your mod and its `.mixins.json` in `resources/`, and it is compiled together with your Python. [Coming from Java](../from-java.md#java-files) shows how.

Next: [Python packages](12-python-packages.md)
