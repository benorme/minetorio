package dev.throughput.client.render;

import com.mojang.blaze3d.vertex.PoseStack;
import com.mojang.blaze3d.vertex.VertexConsumer;
import com.mojang.math.Axis;
import dev.throughput.client.SimClient;
import dev.throughput.nat.ChunkData;
import dev.throughput.nat.Layout;
import dev.throughput.nat.Protos;
import dev.throughput.world.ModelBox;
import dev.throughput.world.Scale;
import java.util.ArrayList;
import java.util.IdentityHashMap;
import java.util.List;
import java.util.Map;
import net.minecraft.client.renderer.SubmitNodeCollector;
import net.minecraft.client.renderer.rendertype.RenderType;
import net.minecraft.client.renderer.rendertype.RenderTypes;
import net.minecraft.client.renderer.texture.OverlayTexture;
import net.minecraft.client.renderer.texture.TextureAtlas;
import net.minecraft.client.renderer.texture.TextureAtlasSprite;
import net.minecraft.util.LightCoordsUtil;
import org.joml.Matrix4f;
import org.joml.Vector3f;
import org.jspecify.annotations.Nullable;

/**
 * A thing that is not there yet, in its own shape: see-through, glowing, of one colour, and
 * with an arrow if it matters which way it faces. Drawn by the game's own means, so that a
 * shader pack has it too. A shape is gathered once and then only copied, and there are few at
 * a time: what is in hand, and what has just been asked for. Render thread.
 */
public final class Hologram {
	/** What it is drawn in: the tint of its texture, then the glow over it. */
	public enum Tone {
		CLEAR(0xB08CD2FF, 0x4038A0FF, 0xF0D8F4FF),
		BLOCKED(0xB0FF9080, 0x48FF3020, 0xF0FFD8D0),
		ASKED(0x808CD2FF, 0x3038A0FF, 0xA0D8F4FF);

		final int texture;
		final int glow;
		final int arrow;

		Tone(int texture, int glow, int arrow) {
			this.texture = texture;
			this.glow = glow;
			this.arrow = arrow;
		}
	}

	/** Floats to a quad: four corners in blocks from the middle of the footprint on the ground, their UVs, the normal, and whether it is whole, without holes in its texture. */
	private static final int QUAD = 12 + 8 + 3 + 1;
	/** What is no higher than this has its arrow on top; one looks down on it. */
	private static final float LOW = 1.4f;
	private static final Map<Object, Hologram> MADE = new IdentityHashMap<>();
	private static @Nullable Models madeOf;

	private final float[] quads;
	/** In blocks. */
	private final float top;
	/** From side to side or from the ground up, whichever is more. */
	private final float size;
	/** How it stands when it faces north, in sixteenths of a turn. */
	private final int turn;

	private Hologram(List<float[]> quads, int turn) {
		this.quads = new float[quads.size() * QUAD];
		this.turn = turn;
		float top = 0;
		float wide = 0;

		for (int i = 0; i < quads.size(); i++) {
			float[] q = quads.get(i);
			System.arraycopy(q, 0, this.quads, i * QUAD, QUAD);

			for (int k = 0; k < 12; k += 3) {
				top = Math.max(top, q[k + 1]);
				wide = Math.max(wide, Math.max(Math.abs(q[k]), Math.abs(q[k + 2])));
			}
		}

		this.top = top;
		this.size = Math.max(top, 2 * wide);
	}

	private static Hologram of(Protos.EntityProto p) {
		Models models = Models.current();

		if (madeOf != models) {
			madeOf = models;
			MADE.clear();
		}

		return MADE.computeIfAbsent(p, k -> make(models, p));
	}

	/** How high it reaches as it is drawn at rest, in blocks. */
	public static float top(Protos.EntityProto p) {
		return of(p).top;
	}

