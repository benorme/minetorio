package dev.throughput.client.render;

import dev.throughput.nat.Layout;
import dev.throughput.nat.SectionFrame;
import dev.throughput.world.Scale;
import it.unimi.dsi.fastutil.ints.Int2ObjectOpenHashMap;

/**
 * Creatures of many rings, as demolishers are. The core knows the head alone, so this client remembers where it saw the head go and lays
 * the rings along that. One that comes into view lies straight behind its head. While the head rests nothing is worked out.
 */
final class Rows {
	static final int RINGS = 40;
	/** Of all sizes, in parts of the biggest one's rings: how far each ring reaches along the row; it swells behind the neck and tapers. */
	private static final float[] OWN = new float[RINGS];
	/** What the rings of the biggest are drawn at, in tiles, and the tail to its model. The art's rule, in art/field/README.md. */
	private static final float DRAWN = 1.36f;
	private static final float TAIL = 0.8f;
	/** Legs of each ring are so much of a tile's walk behind those before it, so that a wave runs down the row. */
	private static final float WAVE = 0.12f;
	/** A place is kept each so many tiles. */
	private static final double STEP = 0.5;

	static {
		for (int i = 0; i < RINGS; i++) {
			OWN[i] = 0.66f + 0.82f * Math.min(1, (i + 2) / 6f) * (float) Math.pow(1 - i / (RINGS - 1.0), 0.8);
		}
	}

	/** Where a head has been: the newest first, going round in the arrays. */
	static final class Trail {
		private int life;
		private long tick = Long.MIN_VALUE;
		private double headX;
		private double headZ;
		private double travel;
		private final double[] x;
		private final double[] z;
		private int newest;

		Trail(int places) {
			this.x = new double[places];
			this.z = new double[places];
		}

		private void start(double x, double z, double turns) {
			double back = STEP * -Math.sin(turns * 2 * Math.PI);
			double down = STEP * Math.cos(turns * 2 * Math.PI);
			this.newest = 0;
			this.travel = 0;

			for (int i = 0; i < this.x.length; i++) {
				this.x[i] = x + back * i;
				this.z[i] = z + down * i;
			}
		}

		private void to(double x, double z) {
			double way = Math.hypot(x - this.x[this.newest], z - this.z[this.newest]);

			if (way >= STEP) {
				this.newest = (this.newest + this.x.length - 1) % this.x.length;
				this.x[this.newest] = x;
				this.z[this.newest] = z;
			}
		}
	}

	/** Light of a tile, or -1 if it is not to be seen yet. */
	interface Light {
		int at(int tileX, int tileZ);
	}

	private final Int2ObjectOpenHashMap<Trail> trails = new Int2ObjectOpenHashMap<>();
	/** The row being laid: each ring's place, and its tail's. */
	final double[] ringX = new double[RINGS + 1];
	final double[] ringZ = new double[RINGS + 1];

	int count() {
		return this.trails.size();
	}

	void clear() {
		this.trails.clear();
	}

	/** Follows a head, and says where its rings are now. */
	Trail follow(SectionFrame.Creature r, HerdMesh.Kind head, long now) {
		float size = head.ring.behind / DRAWN;
		Trail t = this.trails.computeIfAbsent(r.body(), k -> {
			double length = head.behind;

			for (float own : OWN) {
				length += own * size;
			}

			return new Trail((int) Math.ceil(length / STEP) + 3);
		});
		double x = r.x() / (double) Layout.FX;
		double z = r.z() / (double) Layout.FX;
		double moved = Math.hypot(x - t.headX, z - t.headZ);

		if (t.life != r.life() || now < t.tick || t.tick == Long.MIN_VALUE || moved > 2 + Math.min(now - t.tick, Herd.Walkers.MEMORY)) {
			t.start(x, z, r.facing() / 65536.0);
		} else {
			t.travel += moved;
			t.to(x, z);
		}

		t.life = r.life();
		t.tick = now;
		t.headX = x;
		t.headZ = z;
		lay(t, head.behind, size);
		return t;
	}

	private void lay(Trail t, double next, float size) {
		double x = t.headX;
		double z = t.headZ;
		double gone = 0;
		int ring = 0;

		for (int i = 0; i < t.x.length && ring <= RINGS; i++) {
			int k = (t.newest + i) % t.x.length;
			double dx = t.x[k] - x;
			double dz = t.z[k] - z;
			double way = Math.sqrt(dx * dx + dz * dz);

			while (ring <= RINGS && next <= gone + way) {
				double part = way == 0 ? 0 : (next - gone) / way;
				this.ringX[ring] = x + dx * part;
				this.ringZ[ring] = z + dz * part;
				next += ring < RINGS ? OWN[ring] * size : 0;
				ring++;
			}

			gone += way;
			x = t.x[k];
			z = t.z[k];
		}
	}

	/** Adds the rings and the tail that {@link #follow} found, counted from a place in tiles. */
	void add(Trail t, SectionFrame.Creature r, HerdMesh.Kind head, double fromX, double fromZ, Light light, Herd.Flock to) {
		float speed = (float) Math.hypot(r.vx(), r.vz());

		for (int i = 0; i <= RINGS; i++) {
			HerdMesh.Kind kind = i < RINGS ? head.ring : head.tail;
			double x = this.ringX[i];
			double z = this.ringZ[i];
			int bright = light.at((int) Math.floor(x), (int) Math.floor(z));

			if (bright == -1) {
				continue;
			}

			double dx = (i == 0 ? t.headX : this.ringX[i - 1]) - (i == RINGS ? x : this.ringX[i + 1]);
			double dz = (i == 0 ? t.headZ : this.ringZ[i - 1]) - (i == RINGS ? z : this.ringZ[i + 1]);
			double way = Math.max(1e-6, Math.hypot(dx, dz));
			float scale = i < RINGS ? OWN[i] / DRAWN : TAIL;
			double strides = kind.strides * (t.travel / scale - WAVE * i);
			to.add(kind, (float) Scale.blocks(x - fromX), 0, (float) Scale.blocks(z - fromZ), scale, (float) (Math.atan2(dx, -dz) / (2 * Math.PI)), 0,
					(float) (strides - Math.floor(strides)), speed / Layout.FX * kind.strides / scale, 0, 0, (int) Math.round(speed * dx / way), (int) Math.round(speed * dz / way), bright, -1);
		}
	}

	/** Forgets those not heard of for long. */
	void sweep(long now, int present) {
		if (this.trails.size() > present + 16) {
			this.trails.values().removeIf(t -> now - t.tick > 100L * Herd.Walkers.MEMORY || now < t.tick);
		}
	}
}
