package dev.throughput.client.render;

import java.util.function.IntPredicate;

/**
 * Which of the game's chunks under a sim chunk have come: built, so that nothing
 * hangs in the air before, and lit, which can be some frames later. Until all are
 * here it is worth asking every frame; after that only now and then.
 */
final class Arrival {
	/** What the game has of the cell with that number. */
	interface Game {
		boolean there(int cell);

		boolean built(int cell);

		boolean lit(int cell);
	}

	private final int all;
	private int built;
	private int lit;
	private int fresh;
	private boolean spans;

	Arrival(int count) {
		this.all = (1 << count) - 1;
	}

	boolean built(int cell) {
		return (this.built >> cell & 1) != 0;
	}

	/** The cells that are built, one bit each. */
	int cells() {
		return this.built;
	}

	boolean anyBuilt() {
		return this.built != 0;
	}

	boolean allBuilt() {
		return this.built == this.all;
	}

	/**
	 * Whether that may be shown which reaches from one cell to another, as wires do. The game builds
	 * only what is in view, so cells that are not cannot be waited for. Once shown, it stays until a cell goes.
	 */
	boolean spans(IntPredicate inView) {
		for (int i = 0; !this.spans && 1 << i <= this.all; i++) {
			if (!built(i) && inView.test(i)) {
				return false;
			}
		}

		this.spans = true;
		return true;
	}

	/** Nothing is missing, not even light. */
	boolean complete() {
		return (this.built & this.lit) == this.all;
	}

	/** The cells whose light came since this was last called, one bit each. */
	int fresh() {
		int out = this.fresh;
		this.fresh = 0;
		return out;
	}

	/** Asks for what is missing, and whether the rest is still there. True if others are built than before. */
	boolean ask(Game game) {
		int b = 0;
		int l = 0;

		for (int i = 0; 1 << i <= this.all; i++) {
			if (game.there(i) && (built(i) || game.built(i))) {
				b |= 1 << i;
				l |= (this.lit >> i & 1) != 0 || game.lit(i) ? 1 << i : 0;
			}
		}

		// Light that went with its chunk needs no reading: nothing is drawn there.
		int came = l & ~this.lit;
		boolean changed = b != this.built;
		this.fresh |= came;
		this.spans &= (this.built & ~b) == 0;
		this.built = b;
		this.lit = l;
		return changed;
	}
}
