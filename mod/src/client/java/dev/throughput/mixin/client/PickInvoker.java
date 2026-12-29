package dev.throughput.mixin.client;

import net.minecraft.client.Minecraft;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.gen.Invoker;

/** What a press of the key that picks blocks does; it waits until the key has turned out not to be held, see Gathering. */
@Mixin(Minecraft.class)
public interface PickInvoker {
	@Invoker("pickBlockOrEntity")
	void throughput$pickNow();
}
