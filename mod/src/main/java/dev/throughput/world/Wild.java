package dev.throughput.world;

import com.google.gson.JsonArray;
import com.google.gson.JsonElement;
import com.google.gson.JsonObject;
import dev.throughput.nat.Layout;
import java.util.LinkedHashSet;
import java.util.Set;
import net.minecraft.util.GsonHelper;
import org.joml.Vector3f;
import org.jspecify.annotations.Nullable;

/**
 * How things stand that grew or fell where they are, off the grid: in how many directions
 * one may face, from how small to how big it is, and how many looks it has, all by its
 * place as the core holds it, in 1/256 tile. The rule is the art's ({@code laying.py}).
 * {@code foot} is what of it is solid near the ground: the corners of that, x and z from its middle in tiles as it was
 * drawn; empty if one walks through it, and null for a rock.
 */
public record Wild(int turns, float least, float most, int looks, float @Nullable [] foot) {
	/** How far from the middle of its footprint a rock may lie, in tiles either way: so it stays in the blocks that are solid. */
	private static final float STRAY = 0.25f;
	/** How much of a trunk one bumps into, in tiles from the ground. Above that it may lean over the tiles beside it. */
	private static final int NEAR_GROUND = 1;

	/** What {@code wild} says in a model, or null if it stands as it was drawn. */
	public static @Nullable Wild read(JsonObject model) {
		JsonObject o = GsonHelper.getAsJsonObject(model, "wild", null);

		if (o == null) {
			return null;
		}

		JsonArray scale = o.getAsJsonArray("scale");
		return new Wild(o.get("turns").getAsInt(), scale.get(0).getAsFloat(), scale.get(1).getAsFloat(), GsonHelper.getAsInt(o, "looks", 1),
				model.has("heights") ? null : foot(model));
	}

	private static float[] foot(JsonObject model) {
		float unit = ModelBox.unit(model);
		float x = model.getAsJsonArray("footprint").get(0).getAsInt() / 2f;
		float z = model.getAsJsonArray("footprint").get(1).getAsInt() / 2f;
		// Most looks of a tree have the same trunk.
		Set<Long> corners = new LinkedHashSet<>();

		for (JsonElement p : model.getAsJsonArray("parts")) {
			for (JsonElement el : p.getAsJsonObject().getAsJsonArray("boxes")) {
				ModelBox b = ModelBox.read(el.getAsJsonObject(), unit);

				if (!b.thick()) {
					continue;
				}

				float top = Math.min(b.to()[1], b.from()[1] + NEAR_GROUND * ModelBox.UNITS);
				ModelBox low = new ModelBox(b.from(), new float[] {b.to()[0], top, b.to()[2]}, b.turn());

				for (int i = 0; i < 8; i++) {
					Vector3f c = low.corner(i, b.turn());
					corners.add((long) Float.floatToIntBits(c.x / ModelBox.UNITS - x) << 32 | Float.floatToIntBits(c.z / ModelBox.UNITS - z) & 0xFFFFFFFFL);
				}
			}
		}

		float[] out = new float[corners.size() * 2];
		int n = 0;

		for (long c : corners) {
			out[n++] = Float.intBitsToFloat((int) (c >> 32));
			out[n++] = Float.intBitsToFloat((int) c);
		}

		return out;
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

	/**
	 * How far from the middle of its footprint one stands, in tiles to the east, or else to the south; the footprint is so many tiles
	 * from {@code first} on. That is where the core has it, half a tile off at most. A trunk is held back as far as it takes to keep it
	 * on its own tiles, as only their blocks can be solid for it. A rock goes half the way.
	 */
	public float stray(int px, int pz, int first, int tiles, boolean east) {
		float off = ((east ? px : pz) - first * Layout.FX) / (float) Layout.FX - tiles / 2f;

		if (this.foot == null) {
			return off * 2 * STRAY;
		}

		double turn = 2 * Math.PI * turn(px, pz) / this.turns;
		float size = scale(px, pz);
		float sin = (float) Math.sin(turn) * size;
		float cos = (float) Math.cos(turn) * size;
		float low = 0;
		float high = 0;

		for (int i = 0; i < this.foot.length; i += 2) {
			float v = east ? this.foot[i] * cos - this.foot[i + 1] * sin : this.foot[i] * sin + this.foot[i + 1] * cos;
			low = Math.min(low, v);
			high = Math.max(high, v);
		}

		float least = -tiles / 2f - low;
		float most = tiles / 2f - high;
		return least > most ? (least + most) / 2 : Math.clamp(off, least, most);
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
