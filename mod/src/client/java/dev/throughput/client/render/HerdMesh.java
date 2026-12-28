package dev.throughput.client.render;

import com.mojang.blaze3d.vertex.VertexFormat;
import com.mojang.renderpearl.api.GpuFormat;
import dev.throughput.world.ModelBox;
import dev.throughput.world.Scale;
import java.util.ArrayList;
import java.util.List;
import java.util.function.Function;
import net.minecraft.client.renderer.texture.TextureAtlasSprite;
import net.minecraft.resources.Identifier;
import org.jspecify.annotations.Nullable;

/**
 * A whole creature in one mesh, near or from afar. Each corner brings how its part moves, so
 * the GPU walks it and one creature is one instance. That leaves room for a part to move in
 * one way, on a body that goes up and down as it walks; a model that needs more is refused.
 * In blocks, from where the core has it, which is under its neck: see {@link #MOUTH}.
 */
final class HerdMesh {
	static final VertexFormat FORMAT = VertexFormat.builder(0)
			.addAttribute("Position", GpuFormat.RGB32_FLOAT)
			.addAttribute("Color", GpuFormat.RGBA8_UNORM)
			.addAttribute("UV0", GpuFormat.RG32_FLOAT)
			.addAttribute("Normal", GpuFormat.RGBA8_SNORM)
			.addAttribute("Pivot", GpuFormat.RGBA32_FLOAT)
			.addAttribute("Axis", GpuFormat.RGBA32_FLOAT)
			.addAttribute("Lift", GpuFormat.RGBA32_FLOAT)
			.addAttribute("Wave", GpuFormat.RGBA32_FLOAT)
			.build();
	/** Ints to a vertex. */
	static final int STRIDE = FORMAT.getVertexSize() / 4;

	/** Where a vertex says how its part moves: the last of the pivot. */
	private static final int KIND = 10;
	/** How a part moves, as in {@code herd.vsh}. {@link #FAR} is added in the mesh for afar. */
	static final int STILL = 0;
	static final int STEP = 1;
	static final int ATTACK = 2;
	static final int SPIN = 3;
	static final int FAR = 4;

	/**
	 * How far ahead of its place a creature's mouth is, in blocks. The core stops its small box at a wall; a body drawn about the middle
	 * of that box would have its head come out behind the wall. So the longer ones are set back, and all of them bite about into its middle.
	 */
	static final float MOUTH = 0.7f * Scale.BLOCKS_PER_TILE;
	private static final int Z = 2;
	private static final int PIVOT_Z = KIND - 1;

	/** Seconds until the shaders' clock starts over. */
	private static final float ROUND = DynamicRenderer.CLOCK / 60f;

	final int[] data;
	final int vertices;
	/** Where the shared buffer has it, or -1. */
	int first = -1;

	HerdMesh(int[] data) {
		this.data = data;
		this.vertices = data.length / STRIDE;
	}

	/**
	 * One sort of creature: its two meshes, the strides it makes to a tile, its size, 1 being that of the meshes, and where
	 * what it spits leaves it, as in {@link TpModel}; one that bites has no such place.
	 */
	static final class Kind {
		final HerdMesh near;
		final HerdMesh far;
		final float strides;
		final float size;
		final TpModel.@Nullable Muzzle muzzle;
		/** How far behind its middle the next one of a row has its own, in tiles; and of a head, what comes behind it. */
		final float behind;
		/** In blocks: how far its body falls when its legs give way, and how high all of it is. */
		final float drop;
		final float top;
		/** How far its model is set back, in blocks as they are seen. */
		final float back;
		@Nullable Kind ring;
		@Nullable Kind tail;
		/** For whoever lays out a herd: how many are near, on the border and far, and where the next of each goes. */
		final int[] counted = new int[3];
		final int[] next = new int[3];

		Kind(HerdMesh near, HerdMesh far, float strides, float size, TpModel.@Nullable Muzzle muzzle, float behind) {
			this(near, far, strides, size, muzzle, behind, 0);
		}

