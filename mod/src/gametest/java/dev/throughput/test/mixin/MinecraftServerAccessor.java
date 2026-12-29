package dev.throughput.test.mixin;

import net.minecraft.server.MinecraftServer;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.gen.Accessor;

/** How many ticks it is until the game saves by itself, so that nobody has to wait five minutes for it. */
@Mixin(MinecraftServer.class)
public interface MinecraftServerAccessor {
	@Accessor("ticksUntilAutosave")
	int ticksUntilAutosave();

	@Accessor("ticksUntilAutosave")
	void saveIn(int ticks);
}
