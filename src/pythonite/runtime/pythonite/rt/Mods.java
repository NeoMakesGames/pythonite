package pythonite.rt;

import java.util.*;
import java.util.function.*;
import net.fabricmc.fabric.api.biome.v1.*;
import net.fabricmc.fabric.api.event.lifecycle.v1.ServerLifecycleEvents;
import net.fabricmc.fabric.api.creativetab.v1.*;
import net.fabricmc.fabric.api.object.builder.v1.block.entity.FabricBlockEntityTypeBuilder;
import net.fabricmc.fabric.api.object.builder.v1.entity.FabricDefaultAttributeRegistry;
import net.minecraft.core.*;
import net.minecraft.core.registries.*;
import net.minecraft.network.chat.Component;
import net.minecraft.resources.*;
import net.minecraft.sounds.SoundEvent;
import net.minecraft.tags.TagKey;
import net.minecraft.world.effect.MobEffect;
import net.minecraft.world.entity.*;
import net.minecraft.world.entity.ai.attributes.*;
import net.minecraft.world.item.*;
import net.minecraft.world.item.equipment.*;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.DoorBlock;
import net.minecraft.world.level.block.StairBlock;
import net.minecraft.world.level.block.state.properties.BlockSetType;
import net.minecraft.world.level.block.entity.*;
import net.minecraft.world.level.block.state.*;
import net.minecraft.world.level.levelgen.GenerationStep;

/** Puts things into the game's registries. Generated code calls this. */
public final class Mods {
    public static String MOD = "pythonite";
    private static final Map<String, List<Item>> TABS = new LinkedHashMap<>();

    public static Identifier id(String path) { return path.contains(":") ? Identifier.parse(path) : Identifier.fromNamespaceAndPath(MOD, path); }
    static <T> ResourceKey<T> key(ResourceKey<? extends Registry<T>> r, String path) { return ResourceKey.create(r, id(path)); }
    public static <T> TagKey<T> tag(ResourceKey<? extends Registry<T>> r, String path) { return TagKey.create(r, id(path)); }

    public static <T extends Item> T item(String name, String tab, Consumer<Item.Properties> props, Function<Item.Properties, T> make) {
        var k = key(Registries.ITEM, name);
        var p = new Item.Properties().setId(k);
        props.accept(p);
        T i = Registry.register(BuiltInRegistries.ITEM, k, make.apply(p));
        if (tab != null) TABS.computeIfAbsent(tab, x -> new ArrayList<>()).add(i);
        return i;
    }
    public static <T extends Block> T block(String name, String tab, Consumer<BlockBehaviour.Properties> props, Function<BlockBehaviour.Properties, T> make) {
        var k = key(Registries.BLOCK, name);
        var p = BlockBehaviour.Properties.of().setId(k);
        props.accept(p);
        T b = Registry.register(BuiltInRegistries.BLOCK, k, make.apply(p));
        item(name, tab, x -> x.useBlockDescriptionPrefix(), x -> new BlockItem(b, x));
        return b;
    }
    /** A slab, a fence and so on: as hard, loud and bright as the block it matches. */
    public static Block part(String name, String tab, Block of, Consumer<BlockBehaviour.Properties> props, Function<BlockBehaviour.Properties, Block> make) {
        return part(name, tab, of, props, make, BlockItem::new);
    }
    private static Block part(String name, String tab, Block of, Consumer<BlockBehaviour.Properties> props, Function<BlockBehaviour.Properties, Block> make,
                              BiFunction<Block, Item.Properties, Item> held) {
        var k = key(Registries.BLOCK, name);
        var p = BlockBehaviour.Properties.ofLegacyCopy(of).setId(k);      // legacy: without its name and drops
        props.accept(p);
        Block b = Registry.register(BuiltInRegistries.BLOCK, k, make.apply(p));
        item(name, tab, x -> x.useBlockDescriptionPrefix(), x -> held.apply(b, x));
        return b;
    }
    public static Function<BlockBehaviour.Properties, Block> stairs(Block of) {
        return p -> hidden(StairBlock.class, new Class<?>[] { BlockState.class, BlockBehaviour.Properties.class }, of.defaultBlockState(), p);
    }
    public static Block door(String name, String tab, Block of, Consumer<BlockBehaviour.Properties> props, BlockSetType set) {
        return part(name, tab, of, props, p -> hidden(DoorBlock.class, new Class<?>[] { BlockSetType.class, BlockBehaviour.Properties.class }, set, p), DoubleHighBlockItem::new);
    }
    /** The game keeps these constructors for itself. A subclass would also reach them, but ties the jar to one patch of Minecraft. */
    private static <T extends Block> T hidden(Class<T> type, Class<?>[] takes, Object... give) {
        try {
            var c = type.getDeclaredConstructor(takes);
            c.setAccessible(true);
            return c.newInstance(give);
        } catch (ReflectiveOperationException e) { throw new IllegalStateException(e); }
    }
    public static Block gameBlock(String id) { return BuiltInRegistries.BLOCK.getValue(Identifier.parse(id)); }

