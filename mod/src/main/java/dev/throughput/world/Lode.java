package dev.throughput.world;

import dev.throughput.nat.Land;
import dev.throughput.nat.Protos;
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

/** Ore as a drill of the sim finds it: a field it stands on, or else all of Minecraft's that lies below, down to the bottom of the world. */
final class Lode {
	/** How much a block of ore yields. */
	private static final int PER_BLOCK = 60;
	/** And a tile without any: stone, for as long as anybody will drill there. */
	private static final int PLENTY = 1_000_000;
	private static final String STONE = "stone";
	/** Of the ground of one tile. */
	private static final int BLOCKS = Scale.BLOCKS_PER_TILE * Scale.BLOCKS_PER_TILE;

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
	 * them: the field there, or the ore there is most of, or stone where there is none. A tile it knows something of stays.
	 */
	static List<Action.OreTile> below(BlockGetter level, int y, int x0, int z0, int across, List<Protos.ResourceProto> all, Known known) {
		ToIntFunction<String> resources = all.stream().map(Protos.ResourceProto::name).toList()::indexOf;
		List<Action.OreTile> field = field(level, y, x0, z0, across, all, resources, known);
		return field != null ? field : deep(level, y, x0, z0, across, resources, known);
	}

	/** Null if there is no field. */
	private static @Nullable List<Action.OreTile> field(BlockGetter level, int y, int x0, int z0, int across, List<Protos.ResourceProto> all, ToIntFunction<String> resources, Known known) {
		List<Action.OreTile> out = null;

		for (int i = 0; i < across * across; i++) {
			int x = x0 + i % across;
			int z = z0 + i / across;
			Land.Ore ore = null;
			int units = 0;

			for (int k = 0; k < BLOCKS; k++) {
				BlockState s = level.getBlockState(block(x, z, k, y - 1));

				if (s.getBlock() instanceof FieldBlock f) {
					ore = f.ore;
					units += FieldBlock.amount(s);
				}
			}

			int resource = ore == null ? -1 : resources.applyAsInt(ore.resource);

			if (resource < 0) {
				continue;
			}

			out = out == null ? new ArrayList<>() : out;

			if (!known.at(x, z)) {
				// Of what never runs out a field says how good it is, in percent.
				Protos.ResourceProto p = all.get(resource);
				long amount = p.infinite() ? (long) units * p.normal() / 100 / BLOCKS : units / BLOCKS;
				out.add(new Action.OreTile(x, z, resource, (int) Math.clamp(amount, 1, Integer.MAX_VALUE)));
			}
		}

		return out;
	}

	private static BlockPos block(int x, int z, int k, int y) {
		return new BlockPos(Scale.block(x) + k % Scale.BLOCKS_PER_TILE, y, Scale.block(z) + k / Scale.BLOCKS_PER_TILE);
	}

	/** How many blocks of a tile of the ground that drills stand on at {@code y} are of a field. */
	static int left(BlockGetter level, int y, int x, int z) {
		int n = 0;

		for (int k = 0; k < BLOCKS; k++) {
			n += level.getBlockState(block(x, z, k, y - 1)).getBlock() instanceof FieldBlock ? 1 : 0;
		}

		return n;
	}

	private static List<Action.OreTile> deep(BlockGetter level, int y, int x0, int z0, int across, ToIntFunction<String> resources, Known known) {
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
		if (s.getBlock() instanceof FieldBlock f) {
			return f.ore.resource.equals(resource) ? FieldBlock.bare(s) : null;
		}

		int k = kind(s);
		return k < 0 || !KINDS.get(k).resource.equals(resource) ? null : (s.is(KINDS.get(k).ore) ? Blocks.STONE : Blocks.DEEPSLATE).defaultBlockState();
	}
}
