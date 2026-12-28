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

	/**
	 * Joins squares of a patch, {@code side} to a side, that have the same number into rectangles. What starts at one is
	 * in {@code across} and {@code down}, 0 for none; numbers below 0 are left out. {@code of} is used up.
	 */
	static void join(int[] of, int side, int[] across, int[] down) {
		for (int i = 0; i < of.length; i++) {
			int same = of[i];

			if (same < 0) {
				continue;
			}

			int w = 1;

			while (i % side + w < side && of[i + w] == same) {
				w++;
			}

			int h = 1;

			while (i + h * side < of.length && run(of, i + h * side, w, same)) {
				h++;
			}

			for (int k = 0; k < w * h; k++) {
				of[i + k / w * side + k % w] = -1;
			}

			across[i] = w;
			down[i] = h;
		}
	}

	private static boolean run(int[] of, int from, int w, int same) {
		for (int k = 0; k < w; k++) {
			if (of[from + k] != same) {
				return false;
			}
		}

		return true;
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
