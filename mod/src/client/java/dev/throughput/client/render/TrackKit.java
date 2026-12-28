package dev.throughput.client.render;

import dev.throughput.nat.ChunkData;
import dev.throughput.nat.Layout;
import dev.throughput.world.ModelBox;
import dev.throughput.world.TrackPath;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import net.minecraft.core.Direction;
import org.jspecify.annotations.Nullable;

/**
 * Lays track along its line: the straight's own rails, sleepers and ballast, cut
 * and put down again piece by piece. Rails and ballast run between points on the
 * line, across it as it heads there, so neighbours share corners; sleepers stand
 * square to it. Ramps are a model of their own. Lengths are in units of the
 * models, of which a straight has 32 and its texture as many rows.
 */
final class TrackKit {
	private static final int U = ModelBox.UNITS;
	/** Length of the straight, and of a sleeper's share of it. */
	private static final float LENGTH = 32;
	private static final float PITCH = 8;
	/** Two pieces put their ballast in one plane, which would flicker: each kind and way lies this much lower than the next. */
	private static final float LOWER = 1 / 16f;
	/** Where two pieces leave a joint the same way, the more bent one has no sleepers nearer than this to the other's line. */
	private static final double SHARED = 4.5;

	/** Parts of a straight, by how they are laid. The rows of the texture count from its south end. */
	private record Stock(List<BakedTpModel.BakedQuad> bed, List<BakedTpModel.BakedQuad> rails, List<BakedTpModel.BakedQuad> ends,
			List<List<BakedTpModel.BakedQuad>> sleepers) {
		/** {@code base} is how high the ground is under it. */
		static Stock of(BakedTpModel m, float base) {
			Stock out = new Stock(new ArrayList<>(), new ArrayList<>(), new ArrayList<>(), List.of(new ArrayList<>(), new ArrayList<>(), new ArrayList<>(), new ArrayList<>()));

			for (BakedTpModel.BakedQuad q : m.faces(0)) {
				if (q.face() == Direction.DOWN && base == 0) {
					// Lies on the ground.
					continue;
				}

				float[] lo = {Float.MAX_VALUE, Float.MAX_VALUE, Float.MAX_VALUE};
				float[] hi = {-Float.MAX_VALUE, -Float.MAX_VALUE, -Float.MAX_VALUE};
				float[] pos = q.pos().clone();

				for (int i = 0; i < 12; i++) {
					// From the middle of the track, and from the ground.
					pos[i] -= i % 3 == 0 ? U : i % 3 == 1 ? base : 0;
					lo[i % 3] = Math.min(lo[i % 3], pos[i]);
					hi[i % 3] = Math.max(hi[i % 3], pos[i]);
				}

				BakedTpModel.BakedQuad at = new BakedTpModel.BakedQuad(pos, q.uv(), q.face(), q.glow(), q.color(), null, q.light(), false);
				boolean sleeper = hi[1] > 1.1f && hi[1] < 2.6f && lo[1] > 0.4f && Math.max(-lo[0], hi[0]) < 12.6f;

				if (sleeper) {
					out.sleepers.get(Math.clamp((int) ((lo[2] + hi[2]) / 2 / PITCH), 0, 3)).add(at);
				} else if (q.face().getAxis() == Direction.Axis.Z) {
					out.ends.add(at);
				} else {
					(lo[1] > 2.4f && Math.max(-lo[0], hi[0]) < 9 ? out.rails : out.bed).add(at);
				}
			}

			return out;
		}
	}

	/** Rows of the texture along one run of a line, from one to the other; a rail's plate is to fall on its bends. */
	private record Rows(float from, float to) {
	}

	/** How a kind of piece is run: the rows of the bed and of the rails for each run. */
	private enum Kind {
		STRAIGHT(new Rows[][] {{new Rows(0, 32)}}, new Rows[][] {{new Rows(0, 32)}}),
		SLANT(new Rows[][] {{new Rows(0, 24)}, {new Rows(0, 24)}}, new Rows[][] {{new Rows(24, 32), new Rows(0, 16)}, {new Rows(16, 32), new Rows(0, 8)}}),
		HALF(new Rows[][] {{new Rows(0, 24)}, {new Rows(0, 24)}, {new Rows(0, 24)}},
				new Rows[][] {{new Rows(20, 32), new Rows(0, 12)}, {new Rows(4, 28)}, {new Rows(20, 32), new Rows(0, 12)}}),
		CURVE(new Rows[][] {{new Rows(0, 16)}, {new Rows(16, 32)}, {new Rows(0, 16)}, {new Rows(16, 32)}, {new Rows(0, 16)}},
				new Rows[][] {{new Rows(0, 16)}, {new Rows(16, 32)}, {new Rows(0, 16)}, {new Rows(16, 32)}, {new Rows(24, 32), new Rows(0, 8)}});

