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
import net.minecraft.world.phys.Vec3;

/** Wires between poles and between circuit parts: thin ribbons that sag a little. */
final class Wires {
	private static final int PIECES = 8;
	private static final float HALF = 0.03f * Scale.BLOCKS_PER_TILE;
	/** Sag in the middle, per block of span. */
	private static final double SAG = 0.045;

	private Wires() {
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
		float sx = span < 1e-6 ? HALF : (float) ((b[2] - a[2]) / span * HALF);
		float sz = span < 1e-6 ? 0 : (float) (-(b[0] - a[0]) / span * HALF);
		int n = 0;

		for (int i = 0; i < PIECES; i++) {
			float[] p = point(a, b, span, i / (double) PIECES, origin);
			float[] q = point(a, b, span, (i + 1) / (double) PIECES, origin);
			n += ribbon(out, s, p, q, sx, 0, sz, color, light);
			n += ribbon(out, s, p, q, 0, HALF, 0, DynamicRenderer.shade(color, 0.75f), light);
		}

		return n;
	}

	private static float[] point(double[] a, double[] b, double span, double t, Vec3 origin) {
		double y = a[1] + (b[1] - a[1]) * t - 4 * t * (1 - t) * span * SAG;
		return new float[] {(float) (a[0] + (b[0] - a[0]) * t - origin.x), (float) (y - origin.y), (float) (a[2] + (b[2] - a[2]) * t - origin.z)};
	}

	/** Both faces, as either may be seen. */
	private static int ribbon(VertexConsumer out, TextureAtlasSprite s, float[] p, float[] q, float dx, float dy, float dz, int color, int light) {
		float[][] c = {{p[0] - dx, p[1] - dy, p[2] - dz}, {p[0] + dx, p[1] + dy, p[2] + dz}, {q[0] + dx, q[1] + dy, q[2] + dz},
				{q[0] - dx, q[1] - dy, q[2] - dz}};

		for (int side = 0; side < 2; side++) {
			for (int k = 0; k < 4; k++) {
				float[] v = c[side == 0 ? k : 3 - k];
				out.addVertex(v[0], v[1], v[2], color, s.getU(0.5f), s.getV(0.5f), OverlayTexture.NO_OVERLAY, light, 0, 1, 0);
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