		Kind(HerdMesh near, HerdMesh far, float strides, float size, TpModel.@Nullable Muzzle muzzle, float behind, float back) {
			this.back = back * size;
			this.near = near;
			this.far = far;
			this.strides = strides;
			this.size = size;
			this.muzzle = muzzle;
			this.behind = behind;
			float low = Float.MAX_VALUE;
			float high = 0;

			for (int i = 0; i < near.data.length; i += STRIDE) {
				float y = Float.intBitsToFloat(near.data[i + 1]);
				high = Math.max(high, y);

				if (Float.intBitsToFloat(near.data[i + KIND]) != STEP) {
					low = Math.min(low, y);
				}
			}

			this.drop = Math.clamp(low, 0, high) * size;
			this.top = high * size;
		}

		/** Where its model is from its place along x, facing so many turns clockwise from north; and along z. */
		float backX(float facing) {
			return -this.back * (float) Math.sin(facing * 2 * Math.PI);
		}

		float backZ(float facing) {
			return this.back * (float) Math.cos(facing * 2 * Math.PI);
		}

		static Kind of(TpModel model, Function<Identifier, TextureAtlasSprite> sprites) {
			float strides = 0;

			for (TpModel.Part p : model.parts()) {
				if (p.anim() != null && p.anim().step() != null) {
					if (strides != 0 && strides != p.anim().rate()) {
						throw new IllegalArgumentException("legs that walk at different rates");
					}

					strides = p.anim().rate();
				}
			}

			HerdMesh near = mesh(model, sprites, strides, false);
			HerdMesh far = mesh(model, sprites, strides, true);
			// Those in a row are held by the ones before and behind them.
			float back = strides == 0 || model.behind() != 0 ? 0 : Math.max(0, near.front() - MOUTH / model.size());
			near.setBack(back);
			far.setBack(back);
			return new Kind(near, far, strides, model.size(), model.muzzle(), model.behind() / ModelBox.UNITS, back);
		}
	}

	/** How far ahead of the middle its head reaches at rest; legs do not count. */
	float front() {
		float least = 0;

		for (int i = 0; i < this.data.length; i += STRIDE) {
			if (Float.intBitsToFloat(this.data[i + KIND]) != STEP) {
				least = Math.min(least, Float.intBitsToFloat(this.data[i + Z]));
			}
		}

		return -least;
	}

	void setBack(float by) {
		for (int i = 0; i < this.data.length; i += STRIDE) {
			this.data[i + Z] = Float.floatToRawIntBits(Float.intBitsToFloat(this.data[i + Z]) + by);
			this.data[i + PIVOT_Z] = Float.floatToRawIntBits(Float.intBitsToFloat(this.data[i + PIVOT_Z]) + by);
		}
	}

	private static HerdMesh mesh(TpModel model, Function<Identifier, TextureAtlasSprite> sprites, float strides, boolean far) {
		List<int[]> parts = new ArrayList<>();
		float x = model.w() * ModelBox.UNITS / 2f;
		float z = model.h() * ModelBox.UNITS / 2f;

		for (int i = 0; i < model.parts().size(); i++) {
			TpModel.Part p = model.parts().get(i);

			if (p.lod() == (far ? TpModel.Part.NEAR : TpModel.Part.FAR)) {
				continue;
			}

			float[] how = moves(model, i, strides, far, x, z);

			for (TpModel.Quad q : p.quads()) {
				BakedTpModel.BakedQuad b = BakedTpModel.piece(q, q.uv(), sprites.apply(q.texture()), 0, 0, 1, 1, null, q.glow(), false, false, 0);
				parts.add(corners(BakedTpModel.moved(b, x, z), how));
			}
		}

		int[] out = new int[parts.size() * 4 * STRIDE];

		for (int i = 0; i < parts.size(); i++) {
			System.arraycopy(parts.get(i), 0, out, i * 4 * STRIDE, 4 * STRIDE);
		}

		return new HerdMesh(out);
	}

