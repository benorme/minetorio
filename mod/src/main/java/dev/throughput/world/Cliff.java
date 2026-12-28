package dev.throughput.world;

import com.google.gson.JsonObject;
import dev.throughput.nat.ChunkData;
import dev.throughput.nat.Layout;
import net.minecraft.util.GsonHelper;
import org.jspecify.annotations.Nullable;

/**
 * How cliffs lie. The core tells of each which way it runs and where none carries on
 * from it; which piece that takes and how it is turned is the art's rule ({@code laying.py}).
 * A cliff fills a cell of 4 by 4 tiles, though the core gives it only two of them. A
 * piece of a crater's {@code rim} lies anywhere, turned by eighths, and reaches out of its cell.
 * {@code solid} lies about its middle, by the code of the piece; a rim's is there twice, 16 more
 * being the one turned by an eighth.
 */
public record Cliff(boolean rim, Solid solid) {
	/** The most tiles that one and what it changes can lie across. */
	public static final int REACH = 7;
	private static final int RIM = 6;
	private static final int ASKEW = 16;
	/** How many drawings there are of straight, turning left, turning right, beginning, ending, alone. */
	private static final int[] LOOKS = {2, 1, 1, 1, 1, 1};
	private static final int NONE = 4;

	static @Nullable Cliff read(JsonObject model, @Nullable Solid solid) {
		String rule = GsonHelper.getAsString(model, "cliff", null);
		return rule == null || solid == null ? null : new Cliff(rule.equals("crater"), solid);
	}

	/** How many blocks it may reach across, either way. */
	public int side() {
		return this.solid.w();
	}

	/** The block at whose north-western corner its middle is, from where the core has it. */
	public int middle(int at) {
		return this.rim ? Math.floorDiv(at + Layout.FX / Scale.BLOCKS_PER_TILE / 2, Layout.FX / Scale.BLOCKS_PER_TILE)
				: Scale.block(Math.floorDiv(at, Layout.FX));
	}

	/** The first block it may reach. */
	public int first(int at) {
		return middle(at) - side() / 2;
	}

	/** The piece that lies there, and 256 times its direction, in sixteenths clockwise. */
	public int piece(ChunkData.Entity e) {
		int way = e.shape() & 31;
		int x = Math.floorDiv(e.x(), Layout.FX);
		int z = Math.floorDiv(e.z(), Layout.FX);

		if (way == 0 || way > Layout.SHAPE_CLIFF_WAYS) {
			way = Layout.SHAPE_CLIFF_WAYS;
		}

		// North, east, south, west, and none.
		int from = (way - 1) / 4;
		int to = (way - 1) % 4;
		to += to >= from ? 1 : 0;

		if (this.rim) {
			from = from == NONE ? to + 2 & 3 : from;
			to = to == NONE ? from + 2 & 3 : to;
			// The way it goes as it comes in, and as it leaves; it lies between them.
			int in = 4 * (from + 1 & 3);
			int out = 4 * (to - 1 & 3);
			return RIM + 8 * ((Wild.hash(x, z, 41) >>> 4) % 2) | (in + ((out - in + 8 & 15) - 8) / 2 & 15) << 8;
		}

		boolean begins = from == NONE || (e.shape() & Layout.SHAPE_CLIFF_LOOSE_FROM) != 0;
		boolean ends = to == NONE || (e.shape() & Layout.SHAPE_CLIFF_LOOSE_TO) != 0;
		int shape = begins && ends ? 5 : begins ? 3 : ends ? 4 : (to - from & 3) == 2 ? 0 : (to - from & 3) == 1 ? 1 : 2;
		int turn = begins && (!ends || from == NONE) ? to - 1 : from - 3;
		return shape + 8 * ((Wild.hash(x, z, 41) >>> 4) % LOOKS[shape]) | (turn & 3) * 4 << 8;
	}

	/** The column over a block of the world. */
	long column(ChunkData.Entity e, int x, int z) {
		int piece = piece(e);
		int turn = piece >> 8;
		return this.solid.at((piece & 255) + (turn % 4 == 0 ? 0 : ASKEW), turn / 4, x - first(e.x()), z - first(e.z()));
	}

	/** Its highest block, in blocks. */
	double top(ChunkData.Entity e) {
		return this.solid.top(piece(e) & 255);
	}
}
