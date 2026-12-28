package dev.throughput.world;

import dev.throughput.nat.ChunkData;
import dev.throughput.nat.Layout;
import dev.throughput.nat.Protos;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import org.joml.Matrix4f;
import org.joml.Vector3f;

/**
 * Which blocks above its footprint a machine fills, so that it is as solid and
 * as easy to point at as it looks. Taken from the boxes of its model; parts that
 * swing out, such as arms, do not count.
 */
public final class Volume {
	/** Blocks above the ground that parts may stand in. */
	public static final int LEVELS = 10;
	private static final Map<Protos.EntityProto, Volume> CACHE = new ConcurrentHashMap<>();

	private final int w;
	private final int h;
	/** Per tile facing north, row by row: how far up each level is filled, 0 to 4 quarters, 4 bits a level. */
	private final long[] fill;

	Volume(int w, int h) {
		this.w = w;
		this.h = h;
		this.fill = new long[w * h];
	}

	public static Volume of(Protos.EntityProto p) {
		return CACHE.computeIfAbsent(p, Volume::make);
	}

	private static Volume make(Protos.EntityProto p) {
		Volume v = new Volume(p.w(), p.h());
		ModelInfo m = ModelInfo.of(p.name());
		boolean flat = p.is(Layout.PF_BELT) && p.variant() == Layout.BELT_PLAIN || p.name().contains("rail") && m == null;

		if (m != null && !flat) {
			for (ModelBox b : m.boxes()) {
				// As the client fits models: about the centre, on the ground.
				ModelBox fit = b.fitted(m.scale(), (p.w() - m.w() * m.scale()) * ModelBox.UNITS / 2, (p.h() - m.h() * m.scale()) * ModelBox.UNITS / 2);
				v.add(fit);
			}
		}

		for (int i = 0; i < v.fill.length; i++) {
			if (m == null && !flat) {
				for (int y = 0; y < Math.min(LEVELS, p.height()); y++) {
					v.fill[i] |= 4L << y * 4;
				}
			}

			// Every tile of the footprint answers to the machine, even where it is open.
			v.fill[i] = (v.fill[i] & 15) == 0 ? v.fill[i] | 1 : v.fill[i];
		}

		return v;
	}

	/** A turned box counts slice by slice, so that a brace does not fill the whole block around it. */
	void add(ModelBox b) {
		float[] all = b.bounds();

		if (b.turn() == null) {
			add(all[0], all[1], all[2], all[3], all[4], all[5]);
			return;
		}

		Matrix4f back = new Matrix4f(b.turn()).invert();
		Vector3f p = new Vector3f();
		int tile = ModelBox.UNITS;

		for (int y = Math.max(0, (int) Math.floor(all[1] / 4)); y * 4 < all[4]; y++) {
			for (int tz = Math.max(0, (int) Math.floor(all[2] / tile)); tz < this.h && tz * tile < all[5]; tz++) {
				for (int tx = Math.max(0, (int) Math.floor(all[0] / tile)); tx < this.w && tx * tile < all[3]; tx++) {
					float[] in = {Float.MAX_VALUE, Float.MAX_VALUE, -Float.MAX_VALUE, -Float.MAX_VALUE};

					for (int i = 0; i < 4 * tile * tile; i++) {
						int x = tx * tile + i % tile;
						int z = tz * tile + i / tile % tile;

						if (b.holds(back.transformPosition(x + 0.5f, y * 4 + i / (tile * tile) + 0.5f, z + 0.5f, p), 0.5f)) {
							in[0] = Math.min(in[0], x);
							in[1] = Math.min(in[1], z);
							in[2] = Math.max(in[2], x + 1);
							in[3] = Math.max(in[3], z + 1);
						}
					}

					if (in[0] < in[2]) {
						add(in[0], y * 4, in[1], in[2], y * 4 + 4, in[3]);
					}
				}
			}
		}
	}

	private void add(float x0, float y0, float z0, float x1, float y1, float z1) {
		for (int z = Math.max(0, (int) Math.floor(z0 / 16)); z < this.h && z * 16 < z1; z++) {
			for (int x = Math.max(0, (int) Math.floor(x0 / 16)); x < this.w && x * 16 < x1; x++) {
				// A box that only grazes a tile does not fill it.
				if (Math.min(x1, x * 16 + 16) - Math.max(x0, x * 16) < 3 && Math.min(z1, z * 16 + 16) - Math.max(z0, z * 16) < 3) {
					continue;
				}

				for (int y = Math.max(0, (int) Math.floor(y0 / 16)); y < LEVELS && y * 16 < y1; y++) {
					int quarters = Math.clamp((int) Math.ceil((y1 - y * 16) / 4), 1, 4);
					int at = z * this.w + x;
					int old = (int) (this.fill[at] >> y * 4 & 15);

					if (quarters > old) {
						this.fill[at] += (long) (quarters - old) << y * 4;
					}
				}
			}
		}
	}

	/** Four bits a level for one tile of the footprint facing north. */
	long at(int x, int z) {
		return this.fill[z * this.w + x];
	}

	/** Four bits a level for one world tile under {@code e}, lowest first. */
	public long column(ChunkData.Entity e, Protos.EntityProto p, int x, int z) {
		int cx = x - e.minX(p);
		int cz = z - e.minZ(p);

		// Between the main directions the footprint is that of north.
		if ((e.dir() & 3) == 0) {
			int mx = cx;
			int mz = cz;

			switch (e.turns()) {
			case 1 -> {
				mx = cz;
				mz = this.h - 1 - cx;
			}
			case 2 -> {
				mx = this.w - 1 - cx;
				mz = this.h - 1 - cz;
			}
			case 3 -> {
				mx = this.w - 1 - cz;
				mz = cx;
			}
			default -> {
			}
			}

			cx = mx;
			cz = mz;
		}

		return cx < 0 || cz < 0 || cx >= this.w || cz >= this.h ? 1 : this.fill[cz * this.w + cx];
	}
}
