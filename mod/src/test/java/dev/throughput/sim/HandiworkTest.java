package dev.throughput.sim;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

import dev.throughput.nat.Protos.RecipePart;
import dev.throughput.nat.Protos.RecipeProto;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import org.junit.jupiter.api.Test;

class HandiworkTest {
	private static final int PLATE = 0;
	private static final int GEAR = 1;
	private static final int WIRE = 2;
	private static final int BELT = 3;
	private static final int CLOCK = 4;
	private static final String[] ITEMS = {"plate", "gear", "wire", "belt", "clock"};
	/** Turns two gears back into plates, so that a plan could go round in circles. */
	private static final int UNDO = 4;
	private static final Handiwork.Book BOOK = new Handiwork.Book(List.of(recipe("gear", 30, GEAR, 1, PLATE, 2), recipe("wire", 30, WIRE, 2, PLATE, 1),
			recipe("belt", 60, BELT, 2, PLATE, 1, GEAR, 1), recipe("clock", 120, CLOCK, 1, GEAR, 3, WIRE, 3), recipe("undo", 10, PLATE, 1, GEAR, 1)), i -> ITEMS[i],
			Set.of(0, 1, 2, 3, UNDO));

	private final Map<Integer, Integer> bag = new HashMap<>();
	private final List<Integer> made = new ArrayList<>();
	private final Handiwork.Hands hands = new Handiwork.Hands() {
		@Override
		public void take(int item, int count) {
			assertTrue(HandiworkTest.this.bag.merge(item, -count, Integer::sum) >= 0, "only what is there is taken");
		}

		@Override
		public void give(int item, int count) {
			HandiworkTest.this.bag.merge(item, count, Integer::sum);
		}

		@Override
		public void made(int recipe) {
			HandiworkTest.this.made.add(recipe);
		}
	};

	private static RecipeProto recipe(String name, int ticks, int out, int n, int... in) {
		List<RecipePart> parts = new ArrayList<>();

		for (int i = 0; i < in.length; i += 2) {
			parts.add(new RecipePart(false, in[i], in[i + 1], in[i + 1], 1));
		}

		return new RecipeProto(name, 0, ticks, true, false, true, parts, List.of(new RecipePart(false, out, n, n, 1)));
	}

	private int has(int item) {
		return this.bag.getOrDefault(item, 0);
	}

	@Test
	void partsAreMadeFirst() {
		Handiwork.Plan p = Handiwork.plan(BOOK, 3, 1, Map.of(PLATE, 8));
		assertEquals(Map.of(PLATE, 8), p.takes());
		assertEquals(List.of(new Handiwork.Step(0, 3), new Handiwork.Step(1, 2), new Handiwork.Step(3, 1)), p.steps());
		assertEquals(3 * 30 + 2 * 30 + 120, p.ticks(BOOK));
		// What is there is used before anything is made.
		assertEquals(Map.of(GEAR, 3, WIRE, 1, PLATE, 1), Handiwork.plan(BOOK, 3, 1, Map.of(PLATE, 8, GEAR, 5, WIRE, 1)).takes());
	}

	@Test
	void notEnoughIsNoPlan() {
		assertNull(Handiwork.plan(BOOK, 3, 1, Map.of(PLATE, 7)));
		assertNull(Handiwork.plan(BOOK, 0, 1, Map.of()), "gears of plates of gears is no way");
		assertNull(Handiwork.plan(BOOK, 3, Integer.MAX_VALUE / 2, Map.of(PLATE, 7)), "more than can be counted");
		assertNull(Handiwork.plan(new Handiwork.Book(BOOK.recipes(), BOOK.item(), Set.of(3)), 3, 1, Map.of(PLATE, 100)), "its parts are not known");
		assertEquals(2, Handiwork.most(BOOK, 3, Map.of(PLATE, 17), 1000));
		assertEquals(5, Handiwork.most(BOOK, 3, Map.of(PLATE, 1000), 5));
	}

