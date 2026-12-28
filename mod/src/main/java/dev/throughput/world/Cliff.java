package dev.throughput.world;

import com.google.gson.JsonArray;
import com.google.gson.JsonElement;
import com.google.gson.JsonObject;
import dev.throughput.nat.ChunkData;
import dev.throughput.nat.Layout;
import java.util.Map;
import net.minecraft.util.GsonHelper;
import org.jspecify.annotations.Nullable;

/**
 * How cliffs lie. The core tells of each which way it runs and where none carries on
 * from it; which piece that takes and how it is turned is the art's rule ({@code laying.py}).
 * A cliff fills a cell of 4 by 4 tiles, though the core gives it only two of them. A
 * piece of a crater's {@code rim} lies anywhere, turned by eighths, and reaches out of its cell.
 * {@code heights} are quarters of a block for each block about its middle, row by row, by
 * the code of the piece; that of a rim is there twice, 16 more being the one turned by an eighth.
 */
public record Cliff(boolean rim, int side, byte[] @Nullable [] heights) {
	/** The most tiles that one and what it changes can lie across. */
	public static final int REACH = 7;
	private static final int RIM = 6;
	private static final int ASKEW = 16;
	/** How many drawings there are of straight, turning left, turning right, beginning, ending, alone. */
	private static final int[] LOOKS = {2, 1, 1, 1, 1, 1};
	private static final int NONE = 4;

	static @Nullable Cliff read(JsonObject model) {
		String rule = GsonHelper.getAsString(model, "cliff", null);

		if (rule == null) {
			return null;
		}

		byte[][] heights = new byte[ASKEW * 2][];
		int side = 0;

		for (Map.Entry<String, JsonElement> piece : model.getAsJsonObject("solid").entrySet()) {
			JsonArray rows = piece.getValue().getAsJsonArray();
			side = rows.size();
			byte[] out = new byte[side * side];

			for (int i = 0; i < out.length; i++) {
				out[i] = (byte) Math.round(rows.get(i / side).getAsJsonArray().get(i % side).getAsFloat() * 4);
			}

			heights[Integer.parseInt(piece.getKey())] = out;
		}

		return new Cliff(rule.equals("crater"), side, heights);
	}

	/** The block at whose north-western corner its middle is, from where the core has it. */
	public int middle(int at) {
		return this.rim ? Math.floorDiv(at + Layout.FX / Scale.BLOCKS_PER_TILE / 2, Layout.FX / Scale.BLOCKS_PER_TILE)
				: Scale.block(Math.floorDiv(at, Layout.FX));
	}

	/** The first block it may reach. */
	public int first(int at) {
		return middle(at) - this.side / 2;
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

	/** How many quarters of a block are filled over a block. */
	int over(ChunkData.Entity e, int x, int z) {
		int i = x - first(e.x());
		int k = z - first(e.z());

		if (i < 0 || k < 0 || i >= this.side || k >= this.side) {
			return 0;
		}

		int piece = piece(e);
		int turn = piece >> 8;
		byte[] table = this.heights[(piece & 255) + (turn % 4 == 0 ? 0 : ASKEW)];
		int n = this.side - 1;

		return table == null ? 0 : switch (turn / 4) {
		case 0 -> table[k * this.side + i];
		case 1 -> table[(n - i) * this.side + k];
		case 2 -> table[(n - k) * this.side + n - i];
		default -> table[i * this.side + n - k];
		};
	}

	/** Its highest block, in blocks. */
	double top(ChunkData.Entity e) {
		byte[] table = this.heights[piece(e) & 255];
		int top = 0;

		for (byte b : table == null ? new byte[0] : table) {
			top = Math.max(top, b);
		}

		return top / 4.0;
	}
}
