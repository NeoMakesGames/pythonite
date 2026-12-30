package pythonite.rt;

import io.netty.buffer.ByteBuf;
import java.util.*;
import net.fabricmc.fabric.api.networking.v1.*;
import net.minecraft.core.BlockPos;
import net.minecraft.network.RegistryFriendlyByteBuf;
import net.minecraft.network.codec.*;
import net.minecraft.network.protocol.common.custom.CustomPacketPayload;
import net.minecraft.resources.Identifier;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.item.ItemStack;

/** Functions that run on the other side: @mod.server_call and @mod.client_call. */
@SuppressWarnings({"unchecked", "rawtypes"})
public final class Net {
    public static final StreamCodec INT = ByteBufCodecs.VAR_INT, LONG = ByteBufCodecs.VAR_LONG, FLOAT = ByteBufCodecs.DOUBLE, BOOL = ByteBufCodecs.BOOL, STR = ByteBufCodecs.STRING_UTF8,
        POS = BlockPos.STREAM_CODEC, ID = Identifier.STREAM_CODEC, STACK = ItemStack.OPTIONAL_STREAM_CODEC;
    public static StreamCodec list(StreamCodec c) {
        return StreamCodec.of((b, v) -> { var l = (List<Object>) v; ((ByteBuf) b).writeInt(l.size()); for (var x : l) c.encode(b, x); },
            b -> { int n = ((ByteBuf) b).readInt(); if (n < 0 || n > 65536) throw new IllegalArgumentException("list too long"); var l = new ArrayList<Object>(); for (int i = 0; i < n; i++) l.add(c.decode(b)); return l; });
    }
    public record Packet(Type<Packet> type, Object[] args) implements CustomPacketPayload {}

    public static final class Channel {
        final CustomPacketPayload.Type<Packet> type; final StreamCodec<RegistryFriendlyByteBuf, Packet> codec;
        Channel(String name, StreamCodec[] cs) {
            type = new CustomPacketPayload.Type<>(Mods.id(name));
            codec = StreamCodec.of((b, p) -> { for (int i = 0; i < cs.length; i++) cs[i].encode(b, p.args[i]); },
                b -> { var a = new Object[cs.length]; for (int i = 0; i < cs.length; i++) a[i] = cs[i].decode(b); return new Packet(this.type, a); });
        }
        public Packet packet(Object... args) { return new Packet(type, args); }
    }
    public interface ServerHandler { void call(ServerPlayer player, Object[] args); }

    public static Channel toServer(String name, ServerHandler h, StreamCodec... cs) {
        var c = new Channel(name, cs);
        PayloadTypeRegistry.serverboundPlay().register(c.type, c.codec);
        ServerPlayNetworking.registerGlobalReceiver(c.type, (p, ctx) -> h.call(ctx.player(), p.args));
        return c;
    }
    public static Channel toClient(String name, StreamCodec... cs) {
        var c = new Channel(name, cs);
        PayloadTypeRegistry.clientboundPlay().register(c.type, c.codec);
        return c;
    }
    public static void send(Object player, Channel c, Object... args) {
        if (!(player instanceof ServerPlayer p)) throw new IllegalStateException("a client_call function can only be called from the server, with a player as its first argument");
        if (ServerPlayNetworking.canSend(p, c.type)) ServerPlayNetworking.send(p, c.packet(args));
    }
}
