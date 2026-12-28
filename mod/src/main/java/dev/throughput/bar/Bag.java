package dev.throughput.bar;

import java.util.Collections;
import java.util.List;
import org.jspecify.annotations.Nullable;

/**
 * Where things lie in a bag whose first nine places are the toolbar. Things only ever change places, two at a time, so
 * whatever is asked for, none is lost and none doubled. Knows nothing of the game.
 */
final class Bag {
	static final int WIDE = 9;
	/** How well a thing is what is wished for: not at all, as good as it, or the very same. */
	static final int NO = 0;
	static final int LIKE = 1;
	static final int SAME = 2;

	private Bag() {
	}

	/** What a slot is for. */
	interface Wish<T> {
		int fit(T thing);
	}

	private static <T> int fit(List<T> bag, List<@Nullable Wish<T>> wishes, int slot) {
		Wish<T> w = slot < WIDE ? wishes.get(slot) : null;
		return w == null ? NO : w.fit(bag.get(slot));
	}

	/**
	 * Lays the bag out for a row: into each of its first nine places what is wished for there, and what nobody wishes for
	 * behind them, as far as there is room. Things only ever change places, two at a time.
	 *
	 * @return the slots that hold what is not of the row, as bits
	 */
	static <T> int lay(List<T> bag, Wish<T> empty, List<@Nullable Wish<T>> wishes) {
		for (int least = SAME; least > NO; least--) {
			for (int s = 0; s < WIDE; s++) {
				if (wishes.get(s) != null && fit(bag, wishes, s) < least) {
					int from = find(bag, wishes, wishes.get(s), 0, least);

					if (from >= 0) {
						Collections.swap(bag, s, from);
					}
				}
			}
		}

		for (int s = 0; s < WIDE; s++) {
			if (empty.fit(bag.get(s)) == NO && fit(bag, wishes, s) == NO) {
				away(bag, empty, wishes, s);
			}
		}

		int stuck = 0;

		for (int s = 0; s < WIDE; s++) {
			stuck |= empty.fit(bag.get(s)) == NO && fit(bag, wishes, s) == NO ? 1 << s : 0;
		}

		return stuck;
	}

	/** Where there is one that fits so well: behind the bar first, then in slots of it that are not for it; -1 for nowhere. */
	private static <T> int find(List<T> bag, List<@Nullable Wish<T>> wishes, Wish<T> wish, int from, int least) {
		for (int k = 0; k < bag.size(); k++) {
			int i = (k + WIDE) % bag.size();

			if (i >= from && wish.fit(bag.get(i)) >= least && fit(bag, wishes, i) < least) {
				return i;
			}
		}

		return -1;
	}

	/** Behind the bar, or else into a slot of it that is for nothing, or else it stays. */
	static <T> void away(List<T> bag, Wish<T> empty, List<@Nullable Wish<T>> wishes, int slot) {
		for (int i = WIDE; i < bag.size(); i++) {
			if (empty.fit(bag.get(i)) != NO) {
				Collections.swap(bag, slot, i);
				return;
			}
		}

		for (int i = 0; i < WIDE && wishes.get(slot) != null; i++) {
			if (empty.fit(bag.get(i)) != NO && wishes.get(i) == null) {
				Collections.swap(bag, slot, i);
				return;
			}
		}
	}

	/**
	 * Gives slots that wait for something what there is of it behind the bar. One that holds something else gets it in exchange,
	 * unless that is what the player has in hand.
	 */
	static <T> void fill(List<T> bag, Wish<T> empty, List<@Nullable Wish<T>> wishes, int hand) {
		for (int s = 0; s < WIDE; s++) {
			if (wishes.get(s) != null && fit(bag, wishes, s) == NO && (s != hand || empty.fit(bag.get(s)) != NO)) {
				bring(bag, wishes, s, WIDE);
			}
		}
	}

	/** Into a slot what it is for, from place {@code from} of the bag on. False if there is none. */
	static <T> boolean bring(List<T> bag, List<@Nullable Wish<T>> wishes, int slot, int from) {
		for (int least = SAME; least > NO; least--) {
			int there = find(bag, wishes, wishes.get(slot), from, least);

			if (there >= 0) {
				Collections.swap(bag, slot, there);
				return true;
			}
		}

		return false;
	}

	/** The same for the slot that has just been taken in hand: from anywhere, even from another slot for the same thing. */
	static <T> void fetch(List<T> bag, List<@Nullable Wish<T>> wishes, int slot) {
		if (!bring(bag, wishes, slot, 0)) {
			for (int i = 0; i < WIDE; i++) {
				if (i != slot && wishes.get(slot).fit(bag.get(i)) != NO) {
					Collections.swap(bag, slot, i);
					return;
				}
			}
		}
	}
}