	@Test
	void nothingIsLostOrMadeOfNothing() {
		this.bag.put(PLATE, 17);
		Handiwork h = new Handiwork();
		assertEquals(2, h.begin(BOOK, 3, 1000, this.bag, this.hands));
		// Six gears, three pairs of wire, two clocks: 15 plates.
		assertEquals(2, has(PLATE));
		assertEquals(Map.of(PLATE, 15), h.held());
		int ticks = 0;

		while (!h.idle()) {
			h.work(BOOK.recipes(), 3, this.hands);
			ticks += 3;
			assertTrue(ticks < 1000);
		}

		assertEquals(6 * 30 + 3 * 30 + 2 * 120, ticks);
		assertEquals(2, has(CLOCK));
		assertEquals(2, has(PLATE));
		assertEquals(List.of(0, 0, 0, 0, 0, 0, 1, 1, 1, 3, 3), this.made);
		assertEquals(Map.of(), h.held());
	}

	@Test
	void whatIsLeftOverIsGivenBack() {
		this.bag.put(PLATE, 8);
		Handiwork h = new Handiwork();
		h.begin(BOOK, 3, 1, this.bag, this.hands);
		h.work(BOOK.recipes(), 1000, this.hands);
		assertEquals(1, has(CLOCK));
		assertEquals(1, has(WIRE), "wire comes in pairs and three are used");
	}

	@Test
	void leavingAJobGivesBackWhatItHasBecome() {
		this.bag.put(PLATE, 8);
		Handiwork h = new Handiwork();
		h.begin(BOOK, 3, 1, this.bag, this.hands);
		h.work(BOOK.recipes(), 65, this.hands);
		assertEquals(Map.of(PLATE, 4, GEAR, 2), h.held());
		h.end(0, this.hands);
		assertEquals(4, has(PLATE));
		assertEquals(2, has(GEAR));
		assertTrue(h.idle());
		h.end(0, this.hands);
		h.end(-1, this.hands);
		assertEquals(4, has(PLATE), "only once");
	}

	/** At any moment, any number: the rest is made, and all plates are accounted for. */
	@Test
	void someLessAreMadeAndNothingIsLost() {
		for (int less = 1; less <= 4; less++) {
			for (int at = 0; at < 1200; at += 7) {
				this.bag.clear();
				this.bag.put(PLATE, 40);
				Handiwork h = new Handiwork();
				assertEquals(4, h.begin(BOOK, 3, 4, this.bag, this.hands));
				h.work(BOOK.recipes(), at, this.hands);
				int done = has(CLOCK);
				int n = less;

				if (h.idle()) {
					break;
				}

				h.less(BOOK, 0, less, this.hands);
				assertEquals(done + less >= 4, h.idle());
				assertTrue(h.shown().stream().allMatch(s -> s.left() == 4 - done - n));

				while (!h.idle()) {
					h.work(BOOK.recipes(), 10, this.hands);
				}

				assertEquals(Math.max(done, 4 - less), has(CLOCK), less + " less after " + at);
				// Two wires are of one plate; a gear is of two, a clock of three gears and three wires.
				assertEquals(80, 2 * has(PLATE) + 4 * has(GEAR) + has(WIRE) + 15 * has(CLOCK), less + " less after " + at);
			}
		}
	}

	@Test
	void jobsFollowEachOther() {
		this.bag.put(PLATE, 5);
		Handiwork h = new Handiwork();
		assertEquals(2, h.begin(BOOK, 0, 2, this.bag, this.hands));
		assertEquals(0, h.begin(BOOK, 0, 1, this.bag, this.hands), "what is held is spoken for");
		assertEquals(1, h.begin(BOOK, 1, 1, this.bag, this.hands));
		h.work(BOOK.recipes(), 45, this.hands);
		assertEquals(1, has(GEAR));
		assertEquals(List.of(new Handiwork.Shown(0, 1, 45 * 65536 / 60), new Handiwork.Shown(1, 1, 0)), h.shown());
		h.work(BOOK.recipes(), 45, this.hands);
		assertEquals(2, has(GEAR));
		assertEquals(2, has(WIRE));
		assertTrue(h.idle());
	}
}
