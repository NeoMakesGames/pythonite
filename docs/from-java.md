# Coming from Java

For people who already make mods in Java, or who follow a tutorial written for it.

## What Pythonite does

`pythonite build` reads your Python, works out the type of every expression using Minecraft's real classes, writes Java, compiles it and makes a Fabric mod. There is no Python inside the game, so the code runs at the speed of Java. The generated Java is in `build/work/java`.

`if MINECRAFT >= "26.4":` does what Stonecutter or Manifold do in Java: the other version's code is left out while building.

Pythonite needs no Gradle and no mappings: since 26.1, Minecraft is not obfuscated, so the names are Mojang's own.

## Translating

| Java | Pythonite |
|---|---|
| `player.getMainHandItem()` | `player.main_hand_item` or `player.get_main_hand_item()` |
| `entity.setGlowingTag(true)` | `entity.glowing_tag = True` or `entity.set_glowing_tag(True)` |
| `level.isClientSide()` | `level.is_client_side()` |
| `new AABB(pos)` | `AABB(pos)` |
| `Items.STICK` | `Items.STICK` |
| `Entity e = ...; if (e instanceof Zombie z)` | `if isinstance(e, Zombie):` and `e` is a `Zombie` inside |
| `(Zombie) e` | `cast = e` after an `assert isinstance(e, Zombie)` |
| `BossEvent.BossBarColor.RED` | the same |
| `() -> x.run()` | `lambda: x.run()` |
| `list.stream().filter(...).toList()` | `[x for x in items if ...]` |
| `Rock::new` | `Rock` |
| `switch` | `match` |
| `a == null` | `a is None` |
| `a == b` (same object) | `a is b` |
| `a.equals(b)` | `a == b` |
| `10L` | `long(10)` |
| `Optional<T> o` | `o.get()`, `o.is_present()`, as in Java |
| `@Override` | nothing; a method with the same name overrides |
| `public static final X = register(...)` | `X = mod.item(...)` |
| `ModInitializer.onInitialize` | the top level of your files |

Names of methods and fields work in both styles, `setNoAi` and `set_no_ai`. The names of parameters too, so you can use them as keywords.

Whole numbers are `int` (32 bits) and other numbers are `double`. Where Java wants a `float` or a `long`, Pythonite converts. Integer division is `//` and `/` always gives a fraction, as in Python.

## Classes

```python
from pythonite import *
from net.minecraft.world.item.context import UseOnContext

mod = Mod()


@mod.item(durability=64)
class Chisel(Item):
    """The same as `class Chisel extends Item` with its constructor and registration."""

    def use_on(self, context: UseOnContext):
        level = context.level
        if level.is_client:
            return True
        if level.get_block(context.clicked_pos) == "stone":
            level.set_block(context.clicked_pos, "chiseled_stone_bricks")
            context.item_in_hand.wear(context.player)
            return True
        return super().use_on(context)

    def get_name(self, stack: ItemStack):
        return "Chisel of Doom"
```

- The parameters of an overridden method take their types from the parent.
- Fields are declared in the class body, or by giving them a value in `__init__`.
- `True` and `False` become `InteractionResult.SUCCESS` and `PASS` where one is expected.
- Interfaces are more names in the parentheses: `class A(Item, PolymerItem):`.
- `@staticmethod` and class-level constants work.
- Unlike the easy handlers, which run only on the server, methods of your classes run on both sides, as in Java. Check `level.is_client`.

## Java libraries and other mods

Put the jar in your project and list it:

```toml
libraries = ["libs/some-api-1.2.0.jar"]
```

Its classes can be imported like Minecraft's. If the jar is a Fabric mod, it becomes a requirement of yours and players install it. If it is a plain library, it is put inside your jar.

## Java files

A `java/` folder is compiled together with your Python, and Python can import its classes:

<!-- plain -->
```python
from com.example import FastNoise
```

Your Java can call Minecraft, Fabric and your libraries. It can't call your Python functions directly, but Python can pass them to Java as lambdas.

For mixins that `@mixin` can't express, write a normal mixin class, for example `java/com/example/mixin/WeirdMixin.java`, and list it in `resources/yourmod.mixins.json`:

```json
{
  "required": true,
  "package": "com.example.mixin",
  "compatibilityLevel": "JAVA_25",
  "mixins": ["WeirdMixin"]
}
```

Any `*.mixins.json` in `resources/` is added to your mod. MixinExtras is available.

## What is different from Fabric's way

- **Registration order** is the order of your files' top-level code, `main.py` first.
- **Data generation** happens on every build, from the options you give to `mod.`. Files in `resources/` win. Language files and tags are combined.
- **Client code** is found by looking at what each function uses, instead of a separate source set. A function that uses client classes goes to the client part, and using it from server code is a build error.
- **Tests** are Fabric's GameTests.
