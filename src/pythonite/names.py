"""What the names you import from `pythonite` mean."""
RT = "pythonite/rt/"
MC = "net/minecraft/"



def entity_types(ix) -> str:
    """The class that lists the creatures: EntityTypes, or EntityType itself in 26.1."""
    return MC + "world/entity/EntityType" + "s" * bool(ix.get(MC + "world/entity/EntityTypes"))


TYPES = {
    "Player": MC + "world/entity/player/Player", "ServerPlayer": MC + "server/level/ServerPlayer",
    "World": MC + "world/level/Level", "ServerWorld": MC + "server/level/ServerLevel",
    "Entity": MC + "world/entity/Entity", "LivingEntity": MC + "world/entity/LivingEntity", "Mob": MC + "world/entity/Mob",
    "EntityType": MC + "world/entity/EntityType",
    "Item": MC + "world/item/Item", "ItemStack": MC + "world/item/ItemStack", "Block": MC + "world/level/block/Block",
    "BlockState": MC + "world/level/block/state/BlockState", "BlockEntity": MC + "world/level/block/entity/BlockEntity",
    "BlockPos": MC + "core/BlockPos", "Vec3": MC + "world/phys/Vec3", "Direction": MC + "core/Direction",
    "Text": MC + "network/chat/Component", "Identifier": MC + "resources/Identifier", "ResourceKey": MC + "resources/ResourceKey", "Biome": MC + "world/level/biome/Biome", "PlacedFeature": MC + "world/level/levelgen/placement/PlacedFeature", "Structure": MC + "world/level/levelgen/structure/Structure",
    "Server": MC + "server/MinecraftServer", "Screen": MC + "client/gui/screens/Screen", "Gui": MC + "client/gui/GuiGraphicsExtractor",
    "Test": MC + "gametest/framework/GameTestHelper", "CommandSource": MC + "commands/CommandSourceStack",
    "DamageSource": MC + "world/damagesource/DamageSource", "Task": RT + "Task", "Storage": RT + "Storage", "Menu": RT + "Menu", "Pen": RT + "Pen", "Column": RT + "Column", "Place": RT + "Place", "Advancement": RT + "Advancement", "Projectile": MC + "world/entity/projectile/Projectile", "Sound": MC + "sounds/SoundEvent",
    "Items": MC + "world/item/Items", "Blocks": MC + "world/level/block/Blocks",
}
# Parameters with these names need no type hint in your own functions.
USUAL = {"player": "Player", "world": "World", "entity": "Entity", "stack": "ItemStack", "server": "Server", "gui": "Gui", "pen": "Pen", "menu": "Menu", "column": "Column", "place": "Place", "mob": "Mob"}
FUNCTIONS = {
    "sleep": (RT + "Task", "sleep"), "ticks": (RT + "Task", "ticks"), "background": (RT + "Task", "background"),
    "after": (RT + "Clock", "later"), "server": (RT + "Clock", "server"), "clamp": (RT + "Py", "clamp"),
    "open_screen": (RT + "EasyClient", "open_screen"), "close_screen": (RT + "EasyClient", "close_screen"),
    "minecraft": (RT + "EasyClient", "minecraft"), "entity_renderer": (RT + "EasyClient", "entity_renderer"),
    "block_entity_renderer": (RT + "EasyClient", "block_entity_renderer"), "menu_screen": (RT + "EasyClient", "menu_screen"), "test_player": (RT + "EasyTest", "player"),
}
SPECIAL = {"MINECRAFT", "Mod", "mixin", "python", "long", "saved", "Food"}
MODULES = {"math": RT + "PyMath", "random": RT + "PyRandom", "time": RT + "PyTime"}
EXCEPTIONS = {
    "Exception": "java/lang/Exception", "BaseException": "java/lang/Throwable", "ValueError": "java/lang/IllegalArgumentException",
    "RuntimeError": "java/lang/RuntimeException", "KeyError": RT + "Py$KeyError", "IndexError": "java/lang/IndexOutOfBoundsException",
    "TypeError": "java/lang/ClassCastException", "ZeroDivisionError": "java/lang/ArithmeticException",
    "AssertionError": RT + "Py$AssertionFailed", "NotImplementedError": "java/lang/UnsupportedOperationException",
    "OSError": "java/io/IOException", "StopIteration": "java/util/NoSuchElementException",
    "AttributeError": "java/lang/NullPointerException", "TimeoutError": "java/util/concurrent/TimeoutException",
}
BUILTINS = {"print", "len", "range", "repr", "abs", "round", "min", "max", "sum", "sorted", "reversed", "any", "all", "enumerate", "zip",
            "isinstance", "chr", "ord", "type", "int", "float", "str", "bool", "list", "dict", "set", "tuple",
            "open", "input", "eval", "exec", "map", "filter", "getattr", "setattr", "hasattr", "super"}
CLIENT = (MC + "client/", "com/mojang/blaze3d/", "net/fabricmc/fabric/api/client/", RT + "EasyClient", RT + "PenRenderer", RT + "MenuScreen")
EXT_CLASSES = ("PyExt", "Easy", "EasyClient", "EasyTest")
JAVA_KEYWORDS = set("""abstract assert boolean break byte case catch char class const continue default do double else enum extends final
finally float for goto if implements import instanceof int interface long native new package private protected public return short static
strictfp super switch synchronized this throw throws transient try void volatile while true false null var record yield sealed permits""".split())