		final Rows[][] bed;
		final Rows[][] rails;

		Kind(Rows[][] bed, Rows[][] rails) {
			this.bed = bed;
			this.rails = rails;
		}

		static Kind of(ChunkData.Rail r) {
			int bend = (r.aDir() + 8 - r.bDir() & 15);
			return bend != 0 ? CURVE : (r.aDir() & 1) == 1 ? HALF : (r.aDir() & 3) == 2 ? SLANT : STRAIGHT;
		}
	}

	private final Models models;
	private final Map<Integer, List<BakedTpModel.BakedQuad>> tiles = new HashMap<>();
	private final int x0;
	private final int z0;
	private final Map<Long, List<ChunkData.Rail>> joints = new HashMap<>();
	private final Map<ChunkData.Rail, TrackPath> lines = new HashMap<>();
	private @Nullable Stock ground;
	private @Nullable Stock raised;

	private TrackKit(Models models, int x0, int z0) {
		this.models = models;
		this.x0 = x0;
		this.z0 = z0;
	}

	/** All track of one sim chunk, each face with the tile under its middle. */
	static Map<Integer, BakedTpModel.BakedQuad[]> tiles(Models models, ChunkData.Rail[] rails, int cx, int cz) {
		TrackKit kit = new TrackKit(models, cx * Layout.CHUNK, cz * Layout.CHUNK);

		for (ChunkData.Rail r : rails) {
			kit.lines.put(r, new TrackPath(r));
			kit.joints.computeIfAbsent(joint(r.ax(), r.az(), r.aHigh()), k -> new ArrayList<>()).add(r);
			kit.joints.computeIfAbsent(joint(r.bx(), r.bz(), r.bHigh()), k -> new ArrayList<>()).add(r);
		}

		for (ChunkData.Rail r : rails) {
			kit.lay(r);
		}

		Map<Integer, BakedTpModel.BakedQuad[]> out = new HashMap<>();
		kit.tiles.forEach((k, v) -> out.put(k, v.toArray(BakedTpModel.BakedQuad[]::new)));
		return out;
	}

	private static long joint(int x, int z, boolean high) {
		return (long) x << 32 | (z & 0x7FFFFFFFL) << 1 | (high ? 1 : 0);
	}

	private void lay(ChunkData.Rail r) {
		if (r.aHigh() != r.bHigh()) {
			ramp(r);
			return;
		}

		Stock stock = stock(r.aHigh());

		if (stock == null) {
			return;
		}

		TrackPath line = this.lines.get(r);
		Kind kind = Kind.of(r);
		double length = line.length() * U;
		float up = (float) (r.aHigh() ? TrackPath.RAISED * U : 0);
		// Which of the kinds, which way it heads, and which way it bends.
		int curve = kind == Kind.CURVE ? (r.aDir() & 3) == 2 || (r.bDir() & 3) == 2 ? 4 : 3 : kind.ordinal();
		float down = -LOWER * (curve + (r.aDir() >> 2) / 4f + (r.aDir() + 8 - r.bDir() & 15) % 3 / 16f);
		run(line, length, stock.bed, kind.bed, up + down);
		run(line, length, stock.rails, kind.rails, up);

		for (int end = 0; end < 2; end++) {
			boolean first = end == 0;
			List<ChunkData.Rail> met = this.joints.get(first ? joint(r.ax(), r.az(), r.aHigh()) : joint(r.bx(), r.bz(), r.bHigh()));

			if (met.size() == 1) {
				TrackPath.At at = line.at(first ? 0 : line.length());

				for (BakedTpModel.BakedQuad q : stock.ends) {
					// The straight's south face closes the first end.
					if (q.face() == (first ? Direction.SOUTH : Direction.NORTH)) {
						put(q, at, first ? LENGTH : 0, up);
					}
				}
			}
		}

		int n = (int) Math.round(length / PITCH);

		for (int i = 0; i < n; i++) {
			double s = (i + 0.5) * length / n;

			if (!carried(r, line, s / U, s * 2 < length)) {
				TrackPath.At at = line.at(s / U);
				int k = 3 - i % 4;
				stock.sleepers.get(k).forEach(q -> put(q, at, (k + 0.5f) * PITCH, up + down));
			}
		}
	}

