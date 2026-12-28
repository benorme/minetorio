package dev.throughput.world;

import com.google.gson.JsonArray;
import com.google.gson.JsonElement;
import com.google.gson.JsonObject;
import java.util.Map;
import net.minecraft.util.Mth;
import org.jspecify.annotations.Nullable;

/**
 * Which blocks something in the wild fills, as the art says it: for each of its shape
 * codes a column, as {@link Volume} has them, for every block, row by row from the
 * north-west, as it was drawn. In the model a number is how high a block is filled, and
 * two are a roof, from where to where: one walks under it.
 */
public record Solid(int w, int h, long[] @Nullable [] columns) {
	/** Null if the model says none, or says it of a rock, whose blocks follow from its {@code heights}. */
	static @Nullable Solid read(JsonObject model) {
		if (!model.has("solid") || model.has("heights")) {
			return null;
		}

		Map<String, JsonElement> tables = model.getAsJsonObject("solid").asMap();
		long[][] out = new long[tables.keySet().stream().mapToInt(Integer::parseInt).max().orElseThrow() + 1][];
		int w = 0;
		int h = 0;

		for (Map.Entry<String, JsonElement> e : tables.entrySet()) {
			JsonArray rows = e.getValue().getAsJsonArray();
			h = rows.size();
			w = rows.get(0).getAsJsonArray().size();
			long[] table = new long[w * h];

			for (int i = 0; i < table.length; i++) {
				JsonElement v = rows.get(i / w).getAsJsonArray().get(i % w);
				boolean roof = v.isJsonArray();
				// A block is filled from below, so a roof begins with a whole one.
				table[i] = Volume.pile(roof ? Mth.floor(v.getAsJsonArray().get(0).getAsFloat()) : 0,
						Math.round((roof ? v.getAsJsonArray().get(1) : v).getAsFloat() * 4));
			}

			out[Integer.parseInt(e.getKey())] = table;
		}

		return new Solid(w, h, out);
	}

	/** The column over a block, counted from the north-west of the piece after its quarter turns clockwise. */
	long at(int code, int quarters, int x, int z) {
		boolean across = (quarters & 1) != 0;
		long[] table = code < this.columns.length ? this.columns[code] : null;

		if (table == null || x < 0 || z < 0 || x >= (across ? this.h : this.w) || z >= (across ? this.w : this.h)) {
			return 0;
		}

		return switch (quarters & 3) {
		case 0 -> table[z * this.w + x];
		case 1 -> table[(this.h - 1 - x) * this.w + z];
		case 2 -> table[(this.h - 1 - z) * this.w + this.w - 1 - x];
		default -> table[x * this.w + this.w - 1 - z];
		};
	}

	/** Its highest block, in blocks. */
	double top(int code) {
		double top = 0;

		for (long column : code < this.columns.length && this.columns[code] != null ? this.columns[code] : new long[0]) {
			top = Math.max(top, Volume.top(column));
		}

		return top;
	}
}
