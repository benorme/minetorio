package dev.throughput.client;

import java.util.ArrayList;
import java.util.List;

/**
 * What a held button lays: pieces edge to edge from the first one on, over every
 * place the crosshair has passed since, however quickly. Lengths are in tiles,
 * middles of pieces in 1/256 of one. Knows nothing of the game.
 */
final class Stroke {
	/** Which ways the pieces go on: walls to all sides, belts along their line only. */
	enum Ways {
		ALL, X, Z
	}

	/** A jump further than this many pieces is no stroke of the hand; what lies between is left out. */
	static final int MOST = 64;
	private static final int FX = 256;

	private final int x;
	private final int z;
	private final int w;
	private final int d;
	private final Ways ways;
	/** The place the crosshair was over last, counted in pieces from the first one. */
	private int aimI;
	private int aimJ;
	/** The last piece. */
	private int i;
	private int j;

	/**
	 * {@code x, z} is the middle of the first piece and {@code w, d} its size. The crosshair may
	 * be elsewhere, as on the machine the piece was put against; nothing follows until it moves on.
	 */
	Stroke(int x, int z, int w, int d, Ways ways, double aimX, double aimZ) {
		this.x = x;
		this.z = z;
		this.w = w;
		this.d = d;
		this.ways = ways;
		this.aimI = piece(aimX, x, w);
		this.aimJ = piece(aimZ, z, d);
	}

	/** Which piece in a row covers a place. */
	private static int piece(double at, int middle, int size) {
		return (int) Math.floor((at * FX - middle) / (size * FX) + 0.5);
	}

	/** The middles of the pieces to lay now that the crosshair is here, in order. */
	List<int[]> to(double aimX, double aimZ) {
		int toI = piece(aimX, this.x, this.w);
		int toJ = piece(aimZ, this.z, this.d);

		if (toI == this.aimI && toJ == this.aimJ) {
			return List.of();
		}

		this.aimI = toI;
		this.aimJ = toJ;
		toI = this.ways == Ways.Z ? this.i : toI;
		toJ = this.ways == Ways.X ? this.j : toJ;
		int across = Math.abs(toI - this.i);
		int along = Math.abs(toJ - this.j);
		List<int[]> out = new ArrayList<>();

		if (across + along > MOST) {
			this.i = toI;
			this.j = toJ;
			out.add(last());
			return out;
		}

		// From edge to edge, never over a corner, so that a wall has no gaps.
		for (int a = 0, b = 0; a + b < across + along; ) {
			if ((2 * a + 1) * along < (2 * b + 1) * across) {
				this.i += Integer.signum(toI - this.i);
				a++;
			} else {
				this.j += Integer.signum(toJ - this.j);
				b++;
			}

			out.add(last());
		}

		return out;
	}

	private int[] last() {
		return new int[] {this.x + this.i * this.w * FX, this.z + this.j * this.d * FX};
	}
}
