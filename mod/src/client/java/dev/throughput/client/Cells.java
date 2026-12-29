package dev.throughput.client;

import it.unimi.dsi.fastutil.floats.FloatArrayList;
import org.jspecify.annotations.Nullable;

/** Tiles of a square that belong to something together, such as all that the poles round here supply, in as few pieces as can be. */
final class Cells {
	final int side;
	private final boolean[] in;

	Cells(int side) {
		this.side = side;
		this.in = new boolean[side * side];
	}

	/** Every tile that a square touches, by places in tiles from the corner. */
	void add(double x0, double z0, double x1, double z1) {
		for (int z = Math.max(0, (int) Math.floor(z0)); z < Math.min(this.side, (int) Math.ceil(z1)); z++) {
			for (int x = Math.max(0, (int) Math.floor(x0)); x < Math.min(this.side, (int) Math.ceil(x1)); x++) {
				this.in[z * this.side + x] = true;
			}
		}
	}

	/** The tiles that are in just those of {@code all} that {@code which} has a bit for, or null if there are none. */
	static @Nullable Cells just(Cells[] all, int which) {
		Cells out = null;

		for (int i = 0; i < all[0].in.length; i++) {
			int of = 0;

			for (int k = 0; k < all.length; k++) {
				of |= all[k].in[i] ? 1 << k : 0;
			}

			if (of == which) {
				out = out == null ? new Cells(all[0].side) : out;
				out.in[i] = true;
			}
		}

		return out;
	}

	boolean at(int x, int z) {
		return x >= 0 && z >= 0 && x < this.side && z < this.side && this.in[z * this.side + x];
	}

	/** The tiles as rectangles: x0, z0, x1, z1 each. */
	float[] sheets() {
		FloatArrayList out = new FloatArrayList();
		int[] open = new int[this.side];
		int[] until = new int[this.side];

		// A run of a row goes on in the next row if there is just the same one.
		for (int z = 0; z <= this.side; z++) {
			int[] nowOpen = new int[this.side];
			int[] nowUntil = new int[this.side];

			for (int x = 0; x < this.side; x++) {
				if (at(x, z)) {
					int from = x;

					while (at(x + 1, z)) {
						x++;
					}

					nowUntil[from] = x + 1;
					nowOpen[from] = until[from] == x + 1 ? open[from] : z;
				}
			}

			for (int x = 0; x < this.side; x++) {
				if (until[x] > 0 && nowUntil[x] != until[x]) {
					add(out, x, open[x], until[x], z);
				}
			}

			open = nowOpen;
			until = nowUntil;
		}

		return out.toFloatArray();
	}

	/** A line of a width along the inside of every edge, as rectangles like those of {@link #sheets}. */
	float[] edges(float width) {
		FloatArrayList out = new FloatArrayList();

		for (int side = -1; side <= 1; side += 2) {
			for (int z = 0; z < this.side; z++) {
				for (int x = 0; x < this.side; x++) {
					int from = x;

					while (at(x, z) && !at(x, z + side)) {
						x++;
					}

					if (x > from) {
						add(out, from, side < 0 ? z : z + 1 - width, x, side < 0 ? z + width : z + 1);
					}
				}
			}

			for (int x = 0; x < this.side; x++) {
				for (int z = 0; z < this.side; z++) {
					int from = z;

					while (at(x, z) && !at(x + side, z)) {
						z++;
					}

					if (z > from) {
						// Not over the corners, where the others lie already.
						float a = at(x, from - 1) ? from : from + width;
						float b = at(x, z) ? z : z - width;
						add(out, side < 0 ? x : x + 1 - width, a, side < 0 ? x + width : x + 1, b);
					}
				}
			}
		}

		return out.toFloatArray();
	}

	private static void add(FloatArrayList out, float x0, float z0, float x1, float z1) {
		if (x1 > x0 && z1 > z0) {
			out.add(x0);
			out.add(z0);
			out.add(x1);
			out.add(z1);
		}
	}
}