	private static Hologram make(Models models, Protos.EntityProto p) {
		List<float[]> out = new ArrayList<>();

		if (p.entityClass() == Layout.CLASS_TRACK) {
			BakedTpModel ramp = p.name().equals("rail-ramp") ? models.named("rail-ramp", TrackKit.RAMP_WIDTH, TrackKit.RAMP_LENGTH) : null;

			if (ramp != null) {
				return new Hologram(all(models, ramp.model), ramp.model.turn());
			}

			// One straight piece, from the middle of its north edge to that of its south edge.
			ChunkData.Rail rail = new ChunkData.Rail(0, Layout.FX, 0, Layout.FX, 2 * Layout.FX, 0, 8, false, false, Layout.RAIL_STRAIGHT);
			SimClient.Statics alone = new SimClient.Statics(new ChunkData.Entity[0], new short[0], new short[0], null, new ChunkData.Wire[0], new ChunkData.Rail[] {rail}, null);

			for (int i = 0; i < 4; i++) {
				for (BakedTpModel.BakedQuad q : models.track(alone, i & 1, i >> 1)) {
					out.add(quad(q.pos(), q.uv(), Scale.block(i & 1) - Scale.BLOCKS_PER_TILE, Scale.block(i >> 1) - Scale.BLOCKS_PER_TILE, 1, true));
				}
			}

			return new Hologram(out, 0);
		}

		TpModel m = models.get(p).model;
		return new Hologram(all(models, m), m.turn());
	}

	/** All of a model as it is pictured, its moving parts too. */
	private static List<float[]> all(Models models, TpModel m) {
		List<float[]> out = new ArrayList<>();
		Matrix4f[] posed = m.posed();
		Vector3f v = new Vector3f();

		for (int i = 0; i < posed.length; i++) {
			TpModel.Part part = m.parts().get(i);

			if (part.lod() == TpModel.Part.FAR || !TpModel.visible(part.shapes(), 0)) {
				continue;
			}

			for (TpModel.Quad q : part.quads()) {
				TextureAtlasSprite sprite = models.sprite(q.texture());
				BakedTpModel.BakedQuad b = BakedTpModel.piece(q, q.uv(), sprite, 0, 0, 1, 1, null, false, false, false, 0);
				float[] pos = new float[12];

				for (int k = 0; k < 12; k += 3) {
					posed[i].transformPosition(b.pos()[k], b.pos()[k + 1], b.pos()[k + 2], v);
					pos[k] = v.x;
					pos[k + 1] = v.y;
					pos[k + 2] = v.z;
				}

				out.add(quad(pos, b.uv(), -m.w() * ModelBox.UNITS / 2f, -m.h() * ModelBox.UNITS / 2f, BakedTpModel.BLOCK, !BakedTpModel.holes(sprite, q, 0, 0, 1, 1)));
			}
		}

		return out;
	}

	private static float[] quad(float[] pos, float[] uv, float dx, float dz, float scale, boolean whole) {
		float[] out = new float[QUAD];

		for (int k = 0; k < 12; k += 3) {
			out[k] = (pos[k] + dx) * scale;
			out[k + 1] = pos[k + 1] * scale;
			out[k + 2] = (pos[k + 2] + dz) * scale;
		}

		System.arraycopy(uv, 0, out, 12, 8);
		System.arraycopy(BakedTpModel.normal(out), 0, out, 20, 3);
		out[23] = whole ? 1 : 0;
		return out;
	}

	/**
	 * Draws one. The pose stands at the middle of its footprint on the ground, {@code x, y, z}
	 * blocks from the eye; {@code d} is how deep the footprint is from front to back, in blocks.
	 */
	public static void submit(SubmitNodeCollector out, PoseStack pose, double x, double y, double z, Protos.EntityProto p, int dir, float d, Tone tone) {
		Hologram h = of(p);
		pose.pushPose();
		pose.translate(x, y, z);
		pose.pushPose();
		int turns = dir + h.turn & 15;
		pose.rotateDegrees(Axis.YP, -22.5f * turns);
		// Where the eye is as the shape sees it.
		double angle = turns * Math.PI / 8;
		float ex = (float) (-x * Math.cos(angle) - z * Math.sin(angle));
		float ez = (float) (x * Math.sin(angle) - z * Math.cos(angle));
		float ey = (float) -y;
		RenderType textured = RenderTypes.entityTranslucentEmissive(TextureAtlas.LOCATION_BLOCKS);
		out.submitCustomGeometry(pose, textured, (at, to) -> h.put(at.pose(), to, ex, ey, ez, tone.texture, true));
		out.submitCustomGeometry(pose, RenderTypes.lightning(), (at, to) -> h.put(at.pose(), to, ex, ey, ez, tone.glow, false));
		pose.popPose();

		if (p.is(Layout.PF_FACES)) {
			pose.rotateDegrees(Axis.YP, -22.5f * dir);
			TextureAtlasSprite plain = Models.current().plain();
			boolean low = h.top <= LOW;

			if (low) {
				pose.translate(0, h.top + 0.08f, 0);
			} else {
				pose.translate(0, 0.08f, -d / 2 - 0.75f);
			}

			out.submitCustomGeometry(pose, textured, (at, to) -> arrow(at.pose(), to, plain, tone.arrow));
		}

		pose.popPose();
	}

