package dev.throughput.mixin;

import com.llamalad7.mixinextras.injector.v2.WrapWithCondition;
import dev.throughput.world.SimChunkGenerator;
import java.util.Set;
import net.minecraft.world.level.chunk.ChunkAccess;
import net.minecraft.world.level.chunk.status.ChunkStatusTasks;
import net.minecraft.world.level.levelgen.Heightmap;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;

/** Chunks laid by us come with their height maps, so the game need not look for the top of every column. */
@Mixin(ChunkStatusTasks.class)
abstract class ChunkStatusTasksMixin {
	@WrapWithCondition(method = "lambda$buildTerrain$0",
			at = @At(value = "INVOKE", target = "Lnet/minecraft/world/level/levelgen/Heightmap;primeHeightmaps(Lnet/minecraft/world/level/chunk/ChunkAccess;Ljava/util/Set;)V"))
	private static boolean throughput$unknown(ChunkAccess chunk, Set<Heightmap.Types> types) {
		return !SimChunkGenerator.laid(chunk);
	}
}
