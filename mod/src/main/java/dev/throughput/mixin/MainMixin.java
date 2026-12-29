package dev.throughput.mixin;

import dev.throughput.OldName;
import java.io.IOException;
import java.io.UncheckedIOException;
import net.minecraft.server.Main;
import net.minecraft.world.level.storage.LevelResource;
import net.minecraft.world.level.storage.LevelStorageSource;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.ModifyArg;

@Mixin(Main.class)
abstract class MainMixin {
	/**
	 * A server without a game of its own has locked its world here and written nothing into it. A little later it writes
	 * the world's own file, with today's names, and that must not happen to a world that this version cannot go on with.
	 * An error ends the start, and the log says why.
	 */
	@ModifyArg(method = "main", at = @At(value = "INVOKE", target = "Lnet/minecraft/server/packs/repository/ServerPacksSource;createPackRepository(Lnet/minecraft/world/level/storage/LevelStorageSource$LevelStorageAccess;)Lnet/minecraft/server/packs/repository/PackRepository;"))
	private static LevelStorageSource.LevelStorageAccess throughput$renamed(LevelStorageSource.LevelStorageAccess world) {
		try {
			OldName.world(world.getLevelPath(LevelResource.ROOT).toAbsolutePath().normalize());
			return world;
		} catch (IOException e) {
			world.safeClose();
			throw new UncheckedIOException("The world is not opened. Nothing in it has been changed. " + e.getMessage(), e);
		}
	}
}
