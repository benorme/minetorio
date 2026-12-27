package dev.throughput.sim;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import dev.throughput.sim.Ledger.Debt;
import dev.throughput.sim.Ledger.Stack;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Random;
import java.util.Set;
import org.junit.jupiter.api.Test;

class LedgerTest {
	private static final int ANN = 0;
	private static final int BEN = 1;
	private static final int BOLT = 7;
	private static final int CLAY = 8;

	private final Set<Integer> away = new HashSet<>();
	private final Map<Integer, Integer> bags = new HashMap<>();
	private final List<Stack> cursor = new ArrayList<>();
	private final Ledger ledger = new Ledger((player, stack, toCursor) -> {
		if (this.away.contains(player)) {
			return false;
		}

		this.bags.merge(player, stack.count(), Integer::sum);

		if (toCursor) {
			this.cursor.add(stack);
		}

		return true;
	});

	private int bag(int player) {
		return this.bags.getOrDefault(player, 0);
	}

	private void put(int player, int seq, long tick, int count) {
		this.bags.merge(player, -count, Integer::sum);
		this.ledger.hold(player, seq, tick, new Stack(BOLT, 0, count), false);
	}

	@Test
	void rejectedReturnsEverythingOnce() {
		put(ANN, 1, 10, 40);
		assertEquals(-40, bag(ANN));
		assertTrue(this.ledger.onRejected(ANN, 1));
		assertEquals(0, bag(ANN));
		assertFalse(this.ledger.onRejected(ANN, 1), "a second refund would duplicate");
		this.ledger.settle(100);
		this.ledger.refundAll();
		assertEquals(0, bag(ANN));
	}

	@Test
	void acceptedReturnsNothing() {
		put(ANN, 1, 10, 40);
		this.ledger.settle(12);
		assertTrue(this.ledger.settled());
		assertFalse(this.ledger.onRejected(ANN, 1));
		this.ledger.refundAll();
		assertEquals(-40, bag(ANN));
	}

	@Test
	void partlyAcceptedReturnsOnlyWhatDidNotFit() {
		put(ANN, 1, 10, 40);
		this.ledger.onGive(ANN, new Stack(BOLT, 0, 15));
		this.ledger.settle(12);
		this.ledger.refundAll();
		assertEquals(-25, bag(ANN));
	}

	@Test
	void waitsForTheTickThatMayStillRunIt() {
		// Pushed while tick 10 was running, so it may run in tick 11.
		put(ANN, 1, 10, 5);
		this.ledger.settle(11);
		assertFalse(this.ledger.settled());
		assertTrue(this.ledger.onRejected(ANN, 1));
		assertEquals(0, bag(ANN));
	}

	@Test
	void playersAreKeptApart() {
		put(ANN, 1, 10, 3);
		put(BEN, 1, 10, 4);
		this.ledger.onRejected(BEN, 1);
		assertEquals(-3, bag(ANN));
		assertEquals(0, bag(BEN));
	}

	@Test
	void takingGivesNothingBeforeTheEvent() {
		this.ledger.wish(ANN, BOLT, 10);
		assertEquals(0, bag(ANN));
		this.ledger.onGive(ANN, new Stack(CLAY, 0, 1));
		this.ledger.onGive(ANN, new Stack(BOLT, 0, 9));
		this.ledger.onGive(ANN, new Stack(BOLT, 0, 2));
		assertEquals(12, bag(ANN));
		assertEquals(List.of(new Stack(BOLT, 0, 9)), this.cursor, "one wish, one stack on the cursor");
	}

	@Test
	void anUnmetWishExpires() {
		this.ledger.wish(ANN, -1, 10);
		this.ledger.settle(12);
		this.ledger.onGive(ANN, new Stack(BOLT, 0, 1));
		assertTrue(this.cursor.isEmpty());
	}

	@Test
	void whoIsAwayIsPaidOnReturn() {
		put(ANN, 1, 10, 6);
		this.away.add(ANN);
		this.ledger.onRejected(ANN, 1);
		this.ledger.onGive(ANN, new Stack(CLAY, 1, 2));
		List<Debt> saved = this.ledger.debts();
		assertEquals(2, saved.size());
		this.ledger.joined(ANN);
		assertEquals(2, this.ledger.debts().size(), "still away");
		this.away.clear();
		this.ledger.joined(ANN);
		this.ledger.joined(ANN);
		assertEquals(2, bag(ANN));
		assertTrue(this.ledger.debts().isEmpty());
	}

	@Test
	void aFailedCoreReturnsWhatItNeverConfirmed() {
		put(ANN, 1, 10, 6);
		put(ANN, 2, 14, 5);
		this.ledger.settle(13);
		this.ledger.refundAll();
		assertEquals(-6, bag(ANN));
	}

	/** Any mix of outcomes: players plus sim always hold what there was. */
	@Test
	void nothingIsMadeOrLost() {
		Random random = new Random(5);
		long sim = 0;

		for (int seq = 0, tick = 0; seq < 5000; seq++, tick += random.nextInt(3)) {
			int player = random.nextInt(2);
			int count = 1 + random.nextInt(64);
			put(player, seq, tick, count);

			switch (random.nextInt(3)) {
			case 0 -> this.ledger.onRejected(player, seq);
			case 1 -> sim += count;
			default -> {
				int fits = random.nextInt(count);
				sim += fits;
				this.ledger.onGive(player, new Stack(BOLT, 0, count - fits));
			}
			}

			this.ledger.settle(tick + 2);
			assertEquals(0, bag(ANN) + bag(BEN) + sim);
		}

		assertTrue(this.ledger.settled());
	}
}
