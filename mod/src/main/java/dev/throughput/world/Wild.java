package dev.throughput.world;

import com.google.gson.JsonArray;
import com.google.gson.JsonObject;
import dev.throughput.nat.Layout;
import net.minecraft.util.GsonHelper;
import org.jspecify.annotations.Nullable;

/**
 * How things stand that grew or fell where they are, off the grid: in how many directions
 * one may face, from how small to how big it is, and how many looks it has, all by its
 * place as the core holds it, in 1/256 tile. The rule is the art's ({@code laying.py}).
 */
public record Wild(int turns, float least, float most, int looks) {
	/** How far from the middle of its footprint one may stand, in tiles either way: so it stays in the blocks that are solid. */
	private static final float STRAY = 0.25f;

	/** Tiles across one of the game's chunks. */
	public static final int CHUNK = 16 / Scale.BLOCKS_PER_TILE;

	/** Off the grid too, but laid by a rule of its own. */
	public static final Wild AS_IT_IS = new Wild(16, 1, 1, 1);

	/** What {@code wild} says in a model, or null if it stands on the grid as it was drawn. */
	public static @Nullable Wild read(JsonObject model) {
		JsonObject o = GsonHelper.getAsJsonObject(model, "wild", null);

		if (o == null) {
			return model.has("cliff") ? AS_IT_IS : null;
		}

		JsonArray scale = o.getAsJsonArray("scale");
		return new Wild(o.get("turns").getAsInt(), scale.get(0).getAsFloat(), scale.get(1).getAsFloat(), GsonHelper.getAsInt(o, "looks", 1));
	}

	/** Which of its directions it faces, clockwise. */
	public int turn(int px, int pz) {
		return (hash(px, pz, 23) >>> 4) % this.turns;
	}

	public float scale(int px, int pz) {
		return this.least + (this.most - this.least) * (hash(px, pz, 24) >>> 4 & 255) / 255;
	}

	/** Which of its looks it wears, {@code shape} being what the core says of it; of a thing with one look, as a tree, that is all. */
	public int look(int px, int pz, int shape) {
		return this.looks == 1 ? shape : ((hash(px, pz, 25) >>> 4) + shape) % this.looks;
	}

	/** How far from the middle of its footprint the core has it, half a tile at most, drawn together to {@link #STRAY}; in tiles. */
	public static float stray(int at, int first, int tiles) {
		return ((at - first * Layout.FX) / (float) Layout.FX - tiles / 2f) * 2 * STRAY;
	}

	/** Whether a tile still belongs to a thing: where two overlap, the later has it. */
	public interface Own {
		boolean at(int x, int z);
	}

	/**
	 * Whether a thing has no tile before one, in the order of reading, in the game's chunk that
	 * begins at {@code fromX}, {@code fromZ}; its footprint begins at {@code minX}, {@code minZ}. The client draws what of it
	 * lies over that chunk from the first, so the server puts a block there.
	 */
	public static boolean first(Own own, int minX, int minZ, int w, int h, int fromX, int fromZ, int x, int z) {
		for (int oz = Math.max(minZ, fromZ); oz < Math.min(minZ + h, fromZ + CHUNK) && oz <= z; oz++) {
			for (int ox = Math.max(minX, fromX); ox < Math.min(minX + w, fromX + CHUNK) && (oz < z || ox < x); ox++) {
				if (own.at(ox, oz)) {
					return false;
				}
			}
		}

		return true;
	}

	/** As the art's {@code hash_}, so that both choose the same. */
	public static int hash(int a, int b, int c) {
		int h = 0x811C9DC5;
		h = (h ^ a & 0xFFFF) * 16777619;
		h = (h ^ b & 0xFFFF) * 16777619;
		h = (h ^ c & 0xFFFF) * 16777619;
		h ^= h >>> 13;
		h *= 0x5BD1E995;
		return h ^ h >>> 15;
	}
}
