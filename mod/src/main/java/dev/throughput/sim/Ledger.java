package dev.throughput.sim;

import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Deque;
import java.util.Iterator;
import java.util.List;

/**
 * Accounts for items on their way between players and the sim, so that none is
 * ever in two places or in none.
 *
 * <p>Items are taken from the player before the action that carries them is
 * pushed, and held here. The core then says what became of them:
 * <ul>
 * <li>a rejection names the action: everything held for it goes back;
 * <li>a part that did not fit comes back as an ordinary gift from the core;
 * <li>silence once the action's tick has run means it was all accepted.
 * </ul>
 * Nothing else gives a player items, in particular not a request to take some.
 *
 * <p>Players are the small ids that actions and events carry, so it makes no
 * difference where a player is connected from. Server thread only.
 */
public final class Ledger {
	/** Ids are the core's. */
	public record Stack(int item, int quality, int count) {
	}

	/** What the core still owes a player who is not here to take it. */
	public record Debt(int player, Stack stack) {
	}

	/** The players' own inventories. */
	public interface Purse {
		/**
		 * Hands over all of {@code stack}, to the cursor if asked and possible.
		 * False, having given nothing, if the player is not here.
		 */
		boolean give(int player, Stack stack, boolean toCursor);
	}

	private record Held(int player, int seq, long tick, Stack stack, boolean toCursor) {
	}

	/** A player waiting for something on the cursor; {@code item} -1 is anything. */
	private record Wish(int player, int item, long tick) {
	}

	private final Purse purse;
	private final Deque<Held> held = new ArrayDeque<>();
	private final Deque<Wish> wishes = new ArrayDeque<>();
	private final List<Debt> debts = new ArrayList<>();

	public Ledger(Purse purse) {
		this.purse = purse;
	}

	/**
	 * Notes that {@code stack} was taken from the player for an action.
	 *
	 * @param tick the core's clock, read after the action was pushed
	 */
	public void hold(int player, int seq, long tick, Stack stack, boolean toCursor) {
		if (stack.count > 0) {
			this.held.add(new Held(player, seq, tick, stack, toCursor));
		}
	}

	/** The next gift of this item belongs on the player's cursor. Never affects how much is given. */
	public void wish(int player, int item, long tick) {
		this.wishes.add(new Wish(player, item, tick));
	}

	/** The core gave a player items: taken, mined, or a part that did not fit. */
	public void onGive(int player, Stack stack) {
		boolean toCursor = false;

		for (Iterator<Wish> it = this.wishes.iterator(); it.hasNext() && !toCursor;) {
			Wish w = it.next();

			if (w.player == player && (w.item == -1 || w.item == stack.item)) {
				it.remove();
				toCursor = true;
			}
		}

		for (Iterator<Held> it = this.held.iterator(); it.hasNext() && !toCursor;) {
			Held h = it.next();
			toCursor = h.toCursor && h.player == player && h.stack.item == stack.item && h.stack.quality == stack.quality;
		}

		pay(player, stack, toCursor);
	}

	/** The core refused an action. True if it had carried items, now returned. */
	public boolean onRejected(int player, int seq) {
		for (Iterator<Held> it = this.held.iterator(); it.hasNext();) {
			Held h = it.next();

			if (h.player == player && h.seq == seq) {
				it.remove();
				pay(player, h.stack, h.toCursor);
				return true;
			}
		}

		return false;
	}

	/**
	 * Closes the books on every action that has surely run. Call after handling
	 * all events of the ticks before {@code now}.
	 */
	public void settle(long now) {
		// Pushed while tick t was running, an action may only run in t + 1.
		this.held.removeIf(h -> h.tick + 1 < now);
		this.wishes.removeIf(w -> w.tick + 1 < now);
	}

	/** The core failed: whatever it had not confirmed goes back. */
	public void refundAll() {
		List<Held> all = List.copyOf(this.held);
		this.held.clear();
		this.wishes.clear();
		all.forEach(h -> pay(h.player, h.stack, h.toCursor));
	}

	/** For a player who is leaving: it is paid when they come back. */
	public void owe(int player, Stack stack) {
		this.debts.add(new Debt(player, stack));
	}

	/** Pays a player who has come back. */
	public void joined(int player) {
		List<Debt> mine = this.debts.stream().filter(d -> d.player == player).toList();
		this.debts.removeAll(mine);
		mine.forEach(d -> pay(player, d.stack, false));
	}

	private void pay(int player, Stack stack, boolean toCursor) {
		if (!this.purse.give(player, stack, toCursor)) {
			this.debts.add(new Debt(player, stack));
		}
	}

	/** True when every action that carries items is accounted for. */
	public boolean settled() {
		return this.held.isEmpty();
	}

	public List<Debt> debts() {
		return List.copyOf(this.debts);
	}

	/** Debts saved by an earlier session. */
	public void restore(List<Debt> saved) {
		this.debts.addAll(saved);
	}
}
