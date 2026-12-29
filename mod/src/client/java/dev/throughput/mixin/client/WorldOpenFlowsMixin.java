package dev.throughput.mixin.client;

import dev.throughput.OldName;
import dev.throughput.Throughput;
import java.io.IOException;
import net.minecraft.client.Minecraft;
import net.minecraft.client.gui.screens.AlertScreen;
import net.minecraft.client.gui.screens.TitleScreen;
import net.minecraft.client.gui.screens.worldselection.SelectWorldScreen;
import net.minecraft.client.gui.screens.worldselection.WorldOpenFlows;
import net.minecraft.network.chat.Component;
import net.minecraft.server.WorldStem;
import net.minecraft.server.packs.repository.PackRepository;
import net.minecraft.world.level.storage.LevelResource;
import net.minecraft.world.level.storage.LevelStorageSource;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

@Mixin(WorldOpenFlows.class)
abstract class WorldOpenFlowsMixin {
	/** All has been asked and the world is locked; nothing of its lands has been read. If its folders cannot be renamed it stays shut. */
	@Inject(method = "openWorldDoLoad", at = @At("HEAD"), cancellable = true)
	private void throughput$renamed(LevelStorageSource.LevelStorageAccess world, WorldStem stem, PackRepository packs, CallbackInfo info) {
		try {
			OldName.world(world.getLevelPath(LevelResource.ROOT).toAbsolutePath().normalize());
		} catch (IOException e) {
			Throughput.LOG.error("The world is not opened", e);
			stem.close();
			world.safeClose();
			Minecraft mc = Minecraft.getInstance();
			mc.gui.setScreen(new AlertScreen(() -> mc.gui.setScreen(new SelectWorldScreen(new TitleScreen())), Component.translatable("throughput.renaming"),
					e instanceof OldName.Shut ? Component.translatable("throughput.renaming.shut", e.getMessage()) : Component.translatable("throughput.renaming.failed", e.getMessage())));
			info.cancel();
		}
	}
}
