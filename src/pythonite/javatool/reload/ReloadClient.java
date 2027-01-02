package pythonite.reload;

import net.fabricmc.api.ClientModInitializer;
import net.fabricmc.fabric.api.client.event.lifecycle.v1.ClientTickEvents;
import net.minecraft.client.Minecraft;

public final class ReloadClient implements ClientModInitializer {
    @Override
    public void onInitializeClient() {
        Reload.assets = () -> Minecraft.getInstance().reloadResourcePacks();
        Reload.quit = () -> Minecraft.getInstance().stop();
        ClientTickEvents.END_CLIENT_TICK.register(client -> Reload.poll(client.getSingleplayerServer()));
    }
}