	private @Nullable Stock stock(boolean high) {
		if (high ? this.raised == null : this.ground == null) {
			BakedTpModel m = this.models.named(high ? "elevated-straight-rail" : "straight-rail", 2, 2);
			Stock made = m == null ? null : Stock.of(m, (float) (high ? TrackPath.RAISED * U : 0));

			if (high) {
				this.raised = made;
			} else {
				this.ground = made;
			}
		}

		return high ? this.raised : this.ground;
	}

	/** Whether the sleepers of another piece, which leaves the nearer joint the same way but straighter, are there already. */
	private boolean carried(ChunkData.Rail r, TrackPath line, double s, boolean first) {
		int x = first ? r.ax() : r.bx();
		int z = first ? r.az() : r.bz();
		int dir = first ? r.aDir() : r.bDir();
		double from = first ? s : line.length() - s;

		for (ChunkData.Rail o : this.joints.get(joint(x, z, r.aHigh()))) {
			boolean start = o.ax() == x && o.az() == z;

			if (o == r || (start ? o.aDir() : o.bDir()) != dir || o.aHigh() != o.bHigh() || before(r, o)) {
				continue;
			}

			TrackPath other = this.lines.get(o);

			if (from < other.length()) {
				TrackPath.At a = line.at(s);
				TrackPath.At b = other.at(start ? from : other.length() - from);

				if (Math.hypot(a.x() - b.x(), a.z() - b.z()) * U < SHARED) {
					return true;
				}
			}
		}

		return false;
	}

	/** Which of two keeps its sleepers: the straighter, else the one built first. */
	private static boolean before(ChunkData.Rail a, ChunkData.Rail b) {
		int bend = Integer.compare(Kind.of(a).ordinal() / 3, Kind.of(b).ordinal() / 3);
		return bend != 0 ? bend < 0 : a.entity() < b.entity();
	}

	/** The model of a ramp, which climbs north, on the tiles between its ends. */
	private void ramp(ChunkData.Rail r) {
		BakedTpModel m = this.models.named("rail-ramp", 4, 16);

		if (m == null) {
			return;
		}

		int dir = r.aHigh() ? r.aDir() : r.bDir();
		boolean lies = (dir & 7) == 4;
		int w = lies ? 16 : 4;
		int h = lies ? 4 : 16;
		int nx = (int) Math.round((r.ax() + r.bx()) / 2.0 / Layout.FX - w / 2.0);
		int nz = (int) Math.round((r.az() + r.bz()) / 2.0 / Layout.FX - h / 2.0);

		for (int z = 0; z < h; z++) {
			for (int x = 0; x < w; x++) {
				List<BakedTpModel.BakedQuad> to = tile(nx + x - this.x0, nz + z - this.z0);

				if (to != null) {
					to.addAll(Arrays.asList(m.cell(0, dir, x, z)));
				}
			}
		}
	}

	private @Nullable List<BakedTpModel.BakedQuad> tile(int x, int z) {
		// The neighbour lists the piece too and draws its own share.
		return x < 0 || z < 0 || x >= Layout.CHUNK || z >= Layout.CHUNK ? null : this.tiles.computeIfAbsent(z * Layout.CHUNK + x, k -> new ArrayList<>());
	}

	/** Lays what runs along the line, between as many points on it as there are runs. */
	private void run(TrackPath line, double length, List<BakedTpModel.BakedQuad> quads, Rows[][] runs, float up) {
		for (int k = 0; k < runs.length; k++) {
			TrackPath.At from = line.at(length * k / runs.length / U);
			TrackPath.At to = line.at(length * (k + 1) / runs.length / U);
			float all = 0;

			for (Rows w : runs[k]) {
				all += w.to - w.from;
			}

			float done = 0;

			for (Rows w : runs[k]) {
				for (BakedTpModel.BakedQuad q : quads) {
					stretch(q, w, done, all, from, to, up);
				}

				done += w.to - w.from;
			}
		}
	}

