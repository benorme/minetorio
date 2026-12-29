package dev.throughput.client.render;

import com.mojang.blaze3d.vertex.VertexConsumer;
import dev.throughput.client.SimClient;
import dev.throughput.client.ThroughputClient;
import dev.throughput.nat.ChunkData;
import dev.throughput.nat.Layout;
import dev.throughput.nat.Protos;
import dev.throughput.world.Scale;
import dev.throughput.world.Surfaces;
import dev.throughput.world.Volume;
import net.minecraft.client.renderer.texture.OverlayTexture;
import net.minecraft.client.renderer.texture.TextureAtlasSprite;
import net.minecraft.world.phys.AABB;
import net.minecraft.world.phys.Vec3;
import org.jspecify.annotations.Nullable;

/** Wires between poles and between circuit parts: thin ribbons that sag a little. */
final class Wires {
	private static final int PIECES = 8;
	/** Sag in the middle, per block of span. */
	private static final double SAG = 0.045;
	/** By how much more red sags than copper, and green than red, in blocks: always in this order from the top, so that no colour has to be told. */
	private static final double DEEPER = 0.12;
	/** The least room under a wire, in blocks. */
	private static final double OVER = 0.15;
	/** Of the ends at a machine whose art names no clamp: how far red and green are from its middle, and green under red. */
	private static final double ASIDE = 0.12;
	private static final double UNDER = 0.19;
	/** How high that is at the least. */
	private static final double LOW = 0.3;
	/** By colour: bright enough for sky and grass, and green the lightest, for eyes that see no red or no green. */
	private static final int[] COLOURS = {0xFF8A5226, 0xFFD8302A, 0xFF7FD873};

	private Wires() {
	}

	/** The room in the world that the wires a chunk draws hang in, or null if none reaches further out of it than {@code over} blocks. */
	static @Nullable AABB span(ChunkData.Wire[] wires, int cx, int cz, int over, double low, double high) {
		double x0 = (double) cx * Scale.CHUNK - over;
		double z0 = (double) cz * Scale.CHUNK - over;
		AABB own = new AABB(x0, low, z0, x0 + Scale.CHUNK + 2 * over, high, z0 + Scale.CHUNK + 2 * over);
		AABB all = own;

		for (ChunkData.Wire w : wires) {
			if (w.own()) {
				all = all.minmax(new AABB(w.ax() * Scale.FX, low, w.az() * Scale.FX, w.bx() * Scale.FX, high, w.bz() * Scale.FX));
			}
		}

		return all.equals(own) ? null : all;
	}

	/** Vertices written, or -1 if an end is not known yet. */
	static int draw(VertexConsumer out, ChunkData.Wire w, ThroughputClient.View view, Models models, Vec3 origin, int light) {
		double[] a = end(w.a(), w.aSide(), w.ax(), w.az(), w.bx(), w.bz(), w, view, models);
		double[] b = end(w.b(), w.bSide(), w.bx(), w.bz(), w.ax(), w.az(), w, view, models);

		if (a == null || b == null) {
			return -1;
		}

		int color = COLOURS[w.colour()];
		double sag = sag(a, b, w.colour(), Surfaces.PART_Y);
		TextureAtlasSprite s = models.plain();
		double span = Math.hypot(b[0] - a[0], b[2] - a[2]);
		// Across the span, level: the second ribbon stands upright on the first.
		float ax = span < 1e-6 ? 1 : (float) ((b[2] - a[2]) / span);
		float az = span < 1e-6 ? 0 : (float) (-(b[0] - a[0]) / span);
		int n = 0;

		for (int i = 0; i < PIECES; i++) {
			float[] p = point(a, b, sag, i / (double) PIECES, origin);
			float[] q = point(a, b, sag, (i + 1) / (double) PIECES, origin);
			n += ribbon(out, s, p, q, ax, 0, az, color, light);
			n += ribbon(out, s, p, q, 0, 1, 0, BakedTpModel.shade(color, 0.75f), light);
		}

		return n;
	}

