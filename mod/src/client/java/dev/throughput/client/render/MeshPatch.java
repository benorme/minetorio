package dev.throughput.client.render;

import java.lang.ref.WeakReference;
import net.minecraft.client.renderer.block.BlockAndTintGetter;
import net.minecraft.core.BlockPos;
import org.jspecify.annotations.Nullable;

/**
 * What the blocks of one of the game's chunks have in common while its mesh is being
 * built: worked out at the first of them, kept by the thread for the rest. Each build
 * needs its own, as the world may have changed since the last one of the same chunk.
 */
abstract class MeshPatch {
	private final WeakReference<BlockAndTintGetter> level;
	private final int chunkX;
	private final int chunkZ;
	private int last;

	MeshPatch(BlockAndTintGetter level, BlockPos pos) {
		this.level = new WeakReference<>(level);
		this.chunkX = pos.getX() >> 4;
		this.chunkZ = pos.getZ() >> 4;
		this.last = order(pos);
	}

	private static int order(BlockPos pos) {
		return (pos.getZ() & 15) << 4 | pos.getX() & 15;
	}

	/**
	 * Whether the build that {@code patch} was made for has now come to {@code pos}. The level
	 * alone does not tell: Sodium has one for each thread and fills it anew. But a build
	 * goes through the blocks of a layer in order, and comes to each once.
	 */
	static boolean goesOn(@Nullable MeshPatch patch, BlockAndTintGetter level, BlockPos pos) {
		int now = order(pos);

		if (patch == null || patch.level.get() != level || patch.chunkX != pos.getX() >> 4 || patch.chunkZ != pos.getZ() >> 4 || now <= patch.last) {
			return false;
		}

		patch.last = now;
		return true;
	}
}