	/** The part of a quad in some rows, moved onto a run of the line. */
	private void stretch(BakedTpModel.BakedQuad q, Rows rows, float done, float all, TrackPath.At from, TrackPath.At to, float up) {
		float a = Float.MAX_VALUE;
		float b = -Float.MAX_VALUE;

		for (int i = 2; i < 12; i += 3) {
			a = Math.min(a, LENGTH - q.pos()[i]);
			b = Math.max(b, LENGTH - q.pos()[i]);
		}

		float lo = Math.max(a, rows.from);
		float hi = Math.min(b, rows.to);

		if (hi - lo < 1e-3f) {
			return;
		}

		float[] pos = new float[12];
		float[] uv = new float[8];
		float[] light = q.light() == null ? null : new float[4];

		for (int i = 0; i < 4; i++) {
			boolean near = LENGTH - q.pos()[i * 3 + 2] - a < b - LENGTH + q.pos()[i * 3 + 2];
			// The corner at the other end of the same edge.
			int o = i;

			for (int k = 1; k < 4; k += 2) {
				int c = i + k & 3;

				if (Math.abs(q.pos()[c * 3 + 2] - q.pos()[i * 3 + 2]) > (b - a) / 2) {
					o = c;
				}
			}

			float row = near ? lo : hi;
			float t = near ? (lo - a) / (b - a) : (b - hi) / (b - a);
			float x = q.pos()[i * 3] + (q.pos()[o * 3] - q.pos()[i * 3]) * t;
			float s = (row - rows.from + done) / all;
			double fx = from.x() * U + x * Math.cos(from.angle());
			double fz = from.z() * U + x * Math.sin(from.angle());
			double tx = to.x() * U + x * Math.cos(to.angle());
			double tz = to.z() * U + x * Math.sin(to.angle());
			pos[i * 3] = (float) (fx + (tx - fx) * s - this.x0 * U);
			pos[i * 3 + 1] = q.pos()[i * 3 + 1] + (q.pos()[o * 3 + 1] - q.pos()[i * 3 + 1]) * t + up;
			pos[i * 3 + 2] = (float) (fz + (tz - fz) * s - this.z0 * U);
			uv[i * 2] = q.uv()[i * 2] + (q.uv()[o * 2] - q.uv()[i * 2]) * t;
			uv[i * 2 + 1] = q.uv()[i * 2 + 1] + (q.uv()[o * 2 + 1] - q.uv()[i * 2 + 1]) * t;

			if (light != null) {
				light[i] = q.light()[i] + (q.light()[o] - q.light()[i]) * t;
			}
		}

		add(new BakedTpModel.BakedQuad(pos, uv, turned(q.face(), from.angle()), q.glow(), q.color(), null, light, false));
	}

	/** A quad put down as it is, the row {@code z} of the straight at a point of the line. */
	private void put(BakedTpModel.BakedQuad q, TrackPath.At at, float z, float up) {
		float[] pos = new float[12];
		double sin = Math.sin(at.angle());
		double cos = Math.cos(at.angle());

		for (int i = 0; i < 12; i += 3) {
			double x = q.pos()[i];
			double along = q.pos()[i + 2] - z;
			pos[i] = (float) ((at.x() - this.x0) * U + x * cos - along * sin);
			pos[i + 1] = q.pos()[i + 1] + up;
			pos[i + 2] = (float) ((at.z() - this.z0) * U + x * sin + along * cos);
		}

		add(new BakedTpModel.BakedQuad(pos, q.uv(), turned(q.face(), at.angle()), q.glow(), q.color(), null, q.light(), false));
	}

	/** The direction a face that has been turned is nearest to: what its shade goes by. */
	private static Direction turned(Direction face, double angle) {
		int turns = Math.floorMod(Math.round(angle / (Math.PI / 2)), 4);

		for (int t = 0; face.getAxis().isHorizontal() && t < turns; t++) {
			face = face.getClockWise();
		}

		return face;
	}

	/** Gives a quad to the tile its middle is over. */
	private void add(BakedTpModel.BakedQuad q) {
		float mx = 0;
		float mz = 0;

		for (int i = 0; i < 12; i += 3) {
			mx += q.pos()[i] / 4 / U;
			mz += q.pos()[i + 2] / 4 / U;
		}

		int x = (int) Math.floor(mx);
		int z = (int) Math.floor(mz);
		List<BakedTpModel.BakedQuad> to = tile(x, z);

		if (to != null) {
			float[] pos = q.pos();

			for (int i = 0; i < 12; i++) {
				pos[i] = (pos[i] - (i % 3 == 0 ? x * U : i % 3 == 2 ? z * U : 0)) * BakedTpModel.BLOCK;
			}

			to.add(q);
		}
	}
}