	/** How far a wire of a colour hangs down between two ends over a ground, in blocks. */
	static double sag(double[] a, double[] b, int colour, double ground) {
		double most = Math.max(0, (a[1] + b[1]) / 2 - ground - OVER - (2 - colour) * DEEPER / 2);
		return Math.min(Math.hypot(b[0] - a[0], b[2] - a[2]) * SAG + colour * DEEPER, most);
	}

	/** A place on a wire between two ends, from 0 to 1 along it, in the world. */
	static double[] point(double[] a, double[] b, double sag, double t) {
		return new double[] {a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t - 4 * t * (1 - t) * sag, a[2] + (b[2] - a[2]) * t};
	}

	private static float[] point(double[] a, double[] b, double sag, double t, Vec3 origin) {
		double[] at = point(a, b, sag, t);
		return new float[] {(float) (at[0] - origin.x), (float) (at[1] - origin.y), (float) (at[2] - origin.z)};
	}

	/** Both faces, as either may be seen. All lie on the middle: the shader widens them the way their normals say. */
	private static int ribbon(VertexConsumer out, TextureAtlasSprite s, float[] p, float[] q, float dx, float dy, float dz, int color, int light) {
		for (int side = 0; side < 2; side++) {
			for (int i = 0; i < 4; i++) {
				int k = side == 0 ? i : 3 - i;
				float[] v = k < 2 ? p : q;
				float to = k == 1 || k == 2 ? 1 : -1;
				out.addVertex(v[0], v[1], v[2], color, s.getU(0.5f), s.getV(0.5f), OverlayTexture.NO_OVERLAY, light, dx * to, dy * to, dz * to);
			}
		}

		return 8;
	}

	/** Where the wire meets an entity, in the world. The other end is at {@code tx, tz}. */
	private static double @Nullable [] end(int id, int side, int fx, int fz, int tx, int tz, ChunkData.Wire w, ThroughputClient.View view, Models models) {
		SimClient.Statics statics = view.statics().peek(view.surface(), fx >> 13, fz >> 13);

		if (statics == null) {
			return null;
		}

		ChunkData.Entity e = view.statics().peekAt(view.surface(), fx >> 8, fz >> 8);
		return e == null || e.id() != id ? new double[] {fx * Scale.FX, Surfaces.PART_Y + Scale.blocks(1), fz * Scale.FX}
				: meets(e, view.sim().entity(e.proto()), side, w.colour(), models, Surfaces.PART_Y, tx * Scale.FX, tz * Scale.FX);
	}

	/**
	 * Where a wire of a colour ({@code Layout.WIRE_*}) meets one of the ends of a machine that stands at the height {@code y},
	 * in the world. Its other end is somewhere about {@code tx, tz}.
	 */
	static double[] meets(ChunkData.Entity e, Protos.EntityProto p, int side, int colour, Models models, double y, double tx, double tz) {
		double x = e.x() * Scale.FX;
		double z = e.z() * Scale.FX;
		TpModel m = models.get(p).model;
		double[] at = meets(m, p.w(), p.h(), e.dir(), x, y, z, side, colour, tx, tz);

		if (at != null) {
			return at;
		}

		double aside = colour == Layout.WIRE_RED ? -ASIDE : colour == Layout.WIRE_GREEN ? ASIDE : 0;
		return new double[] {x + aside, y + Math.max(LOW, Volume.of(p).top(e)) - (colour == Layout.WIRE_GREEN ? UNDER : 0), z + aside};
	}

	/** The same for a model, or null if it names no such end. */
	static double @Nullable [] meets(TpModel m, int w, int h, int dir, double x, double y, double z, int side, int colour, double tx, double tz) {
		if (m.wire() == null) {
			return null;
		}

		double turn = (dir + m.turn()) * Math.PI / 8;
		double cos = Math.cos(turn);
		double sin = Math.sin(turn);
		double dx = tx - x;
		double dz = tz - z;
		float[] at = m.wire().at(side, colour, dx * cos + dz * sin, dz * cos - dx * sin);

		if (at == null) {
			return null;
		}

		double mx = at[0] / 16 - w / 2.0;
		double mz = at[2] / 16 - h / 2.0;
		return new double[] {x + Scale.blocks(mx * cos - mz * sin), y + Scale.blocks(at[1] / 16), z + Scale.blocks(mx * sin + mz * cos)};
	}
}