	/** Up to this many blocks something is drawn as it is; what is larger is fainter, as it has more faces behind each other, and fills the view. */
	private static final float SMALL = 4;
	private static final float FAINTEST = 0.45f;
	/** Of something large, what is this near, in blocks, hides nothing behind it. */
	private static final float NEAR = 0.5f;
	private static final float FADE = 6;

	/** Copies the faces that look at the eye. */
	private void put(Matrix4f pose, VertexConsumer to, float ex, float ey, float ez, int argb, boolean textured) {
		float[] q = this.quads;
		Vector3f v = new Vector3f();
		// Turned only about the upright, so that a normal turns as a place does.
		float cos = pose.m00();
		float sin = pose.m02();
		float over = Math.max(0, this.size - SMALL);
		float all = Math.max(FAINTEST, 1 - over * 0.05f);
		float fade = Math.min(FADE, over);

		for (int i = 0; i < q.length; i += QUAD) {
			if (!textured && q[i + 23] == 0) {
				// The glow has no texture, and would fill the holes.
				continue;
			}

			float nx = q[i + 20];
			float ny = q[i + 21];
			float nz = q[i + 22];

			if ((ex - q[i]) * nx + (ey - q[i + 1]) * ny + (ez - q[i + 2]) * nz <= 0) {
				continue;
			}

			float seen = fade == 0 ? all : all * Math.clamp((distance(q, i, ex, ey, ez) - NEAR) / fade, 0.1f, 1);
			int color = BakedTpModel.shade(argb, 0.8f + 0.2f * ny - 0.12f * Math.abs(nx)) & 0xFFFFFF | (int) ((argb >>> 24) * seen) << 24;

			for (int k = 0; k < 4; k++) {
				pose.transformPosition(q[i + k * 3], q[i + k * 3 + 1], q[i + k * 3 + 2], v);

				if (textured) {
					to.addVertex(v.x, v.y, v.z, color, q[i + 12 + k * 2], q[i + 13 + k * 2], OverlayTexture.NO_OVERLAY, LightCoordsUtil.FULL_BRIGHT,
							nx * cos - nz * sin, ny, nz * cos + nx * sin);
				} else {
					to.addVertex(v.x, v.y, v.z).setColor(color);
				}
			}
		}
	}

	/** From a point to the box round a quad. */
	private static float distance(float[] q, int i, float x, float y, float z) {
		float dx = apart(x, q[i], q[i + 3], q[i + 6], q[i + 9]);
		float dy = apart(y, q[i + 1], q[i + 4], q[i + 7], q[i + 10]);
		float dz = apart(z, q[i + 2], q[i + 5], q[i + 8], q[i + 11]);
		return (float) Math.sqrt(dx * dx + dy * dy + dz * dz);
	}

	private static float apart(float at, float a, float b, float c, float d) {
		return Math.max(0, Math.max(Math.min(Math.min(a, b), Math.min(c, d)) - at, at - Math.max(Math.max(a, b), Math.max(c, d))));
	}

	/** Flat on the ground, a block and a half long, pointing north: x and z of its outline, two quads. */
	private static final float[] ARROW = {
			-0.16f, 0.62f, 0.16f, 0.62f, 0.16f, -0.05f, -0.16f, -0.05f,
			-0.5f, -0.05f, 0, -0.05f, 0, -0.7f, 0, -0.7f,
			0, -0.05f, 0.5f, -0.05f, 0, -0.7f, 0, -0.7f,
	};

	private static void arrow(Matrix4f pose, VertexConsumer to, TextureAtlasSprite plain, int argb) {
		Vector3f v = new Vector3f();
		float u = (plain.getU0() + plain.getU1()) / 2;
		float w = (plain.getV0() + plain.getV1()) / 2;

		for (int i = 0; i < ARROW.length; i += 2) {
			pose.transformPosition(ARROW[i], 0, ARROW[i + 1], v);
			to.addVertex(v.x, v.y, v.z, argb, u, w, OverlayTexture.NO_OVERLAY, LightCoordsUtil.FULL_BRIGHT, 0, 1, 0);
		}
	}
}