	private static int[] corners(BakedTpModel.BakedQuad q, float[] how) {
		int[] out = new int[4 * STRIDE];
		int n = 0;
		int normal = q.face().getStepX() * 127 & 0xFF | (q.face().getStepY() * 127 & 0xFF) << 8 | (q.face().getStepZ() * 127 & 0xFF) << 16
				| (q.glow() ? 127 << 24 : 0);

		for (int k = 0; k < 4; k++) {
			for (int i = 0; i < 3; i++) {
				out[n++] = Float.floatToRawIntBits(q.pos()[k * 3 + i]);
			}

			int argb = q.color(k, 1);
			out[n++] = argb & 0xFF00FF00 | argb >> 16 & 0xFF | (argb & 0xFF) << 16;
			out[n++] = Float.floatToRawIntBits(q.uv()[k * 2]);
			out[n++] = Float.floatToRawIntBits(q.uv()[k * 2 + 1]);
			out[n++] = normal;

			for (float f : how) {
				out[n++] = Float.floatToRawIntBits(f);
			}
		}

		return out;
	}

	/**
	 * The last four attributes for all corners of a part: pivot and kind; axis and how far it turns about it;
	 * the same for lifting; rate and phase of that, then how high its body bobs and how often to a stride.
	 */
	static float[] moves(TpModel model, int part, float strides, boolean far, float x, float z) {
		float[] out = new float[16];
		int kind = STILL;

		for (int i = part; i >= 0; i = model.parts().get(i).parent()) {
			TpModel.Anim a = model.parts().get(i).anim();

			if (a == null) {
				continue;
			}

			if (a.slide()) {
				if (a.driver() != TpModel.Driver.TRAVEL || !a.triangle() || a.offset() != 0 || a.axis()[1] != 1 || out[14] != 0) {
					throw new IllegalArgumentException("a body that slides in a way herds do not");
				}

				// Whole strides, so that a stride can be counted from 0 to 1 over and over.
				int often = strides == 0 ? 0 : Math.round(a.rate() / strides);

				if (strides == 0 || Math.abs(a.rate() - often * strides) > 0.01f * a.rate()) {
					throw new IllegalArgumentException("a body that does not bob in time with its legs");
				}

				out[14] = a.scale() * BakedTpModel.BLOCK;
				out[15] = often;
				continue;
			}

			if (kind != STILL || out[14] != 0 || a.offset() != 0) {
				throw new IllegalArgumentException("a part that moves in more ways than one");
			}

			float scale = a.scale();
			float rate = a.rate();

			if (a.step() != null && a.driver() == TpModel.Driver.TRAVEL) {
				kind = STEP;
				rate = 1;
				System.arraycopy(a.step().axis(), 0, out, 8, 3);
				out[11] = (float) Math.toRadians(a.step().lift());
				out[13] = a.step().phase();
			} else if (a.driver() == TpModel.Driver.ATTACK && a.triangle()) {
				kind = ATTACK;
			} else if (a.driver() == TpModel.Driver.WORK && !a.triangle()) {
				kind = SPIN;
				// Degrees in a second, so that it has come round when the clock starts over.
				scale = Math.round(scale * rate * ROUND / 360) * 360 / ROUND;
				rate = 1;
			} else {
				throw new IllegalArgumentException("a part that moves as herds do not: " + a.driver());
			}

			out[0] = (a.pivot()[0] - x) * BakedTpModel.BLOCK;
			out[1] = a.pivot()[1] * BakedTpModel.BLOCK;
			out[2] = (a.pivot()[2] - z) * BakedTpModel.BLOCK;
			System.arraycopy(a.axis(), 0, out, 4, 3);
			out[7] = (float) Math.toRadians(scale);
			out[12] = rate;
		}

		out[3] = kind + (far ? FAR : 0);
		return out;
	}
}
