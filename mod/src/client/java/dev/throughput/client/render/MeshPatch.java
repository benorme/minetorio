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
	private final int version;
	private int last;

	/** {@code version} is that of what the patch is worked out from, read before it. */
	MeshPatch(BlockAndTintGetter level, BlockPos pos, int version) {
		this.level = new WeakReference<>(level);
		this.chunkX = pos.getX() >> 4;
		this.chunkZ = pos.getZ() >> 4;
		this.version = version;
		this.last = order(pos);
	}

	private static int order(BlockPos pos) {
		return (pos.getZ() & 15) << 4 | pos.getX() & 15;
	}

	/**
	 * Whether the build that {@code patch} was made for has now come to {@code pos}. The level
	 * alone does not tell: Sodium has one for each thread and fills it anew. But a build
	 * goes through the blocks of a layer in order, and comes to each once, so one that starts
	 * no later than the last ended is told by that. It starts later only if other blocks
	 * lie there now, and then {@link dev.throughput.client.StaticCache#version} has moved.
	 */
	static boolean goesOn(@Nullable MeshPatch patch, BlockAndTintGetter level, BlockPos pos, int version) {
		int now = order(pos);

		if (patch == null || patch.version != version || now <= patch.last || patch.chunkX != pos.getX() >> 4 || patch.chunkZ != pos.getZ() >> 4 || patch.level.get() != level) {
			return false;
		}

		patch.last = now;
		return true;
	}
}
