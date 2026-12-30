package pythonite.rt;

import java.util.List;
import java.util.function.Consumer;
import net.minecraft.core.*;
import net.minecraft.network.chat.Component;
import net.minecraft.server.level.*;
import net.minecraft.world.*;
import net.minecraft.world.entity.*;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.item.*;
import net.minecraft.world.item.component.TooltipDisplay;
import net.minecraft.world.item.context.UseOnContext;
import net.minecraft.world.level.Level;

/** The item behind mod.item(...). Handlers run on the server only. */
public class EasyItem extends Item {
    public interface Use { InteractionResult call(ServerPlayer player, ServerLevel world, ItemStack stack, InteractionHand hand); }
    public interface UseBlock { InteractionResult call(ServerPlayer player, ServerLevel world, ItemStack stack, InteractionHand hand, BlockPos pos, Direction side); }
    public interface UseEntity { InteractionResult call(ServerPlayer player, ServerLevel world, ItemStack stack, InteractionHand hand, LivingEntity target); }
    public interface Hit { void call(LivingEntity attacker, ServerLevel world, ItemStack stack, LivingEntity target); }
    public interface Tick { void call(Entity holder, ServerLevel world, ItemStack stack, EquipmentSlot slot); }
    public interface Eat { void call(ServerPlayer player, ServerLevel world, ItemStack stack); }
    public interface Mine { void call(ServerPlayer player, ServerLevel world, ItemStack stack, BlockPos pos, net.minecraft.world.level.block.state.BlockState state); }

    public Use on_use; public UseBlock on_use_block; public UseEntity on_use_entity; public Hit on_hit; public Tick on_tick; public Eat on_eat; public Mine on_mine;
    public double cooldown; public boolean glint; public List<Component> tooltip = List.of();

    public EasyItem(Item.Properties p) { super(p); }

    private InteractionResult done(InteractionResult r, Player p, ItemStack s) {
        if (cooldown > 0 && r.consumesAction()) p.getCooldowns().addCooldown(s, (int) (cooldown * 20));
        return r;
    }
    @Override public InteractionResult use(Level l, Player p, InteractionHand h) {
        if (on_use == null) return super.use(l, p, h);
        if (!(p instanceof ServerPlayer sp)) return InteractionResult.SUCCESS;
        var s = p.getItemInHand(h);
        return done(on_use.call(sp, (ServerLevel) l, s, h), p, s);
    }
    @Override public InteractionResult useOn(UseOnContext c) {
        if (on_use_block == null || c.getPlayer() == null) return super.useOn(c);
        if (!(c.getPlayer() instanceof ServerPlayer sp)) return InteractionResult.SUCCESS;
        return done(on_use_block.call(sp, (ServerLevel) c.getLevel(), c.getItemInHand(), c.getHand(), c.getClickedPos(), c.getClickedFace()), sp, c.getItemInHand());
    }
    @Override public InteractionResult interactLivingEntity(ItemStack s, Player p, LivingEntity t, InteractionHand h) {
        if (on_use_entity == null) return super.interactLivingEntity(s, p, t, h);
        if (!(p instanceof ServerPlayer sp)) return InteractionResult.SUCCESS;
        return done(on_use_entity.call(sp, (ServerLevel) p.level(), s, h, t), p, s);
    }
    @Override public void hurtEnemy(ItemStack s, LivingEntity t, LivingEntity a) {
        super.hurtEnemy(s, t, a);
        if (on_hit != null && a.level() instanceof ServerLevel l) on_hit.call(a, l, s, t);
    }
    @Override public void inventoryTick(ItemStack s, ServerLevel l, Entity e, EquipmentSlot slot) {
        super.inventoryTick(s, l, e, slot);
        if (on_tick != null) on_tick.call(e, l, s, slot);
    }
    @Override public ItemStack finishUsingItem(ItemStack s, Level l, LivingEntity e) {
        var before = s.copy(); var r = super.finishUsingItem(s, l, e);
        if (on_eat != null && e instanceof ServerPlayer sp) on_eat.call(sp, (ServerLevel) l, before);
        return r;
    }
    @Override public boolean mineBlock(ItemStack s, Level l, net.minecraft.world.level.block.state.BlockState st, BlockPos p, LivingEntity e) {
        if (on_mine != null && e instanceof ServerPlayer sp) on_mine.call(sp, (ServerLevel) l, s, p, st);
        return super.mineBlock(s, l, st, p, e);
    }
    @Override public boolean isFoil(ItemStack s) { return glint || super.isFoil(s); }
    @Override public void appendHoverText(ItemStack s, Item.TooltipContext c, TooltipDisplay d, Consumer<Component> out, TooltipFlag f) { tooltip.forEach(out); }
}
