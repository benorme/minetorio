package dev.throughput.client.render;

import com.mojang.blaze3d.vertex.VertexConsumer;
import dev.throughput.client.SimClient;
import dev.throughput.client.ThroughputClient;
import dev.throughput.nat.ChunkData;
import dev.throughput.nat.Layout;
import dev.throughput.nat.Protos;
import dev.throughput.world.Scale;
import dev.throughput.world.Surfaces;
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
		double[] a = end(w.a(), w.ax(), w.az(), w, view, models);
		double[] b = end(w.b(), w.bx(), w.bz(), w, view, models);

		if (a == null || b == null) {
			return -1;
		}

		int color = switch (w.colour()) {
		case Layout.WIRE_RED -> 0xFF7E2A22;
		case Layout.WIRE_GREEN -> 0xFF46743A;
		default -> 0xFF5C4030;
		};
		TextureAtlasSprite s = models.plain();
		double span = Math.hypot(b[0] - a[0], b[2] - a[2]);
		// Across the span, level: the second ribbon stands upright on the first.
		float ax = span < 1e-6 ? 1 : (float) ((b[2] - a[2]) / span);
		float az = span < 1e-6 ? 0 : (float) (-(b[0] - a[0]) / span);
		int n = 0;

		for (int i = 0; i < PIECES; i++) {
			float[] p = point(a, b, span, i / (double) PIECES, origin);
			float[] q = point(a, b, span, (i + 1) / (double) PIECES, origin);
			n += ribbon(out, s, p, q, ax, 0, az, color, light);
			n += ribbon(out, s, p, q, 0, 1, 0, BakedTpModel.shade(color, 0.75f), light);
		}

		return n;
	}

	private static float[] point(double[] a, double[] b, double span, double t, Vec3 origin) {
		double y = a[1] + (b[1] - a[1]) * t - 4 * t * (1 - t) * span * SAG;
		return new float[] {(float) (a[0] + (b[0] - a[0]) * t - origin.x), (float) (y - origin.y), (float) (a[2] + (b[2] - a[2]) * t - origin.z)};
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

	/** Where the wire meets an entity, in the world. */
	private static double[] end(int id, int fx, int fz, ChunkData.Wire w, ThroughputClient.View view, Models models) {
		SimClient.Statics statics = view.statics().peek(view.surface(), fx >> 13, fz >> 13);

		if (statics == null) {
			return null;
		}

		ChunkData.Entity e = view.statics().peekAt(view.surface(), fx >> 8, fz >> 8);
		double x = fx * Scale.FX;
		double z = fz * Scale.FX;

		if (e == null || e.id() != id) {
			return new double[] {x, above(1), z};
		}

		Protos.EntityProto p = view.sim().entity(e.proto());
		float[] at = models.get(p).model.wire();

		if (at == null) {
			return new double[] {x, above(0.9), z};
		}

		double turn = e.dir() * Math.PI / 8;
		double mx = at[0] / 16 - p.w() / 2.0;
		double mz = at[2] / 16 - p.h() / 2.0;
		return new double[] {x + Scale.blocks(mx * Math.cos(turn) - mz * Math.sin(turn)), above(at[1] / 16),
				z + Scale.blocks(mx * Math.sin(turn) + mz * Math.cos(turn))};
	}

	/** Tiles above the ground. */
	private static double above(double up) {
		return Surfaces.PART_Y + Scale.blocks(up);
	}
}
