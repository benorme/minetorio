package dev.throughput.world;

import com.google.gson.JsonArray;
import com.google.gson.JsonObject;
import net.minecraft.core.Direction;
import net.minecraft.util.GsonHelper;
import org.joml.Matrix4f;
import org.joml.Vector3f;
import org.jspecify.annotations.Nullable;

/** A box of a {@code tpmodel} in model units, turned by {@code turn} if that is not null. */
public record ModelBox(float[] from, float[] to, @Nullable Matrix4f turn) {
	/**
	 * Model units to a tile, whatever a model was drawn at. Everything read from a
	 * model is brought to these once, here; how many blocks a tile is comes later.
	 */
	public static final int UNITS = 16;

	/** What a model's own lengths are multiplied by to get units. */
	public static float unit(JsonObject model) {
		return (float) UNITS / GsonHelper.getAsInt(model, "pixels_per_block", 16);
	}

	public static float[] floats(JsonArray a, float by) {
		float[] out = new float[a.size()];

		for (int i = 0; i < out.length; i++) {
			out[i] = a.get(i).getAsFloat() * by;
		}

		return out;
	}

	public static ModelBox read(JsonObject box, float unit) {
		Matrix4f turn = null;

		if (box.has("rotation")) {
			JsonObject r = box.getAsJsonObject("rotation");
			float[] axis = floats(r.getAsJsonArray("axis"), 1);
			float[] o = floats(r.getAsJsonArray("origin"), unit);
			Vector3f n = new Vector3f(axis[0], axis[1], axis[2]).normalize();
			turn = new Matrix4f().translation(o[0], o[1], o[2]).rotate((float) Math.toRadians(r.get("angle").getAsFloat()), n).translate(-o[0], -o[1], -o[2]);
		}

		return new ModelBox(floats(box.getAsJsonArray("from"), unit), floats(box.getAsJsonArray("to"), unit), turn);
	}

	/** Moved and scaled about the ground: {@code p * scale + (dx, 0, dz)}. */
	public ModelBox fitted(float scale, float dx, float dz) {
		Matrix4f t = this.turn == null ? null
				: new Matrix4f().translation(dx, 0, dz).scale(scale).mul(this.turn).scale(1 / scale).translate(-dx, 0, -dz);
		return new ModelBox(new float[] {this.from[0] * scale + dx, this.from[1] * scale, this.from[2] * scale + dz},
				new float[] {this.to[0] * scale + dx, this.to[1] * scale, this.to[2] * scale + dz}, t);
	}

	/** The upright box around it: least x, y, z, then greatest. */
	public float[] bounds() {
		return bounds(this.turn);
	}

	/** The same after {@code by} instead of its own turn. */
	public float[] bounds(@Nullable Matrix4f by) {
		float[] out = {Float.MAX_VALUE, Float.MAX_VALUE, Float.MAX_VALUE, -Float.MAX_VALUE, -Float.MAX_VALUE, -Float.MAX_VALUE};

		for (int i = 0; i < 8; i++) {
			Vector3f p = corner(i, by);

			for (int k = 0; k < 3; k++) {
				out[k] = Math.min(out[k], p.get(k));
				out[k + 3] = Math.max(out[k + 3], p.get(k));
			}
		}

		return out;
	}

	/** One of its eight corners, turned. */
	Vector3f corner(int i, @Nullable Matrix4f by) {
		Vector3f p = new Vector3f((i & 1) == 0 ? this.from[0] : this.to[0], (i & 2) == 0 ? this.from[1] : this.to[1], (i & 4) == 0 ? this.from[2] : this.to[2]);
		return by == null ? p : by.transformPosition(p);
	}

	/** Whether one bumps into it, as into a trunk, and does not walk through it as through leaves. */
	boolean thick() {
		for (int k = 0; k < 3; k++) {
			if (this.to[k] - this.from[k] < 2) {
				return false;
			}
		}

		return true;
	}

	/** Whether a point in the box's own, unturned space is inside, or within {@code slack} of it. */
	public boolean holds(Vector3f p, float slack) {
		return p.x >= this.from[0] - slack && p.x <= this.to[0] + slack && p.y >= this.from[1] - slack && p.y <= this.to[1] + slack
				&& p.z >= this.from[2] - slack && p.z <= this.to[2] + slack;
	}

	/** The main direction a normal is nearest to. Ties go up or down first, then north or south. */
	public static Direction nearest(float x, float y, float z) {
		float ax = Math.abs(x);
		float ay = Math.abs(y);
		float az = Math.abs(z);

		if (ay >= Math.max(ax, az) - 1e-4f) {
			return y > 0 ? Direction.UP : Direction.DOWN;
		}

		return az >= ax - 1e-4f ? z > 0 ? Direction.SOUTH : Direction.NORTH : x > 0 ? Direction.EAST : Direction.WEST;
	}
}
