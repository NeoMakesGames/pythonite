package pythonite.rt;

import net.minecraft.core.Holder;
import net.minecraft.core.Registry;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.world.effect.MobEffect;
import net.minecraft.world.effect.MobEffectInstance;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.Items;
import net.minecraft.world.item.alchemy.Potion;
import net.minecraft.world.item.alchemy.PotionContents;
//#if < 26.3
import net.fabricmc.fabric.api.registry.FabricPotionBrewingBuilder;
//#end

/** The potion behind mod.potion(...). longer and stronger are what redstone and glowstone dust make of it, or null. */
public final class EasyPotion {
    private final Holder<Potion> potion;
    public final EasyPotion longer, stronger;

    private EasyPotion(Holder<Potion> potion, EasyPotion longer, EasyPotion stronger) { this.potion = potion; this.longer = longer; this.stronger = stronger; }

    /** name is what all three are called in the language file; redstone and glowstone dust make the other two. */
    public static EasyPotion create(String name, Holder<MobEffect> effect, double seconds, int level, boolean longer, boolean stronger) {
        int ticks = (int) Math.round(seconds * 20);
        var l = longer ? new EasyPotion(register("long_" + name, name, effect, ticks * 8 / 3, level), null, null) : null;
        var s = stronger ? new EasyPotion(register("strong_" + name, name, effect, ticks / 2, level + 1), null, null) : null;
        return new EasyPotion(register(name, name, effect, ticks, level), l, s);
    }
    private static Holder<Potion> register(String id, String name, Holder<MobEffect> effect, int ticks, int level) {
        return Registry.registerForHolder(BuiltInRegistries.POTION, Mods.id(id), new Potion(Mods.MOD + "." + name, new MobEffectInstance(effect, Math.max(1, ticks), level - 1)));
    }

    /** From Minecraft 26.3 brewing is a recipe file in the mod; before that it is told to the game here. */
    public EasyPotion brew(Holder<Potion> base, String reagent) {
//#if < 26.3
        FabricPotionBrewingBuilder.BUILD.register(b -> {
            b.addMix(base, BuiltInRegistries.ITEM.getValue(Mods.id(reagent)), potion);
            if (longer != null) b.addMix(potion, Items.REDSTONE, longer.potion);
            if (stronger != null) b.addMix(potion, Items.GLOWSTONE_DUST, stronger.potion);
        });
//#end
        return this;
    }

    public String id() { return potion.unwrapKey().orElseThrow().identifier().toString(); }
    public Holder<Potion> holder() { return potion; }
    public ItemStack bottle() { return PotionContents.createItemStack(Items.POTION, potion); }
    public ItemStack splash() { return PotionContents.createItemStack(Items.SPLASH_POTION, potion); }
    public ItemStack lingering() { return PotionContents.createItemStack(Items.LINGERING_POTION, potion); }
    public ItemStack arrow() { return PotionContents.createItemStack(Items.TIPPED_ARROW, potion); }
}
