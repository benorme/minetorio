package dev.throughput.mixin.client;

import net.minecraft.world.entity.Entity;
import net.minecraft.world.phys.Vec3;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.gen.Invoker;

@Mixin(Entity.class)
public interface CollideInvoker {
	/** How much of a step the world leaves, up a low edge too. */
	@Invoker("collide")
	Vec3 throughput$collide(Vec3 step);
}