    /** Items whose tab is a vanilla tab go there; the rest go to this mod's own tabs. */
    public static void tabs(Map<String, Map.Entry<Component, Supplier<ItemStack>>> own) {
        TABS.forEach((tab, items) -> {
            var o = own.get(tab);
            var k = o == null ? ResourceKey.create(Registries.CREATIVE_MODE_TAB, Identifier.parse(tab)) : key(Registries.CREATIVE_MODE_TAB, tab);
            if (o == null) CreativeModeTabEvents.modifyOutputEvent(k).register(out -> items.forEach(out::accept));
            else Registry.register(BuiltInRegistries.CREATIVE_MODE_TAB, k, FabricCreativeModeTab.builder().title(o.getKey())
                .icon(() -> { var i = o.getValue().get(); return i.isEmpty() ? new ItemStack(items.getFirst()) : i; })
                .displayItems((params, out) -> items.forEach(out::accept)).build());
        });
    }
    public static SoundEvent sound(String name) { return Registry.register(BuiltInRegistries.SOUND_EVENT, id(name), SoundEvent.createVariableRangeEvent(id(name))); }
    public static <T extends MobEffect> Holder<MobEffect> effect(String name, T e) { return Registry.registerForHolder(BuiltInRegistries.MOB_EFFECT, id(name), (MobEffect) e); }

