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
import dev.throughput.world.TrackPath;
import dev.throughput.world.TrackPlan;
import java.nio.ByteBuffer;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.IdentityHashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.CompletableFuture;
import net.minecraft.client.renderer.SubmitNodeCollector;
import net.minecraft.client.renderer.rendertype.RenderTypes;
import net.minecraft.client.renderer.texture.OverlayTexture;
import net.minecraft.client.renderer.texture.TextureAtlas;
import net.minecraft.client.renderer.texture.TextureAtlasSprite;
import net.minecraft.util.LightCoordsUtil;
import net.minecraft.util.Util;
import org.joml.Matrix4f;
import org.joml.Vector3f;
import org.jspecify.annotations.Nullable;

/**
 * A thing that is not there yet, in its own shape: see-through, glowing, of one colour, and
 * with an arrow to where it puts things, if it has a front. Drawn by the game's own means, so that a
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

	/**
	 * What lies over what. The game keeps what is submitted in one order in a hash map by render type,
	 * so that which of two types is drawn first changes from one start to the next: under the texture
	 * the glow is all but gone.
	 */
	private static final int GLOW = 1;
	private static final int THROUGH = 2;

	/** Floats to a quad: four corners in blocks from the middle of the footprint on the ground, their UVs, the normal, and whether it is whole, without holes in its texture. */
	private static final int QUAD = 12 + 8 + 3 + 1;
	/** What is no higher than this has its arrow on top; one looks down on it. */
	private static final float LOW = 1.4f;
	/** Made aside, which takes milliseconds the first time. Render thread. */
	private static final Map<Object, CompletableFuture<Hologram>> MADE = new IdentityHashMap<>();
	private static final Map<Object, CompletableFuture<Hologram>> SIMPLE = new IdentityHashMap<>();
	/** Pieces of track by kind and direction. */
	private static final Map<Integer, Hologram> PIECES = new HashMap<>();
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

	static CompletableFuture<Hologram> of(Protos.EntityProto p) {
		Models models = models();
		return MADE.computeIfAbsent(p, k -> CompletableFuture.supplyAsync(() -> make(models, p, false), Util.backgroundExecutor()));
	}

	/** As it is drawn from afar: with far fewer faces, if its model has that. */
	static CompletableFuture<Hologram> simple(Protos.EntityProto p) {
		Models models = models();
		return SIMPLE.computeIfAbsent(p, k -> CompletableFuture.supplyAsync(() -> make(models, p, true), Util.backgroundExecutor()));
	}

	private static Models models() {
		Models models = Models.current();

		if (madeOf != models) {
			madeOf = models;
			MADE.clear();
			PIECES.clear();
			SIMPLE.clear();
		}

		return models;
	}

	int faces() {
		return this.quads.length / QUAD;
	}

	/** Writes all of it as {@link PlanMesh} has it, with its middle on the ground at a place. Any thread. */
	void write(ByteBuffer out, float x, float y, float z, int dir, int argb) {
		float[] q = this.quads;
		double angle = (dir + this.turn & 15) * Math.PI / 8;
		float cos = (float) Math.cos(angle);
		float sin = (float) Math.sin(angle);

		for (int i = 0; i < q.length; i += QUAD) {
			// From above lighter, as in the light of day.
			int color = BakedTpModel.shade(argb, 0.8f + 0.2f * q[i + 21] - 0.12f * Math.abs(q[i + 20])) & 0xFFFFFF | argb & 0xFF000000;

			for (int k = 0; k < 4; k++) {
				float px = q[i + k * 3];
				float pz = q[i + k * 3 + 2];
				PlanMesh.corner(out, x + px * cos - pz * sin, y + q[i + k * 3 + 1], z + px * sin + pz * cos, q[i + 12 + k * 2], q[i + 13 + k * 2], color);
			}
		}
	}

	/** How high it reaches as it is drawn at rest, in blocks; 0 until its shape is made. */
	public static float top(Protos.EntityProto p) {
		CompletableFuture<Hologram> made = of(p);
		return made.isDone() ? made.join().top : 0;
	}

	private static Hologram make(Models models, Protos.EntityProto p, boolean far) {
		List<float[]> out = new ArrayList<>();

		if (p.entityClass() == Layout.CLASS_TRACK) {
			BakedTpModel ramp = p.name().equals("rail-ramp") ? models.named("rail-ramp", TrackKit.RAMP_WIDTH, TrackKit.RAMP_LENGTH) : null;

			if (ramp != null) {
				return new Hologram(all(models, ramp.model, ramp.model.posed(), far), ramp.model.turn());
			}

			// One straight piece, from the middle of its north edge to that of its south edge.
			return track(models, new ChunkData.Rail(0, Layout.FX, 0, Layout.FX, 2 * Layout.FX, 0, 8, false, false, Layout.RAIL_STRAIGHT), 1);
		}

		TpModel m = models.get(p).model;
		// Pictures have an arm turned aside. Before it stands it points the way the arrow does, to where it will put things down. The owner's wish 40.
		return new Hologram(all(models, m, p.around().arm() ? m.posed(TpModel.Driver.ARM_ROT, ACROSS) : m.posed(), far), m.turn());
	}

	/** A piece of track by itself, within one chunk, about a point as many tiles from its corner both ways. */
	private static Hologram track(Models models, ChunkData.Rail rail, int middle) {
		SimClient.Statics alone = new SimClient.Statics(new ChunkData.Entity[0], new short[0], new short[0], null, new ChunkData.Wire[0], new ChunkData.Rail[] {rail}, null);
		List<float[]> out = new ArrayList<>();
		int[] under = TrackPath.tiles(rail);

		for (int i = 0; i < under.length; i += 2) {
			for (BakedTpModel.BakedQuad q : models.track(alone, under[i], under[i + 1])) {
				out.add(quad(q.pos(), q.uv(), Scale.block(under[i] - middle), Scale.block(under[i + 1] - middle), 1, true));
			}
		}

		return new Hologram(out, 0);
	}

	/** Draws a piece of track where it is to lie, {@code x, y, z} blocks from the eye to its middle on the ground. */
	public static void track(SubmitNodeCollector out, PoseStack pose, double x, double y, double z, TrackPlan.Piece piece, Tone tone) {
		Models models = models();
		Hologram h = PIECES.computeIfAbsent(piece.kind() << 4 | piece.dir(), k -> {
			int middle = 16;
			ChunkData.Rail r = piece.rail();
			int dx = middle * Layout.FX - piece.x();
			int dz = middle * Layout.FX - piece.z();
			return track(models, new ChunkData.Rail(0, r.ax() + dx, r.az() + dz, r.bx() + dx, r.bz() + dz, r.aDir(), r.bDir(), false, false, r.kind()), middle);
		});
		pose.pushPose();
		pose.translate(x, y, z);
		h.shape(out, pose, x, y, z, 0, tone, 1);
		pose.popPose();
	}

	/** An arrow by itself, flat over a point on the ground, {@code x, y, z} blocks from the eye. */
	public static void arrow(SubmitNodeCollector out, PoseStack pose, double x, double y, double z, int dir, Tone tone) {
		pose.pushPose();
		pose.translate(x, y, z);
		flat(out, pose, Mark.ARROW, place(dir, 0.4f, Scale.BLOCKS_PER_TILE, Scale.BLOCKS_PER_TILE, -x, -y, -z), tone.arrow);
		pose.popPose();
	}

	/** Half a turn from where an arm takes. */
	private static final float ACROSS = 0.5f;

	/** All of a model, its moving parts too, each where {@code posed} has it. */
	private static List<float[]> all(Models models, TpModel m, Matrix4f[] posed, boolean far) {
		List<float[]> out = new ArrayList<>();
		Vector3f v = new Vector3f();

		for (int i = 0; i < posed.length; i++) {
			TpModel.Part part = m.parts().get(i);

			if (part.lod() == (far ? TpModel.Part.NEAR : TpModel.Part.FAR) || !TpModel.visible(part.shapes(), 0)) {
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
	 * blocks from the eye; {@code w} is how wide the footprint is from side to side, in blocks,
	 * and {@code d} how deep from front to back. {@code seen}, from 0 to 1, is how much of it is to be seen.
	 */
	public static void submit(SubmitNodeCollector out, PoseStack pose, double x, double y, double z, Protos.EntityProto p, int dir, float w, float d, Tone tone, float seen) {
		if (seen <= 0) {
			return;
		}

		CompletableFuture<Hologram> made = of(p);

		if (!made.isDone()) {
			// It fades in anyway; no picture waits for it.
			return;
		}

		Hologram h = made.join();
		pose.pushPose();
		pose.translate(x, y, z);

		// An arm has its marks where it takes from and where it puts down, see mark.
		if (p.arrow(dir) >= 0 && !p.around().arm()) {
			flat(out, pose, Mark.ARROW, place(p.arrow(dir), h.top, w, d, -x, -y, -z), faint(tone.arrow, seen));
		}

		h.shape(out, pose, x, y, z, dir + h.turn & 15, tone, seen);
		pose.popPose();
	}

	/** The shape itself, turned by so many sixteenths; the eye is at minus {@code x, y, z}. */
	private void shape(SubmitNodeCollector out, PoseStack pose, double x, double y, double z, int turns, Tone tone, float seen) {
		pose.pushPose();
		pose.rotateDegrees(Axis.YP, -22.5f * turns);
		// Where the eye is as the shape sees it.
		double angle = turns * Math.PI / 8;
		float ex = (float) (-x * Math.cos(angle) - z * Math.sin(angle));
		float ez = (float) (x * Math.sin(angle) - z * Math.cos(angle));
		float ey = (float) -y;
		out.submitCustomGeometry(pose, RenderTypes.entityTranslucentEmissive(TextureAtlas.LOCATION_BLOCKS), (at, to) -> put(at.pose(), to, ex, ey, ez, faint(tone.texture, seen), true));
		out.order(GLOW).submitCustomGeometry(pose, RenderTypes.lightning(), (at, to) -> put(at.pose(), to, ex, ey, ez, faint(tone.glow, seen), false));
		pose.popPose();
	}

	/** Of a floor's stripes, how far apart they start and how wide they are, in blocks along the edge of the tile. */
	private static final float APART = 1;
	private static final float WIDE = 0.35f;

	/** A tile of floor, thin and flat; the pose stands at its corner. {@code stripes} lean to the right or left, or there are none if 0. */
	public static void tile(SubmitNodeCollector out, PoseStack pose, int stripes, Tone tone) {
		float n = Scale.BLOCKS_PER_TILE;
		out.submitCustomGeometry(pose, RenderTypes.lightning(), (at, to) -> {
			flat(at.pose(), to, 0.02f, tone.texture & 0xFFFFFF | (tone.texture >>> 25) << 24, 0, n, 0, n);

			for (float x = -n + APART / 4; stripes != 0 && x < n; x += APART) {
				// From the far edge to the near one, cut off at the sides.
				float a = stripes < 0 ? x : x + n;
				float b = stripes < 0 ? x + n : x;
				stripe(at.pose(), to, 0.03f, tone.arrow, a, b, n);
			}
		});
	}

	private static void flat(Matrix4f pose, VertexConsumer to, float y, int argb, float x0, float x1, float z0, float z1) {
		corner(pose, to, x0, y, z0, argb);
		corner(pose, to, x0, y, z1, argb);
		corner(pose, to, x1, y, z1, argb);
		corner(pose, to, x1, y, z0, argb);
	}

	/** Cut into slices, each of which stays inside the tile. */
	private static void stripe(Matrix4f pose, VertexConsumer to, float y, int argb, float far, float near, float n) {
		int slices = 16;

		for (int i = 0; i < slices; i++) {
			float z0 = n * i / slices;
			float z1 = n * (i + 1) / slices;
			float x = far + (near - far) * (i + 0.5f) / slices;
			float x0 = Math.clamp(x, 0, n);
			float x1 = Math.clamp(x + WIDE, 0, n);

			if (x1 > x0) {
				flat(pose, to, y, argb, x0, x1, z0, z1);
			}
		}
	}

	private static int faint(int argb, float seen) {
		return argb & 0xFFFFFF | (int) ((argb >>> 24) * Math.min(1, seen)) << 24;
	}

	/** Over the shape and whatever else stands before it, it shows through, as a name does. */
	private static void flat(SubmitNodeCollector out, PoseStack pose, Mark mark, Matrix4f at, int argb) {
		TextureAtlasSprite plain = Models.current().plain();
		out.submitCustomGeometry(pose, RenderTypes.entityTranslucentEmissive(TextureAtlas.LOCATION_BLOCKS), (in, to) -> flat(in.pose(), mark, at, to, plain, argb, 1));
		out.order(THROUGH).submitCustomGeometry(pose, RenderTypes.textSeeThrough(TextureAtlas.LOCATION_BLOCKS), (in, to) -> flat(in.pose(), mark, at, to, plain, argb, 0.7f));
	}

	/** What stands on a tile this high at most, in blocks, has the mark of an arm on top; in what is taller it shows through, at about the height of the arm's hand. */
	private static final float HAND = 0.6f;
	private static final float MARKED = 0.85f;

	/**
	 * The mark of an arm on a tile it works on: a line across the way it takes from, an arrow the way it puts down. {@code x, y, z}
	 * is the middle of the tile on the ground, in blocks from the eye, and {@code top} how high what stands there is.
	 */
	public static void mark(SubmitNodeCollector out, PoseStack pose, double x, double y, double z, float top, Mark mark, int dir, Tone tone, float seen) {
		if (seen <= 0) {
			return;
		}

		pose.pushPose();
		pose.translate(x, y, z);
		flat(out, pose, mark, lay(dir * Math.PI / 8, 0, 0, (top <= LOW ? top : HAND) + 0.1f, MARKED, -x, -y, -z), faint(tone.arrow, seen));
		pose.popPose();
	}

	/** Rectangles on the ground, of x0, z0, x1, z1 each in tiles from {@code x, z}. {@code through}: also behind and under what stands there, fainter. */
	public static void sheets(SubmitNodeCollector out, PoseStack pose, double x, double y, double z, float[] rects, int argb, boolean through) {
		if (rects.length == 0 || argb >>> 24 == 0) {
			return;
		}

		TextureAtlasSprite plain = Models.current().plain();
		pose.pushPose();
		pose.translate(x, y, z);
		out.submitCustomGeometry(pose, RenderTypes.entityTranslucentEmissive(TextureAtlas.LOCATION_BLOCKS), (in, to) -> sheets(in.pose(), to, plain, rects, argb));

		if (through) {
			out.order(THROUGH).submitCustomGeometry(pose, RenderTypes.textSeeThrough(TextureAtlas.LOCATION_BLOCKS), (in, to) -> sheets(in.pose(), to, plain, rects, faint(argb, 0.45f)));
		}

		pose.popPose();
	}

	private static void sheets(Matrix4f pose, VertexConsumer to, TextureAtlasSprite plain, float[] r, int argb) {
		Vector3f v = new Vector3f();

		for (int i = 0; i < r.length; i += 4) {
			for (int k = 0; k < 4; k++) {
				// Anticlockwise from above, which is the side one sees.
				pose.transformPosition((float) Scale.blocks(r[i + (k == 0 || k == 1 ? 0 : 2)]), 0, (float) Scale.blocks(r[i + (k == 0 || k == 3 ? 1 : 3)]), v);
				point(to, plain, v, argb);
			}
		}
	}

	private static void corner(Matrix4f pose, VertexConsumer to, float x, float y, float z, int argb) {
		Vector3f v = pose.transformPosition(x, y, z, new Vector3f());
		to.addVertex(v.x, v.y, v.z).setColor(argb);
	}

	/** A band along a circle on the ground, of radii in tiles; from a radius of nothing it is a disc. */
	public static void ring(SubmitNodeCollector out, PoseStack pose, double x, double y, double z, float inner, float outer, int argb, boolean through) {
		TextureAtlasSprite plain = Models.current().plain();
		pose.pushPose();
		pose.translate(x, y, z);
		out.submitCustomGeometry(pose, RenderTypes.entityTranslucentEmissive(TextureAtlas.LOCATION_BLOCKS), (in, to) -> ring(in.pose(), to, plain, inner, outer, argb));

		if (through) {
			out.order(THROUGH).submitCustomGeometry(pose, RenderTypes.textSeeThrough(TextureAtlas.LOCATION_BLOCKS), (in, to) -> ring(in.pose(), to, plain, inner, outer, faint(argb, 0.45f)));
		}

		pose.popPose();
	}

	private static void ring(Matrix4f pose, VertexConsumer to, TextureAtlasSprite plain, float inner, float outer, int argb) {
		// Corners that stand out by a finger's breadth at most.
		int n = Math.clamp((int) (outer * 4), 32, 256);
		Vector3f v = new Vector3f();

		for (int i = 0; i < n; i++) {
			double a = Math.TAU * i / n;
			double b = Math.TAU * (i + 1) / n;
			double[] corners = {a, inner, b, inner, b, outer, a, outer};

			for (int k = 0; k < 8; k += 2) {
				pose.transformPosition((float) (Math.sin(corners[k]) * Scale.blocks(corners[k + 1])), 0, (float) (-Math.cos(corners[k]) * Scale.blocks(corners[k + 1])), v);
				point(to, plain, v, argb);
			}
		}
	}

	private static void point(VertexConsumer to, TextureAtlasSprite plain, Vector3f v, int argb) {
		to.addVertex(v.x, v.y, v.z, argb, (plain.getU0() + plain.getU1()) / 2, (plain.getV0() + plain.getV1()) / 2, OverlayTexture.NO_OVERLAY, LightCoordsUtil.FULL_BRIGHT, 0, 1, 0);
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

	/** Something flat with a dark rim, of outlines from the north clockwise, x and z in blocks, and the faces of its top as places in them. */
	public enum Mark {
		/** It points north. */
		ARROW(new float[] {0, -0.72f, 0.56f, -0.06f, 0.19f, -0.06f, 0.19f, 0.66f, -0.19f, 0.66f, -0.19f, -0.06f, -0.56f, -0.06f}, new int[] {0, 6, 1, 1, 5, 4, 3, 2}),
		/** Across. */
		LINE(new float[] {0.78f, -0.13f, 0.78f, 0.13f, -0.78f, 0.13f, -0.78f, -0.13f}, new int[] {3, 2, 1, 0});

		final float[] outline;
		final int[] faces;

		Mark(float[] outline, int[] faces) {
			this.outline = outline;
			this.faces = faces;
		}
	}

	private static final float LONG = 0.72f;
	/** How thick it is, and how far its dark rim stands out. */
	private static final float THICK = 0.1f;
	private static final float RIM = 0.07f;
	private static final int DARK = 0x0A2A66;
	/** It is never seen flatter than this, from wherever one looks. */
	private static final double LEAN = Math.toRadians(42);

	/**
	 * Where an arrow goes, seen from the middle of the footprint: over what is low, and of what is
	 * tall on the ground outside the edge it points over; if the eye is right there, inside that edge,
	 * as nobody looks between their feet. It grows with the footprint, and leans towards the eye.
	 */
	static Matrix4f place(int arrow, float top, float w, float d, double eyeX, double eyeY, double eyeZ) {
		double angle = arrow * Math.PI / 8;
		boolean low = top <= LOW;
		// On what is low it lies between the eye and whatever is behind, so it is smaller there.
		float size = Math.clamp(Math.min(w, d) / Scale.BLOCKS_PER_TILE * (low ? 0.85f : 0.7f), low ? 0.85f : 1.15f, 4);
		double off = low ? 0 : d / 2 + 0.15 + LONG * size;

		if (!low && Math.hypot(eyeX - Math.sin(angle) * off, eyeZ + Math.cos(angle) * off) < LONG * size + 1) {
			off = d / 2 - 0.15 - LONG * size;
		}

		return lay(angle, Math.sin(angle) * off, -Math.cos(angle) * off, low ? top + 0.1f : 0.1f, size, eyeX, eyeY, eyeZ);
	}

	/** At a place on the ground and so high above it, turned by an angle from north and leaning towards the eye. */
	private static Matrix4f lay(double angle, double x, double z, float up, float size, double eyeX, double eyeY, double eyeZ) {
		double far = Math.max(1e-3, Math.hypot(eyeX - x, eyeZ - z));
		double lean = 0;
		double rise = 0;

		// Its near side stays above what is under it, so leaning lifts it, and lifted it is seen flatter.
		for (int i = 0; i < 6; i++) {
			lean = Math.clamp(LEAN - Math.atan2(eyeY - up - rise, far), 0, Math.toRadians(75));
			rise = Math.sin(lean) * LONG * size;
		}

		return new Matrix4f().translate((float) x, up + (float) rise, (float) z)
				.rotate((float) lean, (float) ((eyeZ - z) / far), 0, (float) ((x - eyeX) / far)).rotateY((float) -angle).scale(size);
	}

	private static void flat(Matrix4f pose, Mark mark, Matrix4f at, VertexConsumer to, TextureAtlasSprite plain, int argb, float share) {
		Matrix4f all = new Matrix4f(pose).mul(at);
		int light = argb & 0xFFFFFF | (int) ((argb >>> 24) * share) << 24;
		int dark = DARK | (int) (0xE0 * share * (argb >>> 24) / 0xF0) << 24;
		int n = mark.outline.length / 2;

		for (int i : mark.faces) {
			corner(all, to, plain, mark, i, true, -THICK, dark);
		}

		for (int i = 0; i < n; i++) {
			int next = (i + 1) % n;
			corner(all, to, plain, mark, i, false, 0, dark);
			corner(all, to, plain, mark, next, false, 0, dark);
			corner(all, to, plain, mark, next, true, -THICK, dark);
			corner(all, to, plain, mark, i, true, -THICK, dark);
		}

		for (int i : mark.faces) {
			corner(all, to, plain, mark, i, false, 0, light);
		}
	}

	private static void corner(Matrix4f all, VertexConsumer to, TextureAtlasSprite plain, Mark mark, int i, boolean rim, float y, int argb) {
		float x = mark.outline[i * 2];
		float z = mark.outline[i * 2 + 1];

		if (rim && mark == Mark.LINE) {
			// It is thin: a share of its width would not be seen.
			x += Math.signum(x) * RIM;
			z += Math.signum(z) * RIM;
		} else if (rim) {
			x *= 1 + RIM * 2;
			z *= 1 + RIM * 2;
		}

		point(to, plain, all.transformPosition(x, y, z, new Vector3f()), argb);
	}
}
