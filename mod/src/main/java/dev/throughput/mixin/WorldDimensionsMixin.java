package dev.throughput.mixin;

import com.llamalad7.mixinextras.injector.ModifyReturnValue;
import dev.throughput.world.SimChunkGenerator;
import net.minecraft.resources.ResourceKey;
import net.minecraft.world.level.dimension.LevelStem;
import net.minecraft.world.level.levelgen.WorldDimensions;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;

@Mixin(WorldDimensions.class)
abstract class WorldDimensionsMixin {
	/** Fabric answers for the levels a mod adds, but not for an overworld that is ours. Else each opening of such a world would ask for a backup. */
	@ModifyReturnValue(method = "isVanillaLike", at = @At("RETURN"))
	private static boolean throughput$ours(boolean is, ResourceKey<LevelStem> key, LevelStem stem) {
		return is || stem.generator() instanceof SimChunkGenerator;
	}
}