    public static ToolMaterial toolMaterial(String minesLike, int durability, double speed, double damage, int enchantability, String repairTag) {
        var base = switch (minesLike) {
            case "wood" -> ToolMaterial.WOOD; case "stone" -> ToolMaterial.STONE; case "copper" -> ToolMaterial.COPPER; case "iron" -> ToolMaterial.IRON;
            case "gold" -> ToolMaterial.GOLD; case "netherite" -> ToolMaterial.NETHERITE; default -> ToolMaterial.DIAMOND; };
        return new ToolMaterial(base.incorrectBlocksForDrops(), durability, (float) speed, (float) damage, enchantability, tag(Registries.ITEM, repairTag));
    }
    public static ArmorMaterial armorMaterial(String name, int durability, int helmet, int chest, int legs, int boots, int enchantability, double toughness, double knockback, String repairTag) {
        return new ArmorMaterial(durability, Map.of(ArmorType.HELMET, helmet, ArmorType.CHESTPLATE, chest, ArmorType.LEGGINGS, legs, ArmorType.BOOTS, boots, ArmorType.BODY, chest),
            enchantability, net.minecraft.sounds.SoundEvents.ARMOR_EQUIP_IRON, (float) toughness, (float) knockback, tag(Registries.ITEM, repairTag), ResourceKey.create(EquipmentAssets.ROOT_ID, id(name)));
    }
    public static <T extends Entity> EntityType<T> entity(String name, EntityType.EntityFactory<T> make, MobCategory cat, double w, double h, Consumer<EntityType.Builder<T>> more) {
        var k = key(Registries.ENTITY_TYPE, name);
        var b = EntityType.Builder.of(make, cat).sized((float) w, (float) h);
        more.accept(b);
        return Registry.register(BuiltInRegistries.ENTITY_TYPE, k, b.build(k));
    }
    public static void attributes(EntityType<? extends LivingEntity> t, AttributeSupplier.Builder b) { FabricDefaultAttributeRegistry.register(t, b); }
    public static <T extends BlockEntity> BlockEntityType<T> blockEntity(String name, FabricBlockEntityTypeBuilder.Factory<T> make, Block... blocks) {
        return Registry.register(BuiltInRegistries.BLOCK_ENTITY_TYPE, id(name), FabricBlockEntityTypeBuilder.create(make, blocks).build());
    }
    /** Biomes that dimensions of this mod copied, by the kind of world they are like. */
    private static final Map<String, Set<Identifier>> ORE_COPIES = new HashMap<>(), SPAWN_COPIES = new HashMap<>();
    private static Predicate<BiomeSelectionContext> biomes(String where, Map<String, Set<Identifier>> copies) {
        Predicate<BiomeSelectionContext> sel = switch (where) { case "nether" -> BiomeSelectors.foundInTheNether(); case "end" -> BiomeSelectors.foundInTheEnd(); default -> BiomeSelectors.foundInOverworld(); };
        return sel.or(c -> copies.getOrDefault(where, Set.of()).contains(c.getBiomeKey().identifier()));
    }
    /** A biome of this mod: its file is in data/. */
    public static ResourceKey<net.minecraft.world.level.biome.Biome> biome(String name) { return key(Registries.BIOME, name); }
    /**
     * A dimension of this mod: its files are in data/. A time of 0 or more stops its own clock there.
     * Each biome is "+overworld mod:name"; "-" instead of "+" means that no creatures come by themselves.
     */
    public static ResourceKey<Level> dimension(String name, long time, String... biomes) {
        for (var b : biomes) {
            var p = b.substring(1).split(" ");
            ORE_COPIES.computeIfAbsent(p[0], x -> new HashSet<>()).add(id(p[1]));
            if (b.startsWith("+")) SPAWN_COPIES.computeIfAbsent(p[0], x -> new HashSet<>()).add(id(p[1]));
        }
        if (time >= 0) {
            var clock = key(Registries.WORLD_CLOCK, name);
            ServerLifecycleEvents.SERVER_STARTED.register(server -> {
                var h = server.registryAccess().lookupOrThrow(Registries.WORLD_CLOCK).getOrThrow(clock);
                server.clockManager().setTotalTicks(h, time);
                server.clockManager().setPaused(h, true);
            });
        }
        return key(Registries.DIMENSION, name);
    }
    public static void ore(String name, String where) {
        var sel = biomes(where, ORE_COPIES);
        BiomeModifications.addFeature(sel, GenerationStep.Decoration.UNDERGROUND_ORES, key(Registries.PLACED_FEATURE, name));
    }
    /** Patches of a block: its files are in data/, with a tag of the biomes it grows in. */
    public static ResourceKey<net.minecraft.world.level.levelgen.placement.PlacedFeature> scatter(String name) {
        BiomeModifications.addFeature(BiomeSelectors.tag(net.minecraft.tags.TagKey.create(Registries.BIOME, id("grows/" + name))),
            GenerationStep.Decoration.VEGETAL_DECORATION, key(Registries.PLACED_FEATURE, name));
        return key(Registries.PLACED_FEATURE, name);
    }
    /** A structure of this mod: its files are in data/. */
    public static ResourceKey<net.minecraft.world.level.levelgen.structure.Structure> structure(String name) { return key(Registries.STRUCTURE, name); }
    public static void naturalSpawn(EntityType<?> t, MobCategory cat, int weight, int min, int max, String where) {
        var sel = biomes(where, SPAWN_COPIES);
        BiomeModifications.addSpawn(sel, cat, t, weight, min, max);
    }
    public static <T extends Mob> void spawnRule(EntityType<T> t, boolean monster) {
        SpawnPlacements.register(t, SpawnPlacementTypes.ON_GROUND, net.minecraft.world.level.levelgen.Heightmap.Types.MOTION_BLOCKING_NO_LEAVES,
            (type, level, reason, pos, random) -> monster ? level.getDifficulty() != net.minecraft.world.Difficulty.PEACEFUL && level.getMaxLocalRawBrightness(pos) <= 7
                && Mob.checkMobSpawnRules(type, level, reason, pos, random) : Mob.checkMobSpawnRules(type, level, reason, pos, random));
    }
    /** Adds an item to a loot table of the game, such as "chests/simple_dungeon". */
    public static void loot(String table, net.minecraft.world.level.ItemLike item, double chance, int count) {
        var id = Identifier.parse(table);
        net.fabricmc.fabric.api.loot.v3.LootTableEvents.MODIFY_DROPS.register((entry, ctx, drops) -> {
            if (entry.unwrapKey().map(k -> k.identifier().equals(id)).orElse(false) && ctx.getRandom().nextDouble() < chance) drops.add(new ItemStack(item, count));
        });
    }
}
