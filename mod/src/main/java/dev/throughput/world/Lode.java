package dev.throughput.world;

import dev.throughput.sim.Action;
import java.util.ArrayList;
import java.util.List;
import java.util.function.ToIntFunction;
import net.minecraft.core.BlockPos;
import net.minecraft.world.level.BlockGetter;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.block.state.BlockState;
import org.jspecify.annotations.Nullable;

/** Minecraft's ores as a drill of the sim finds them: all that lies below, down to the bottom of the world. */
final class Lode {
	/** How much a block of ore yields. */
	private static final int PER_BLOCK = 60;
	/** And a tile without any: stone, for as long as anybody will drill there. */
	private static final int PLENTY = 1_000_000;
	private static final String STONE = "stone";

	private record Kind(String resource, Block ore, Block deep) {
	}

	private static final List<Kind> KINDS = List.of(
			new Kind("iron-ore", Blocks.IRON_ORE, Blocks.DEEPSLATE_IRON_ORE),
			new Kind("copper-ore", Blocks.COPPER_ORE, Blocks.DEEPSLATE_COPPER_ORE),
			new Kind("coal", Blocks.COAL_ORE, Blocks.DEEPSLATE_COAL_ORE));

	private Lode() {
	}

	private static int kind(BlockState s) {
		for (int k = 0; k < KINDS.size(); k++) {
			if (s.is(KINDS.get(k).ore) || s.is(KINDS.get(k).deep)) {
				return k;
			}
		}

		return -1;
	}

	/**
	 * What to tell the sim of a square of tiles, {@code across} to a side, before a drill is built over
	 * them: the ore there is most of, or stone where there is none. A tile it knows something of stays.
	 * {@code resources} gives the number of a resource, or less than 0 if the sim has none of that name.
	 */
	static List<Action.OreTile> below(BlockGetter level, int y, int x0, int z0, int across, ToIntFunction<String> resources, Known known) {
		int[][] n = new int[KINDS.size()][across * across];
		int[] all = new int[KINDS.size()];
		BlockPos.MutableBlockPos pos = new BlockPos.MutableBlockPos();

		for (int i = 0; i < across * across * Scale.BLOCKS_PER_TILE * Scale.BLOCKS_PER_TILE; i++) {
			int bx = i % (across * Scale.BLOCKS_PER_TILE);
			int bz = i / (across * Scale.BLOCKS_PER_TILE);
			pos.set(Scale.block(x0) + bx, 0, Scale.block(z0) + bz);

			for (int down = y - 1; down >= level.getMinY(); down--) {
				int k = kind(level.getBlockState(pos.setY(down)));

				if (k >= 0) {
					n[k][Scale.tile(bz) * across + Scale.tile(bx)]++;
					all[k]++;
				}
			}
		}

		int best = -1;

		for (int k = 0; k < all.length; k++) {
			if (all[k] > (best < 0 ? 0 : all[best]) && resources.applyAsInt(KINDS.get(k).resource) >= 0) {
				best = k;
			}
		}

		int resource = resources.applyAsInt(best < 0 ? STONE : KINDS.get(best).resource);
		List<Action.OreTile> out = new ArrayList<>();

		for (int i = 0; i < across * across && resource >= 0; i++) {
			int amount = best < 0 ? PLENTY : n[best][i] * PER_BLOCK;

			if (amount > 0 && !known.at(x0 + i % across, z0 + i / across)) {
				out.add(new Action.OreTile(x0 + i % across, z0 + i / across, resource, amount));
			}
		}

		return out;
	}

	interface Known {
		boolean at(int tx, int tz);
	}

	/** What is left of a block of ore below a tile that has been worked out, or null if it is another. */
	static @Nullable BlockState spent(BlockState s, String resource) {
		int k = kind(s);
		return k < 0 || !KINDS.get(k).resource.equals(resource) ? null : (s.is(KINDS.get(k).ore) ? Blocks.STONE : Blocks.DEEPSLATE).defaultBlockState();
	}
}
