package dev.throughput.mixin;

import com.llamalad7.mixinextras.injector.ModifyReturnValue;
import dev.throughput.world.FarLand;
import dev.throughput.world.SimChunkGenerator;
import net.minecraft.core.HolderGetter;
import net.minecraft.world.level.LevelHeightAccessor;
import net.minecraft.world.level.chunk.ChunkGenerator;
import net.minecraft.world.level.levelgen.RandomState;
import net.minecraft.world.level.levelgen.synth.NormalNoise;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;

@Mixin(RandomState.class)
abstract class RandomStateMixin {
	/** Once for each level, when it is made. Only ours are touched, and only for {@link FarLand}. */
	@ModifyReturnValue(method = "createForGenerator", at = @At("RETURN"))
	private static RandomState throughput$ground(RandomState made, HolderGetter<NormalNoise> noises, long seed, ChunkGenerator generator, LevelHeightAccessor height) {
		RandomState ours = generator instanceof SimChunkGenerator sim ? FarLand.of(sim, made, noises, seed) : null;
		return ours == null ? made : ours;
	}
}
