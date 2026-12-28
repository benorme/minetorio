package dev.throughput.bar;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;
import java.util.Random;
import java.util.function.Predicate;
import java.util.stream.Collectors;
import org.jspecify.annotations.Nullable;
import org.junit.jupiter.api.Test;

/** Letters are things, dots are empty places: nine in the bar, then the bag. */
class RowsTest {
	private static List<String> bag(String of) {
		return new ArrayList<>(Arrays.asList(of.replace(" ", "").split("")));
	}

	private static List<@Nullable Predicate<String>> wishes(String of) {
		List<@Nullable Predicate<String>> out = new ArrayList<>();

		for (String w : of.split("")) {
			out.add(w.equals(".") ? null : t -> t.equals(w));
		}

		return out;
	}

	private static String laid(String bag, String wishes) {
		List<String> b = bag(bag);
		Rows.lay(b, "."::equals, wishes(wishes));
		return String.join("", b);
	}

	@Test
	void aRowComesOutOfTheBag() {
		assertEquals("xy.......ab.......", laid("ab.......xy.......", "xy......."));
		assertEquals("a........b........", laid("ba...............  ".replace(" ", "") + ".", "a........"));
	}

	@Test
	void aFullBagHasRoomForEveryRow() {
		// Nobody wishes for c to i, and there is nowhere to put them.
		assertEquals("xycdefghiab", laid("abcdefghixy", "xy......."));
		// What is wished for is not there: what is in its slot goes where nothing is wished for.
		assertEquals(".bcdefgha", laid("abcdefgh.", "z........"));
	}

	@Test
	void twoSlotsForOneThingGetAStackEach() {
		assertEquals("xx.......ab", laid("ab.......xx", "xx......."));
		assertEquals("x........ab", laid("ab.......x.", "xx......."));
	}

	@Test
	void nothingIsEverLostOrDoubled() {
		Random random = new Random(7);

		for (int n = 0; n < 20_000; n++) {
			String letters = "abcdefgh....".substring(random.nextInt(4), 9 + random.nextInt(4));
			List<String> bag = new ArrayList<>();
			List<@Nullable Predicate<String>> wishes = new ArrayList<>();

			for (int i = 0; i < 36; i++) {
				bag.add("" + letters.charAt(random.nextInt(letters.length())));
			}

			for (int i = 0; i < Rows.WIDE; i++) {
				String w = "" + letters.charAt(random.nextInt(letters.length()));
				wishes.add(w.equals(".") ? null : w::equals);
			}

			List<String> before = new ArrayList<>(bag);
			boolean lay = random.nextBoolean();

			if (lay) {
				Rows.lay(bag, "."::equals, wishes);
			} else {
				Rows.tidy(bag, "."::equals, wishes, random.nextInt(9));
			}

			assertEquals(before.stream().sorted().collect(Collectors.joining()), bag.stream().sorted().collect(Collectors.joining()));

			for (int s = 0; lay && s < Rows.WIDE; s++) {
				Predicate<String> w = wishes.get(s);
				int slot = s;
				boolean spare = w != null && !w.test(bag.get(s)) && java.util.stream.IntStream.range(9, 36).anyMatch(i -> w.test(bag.get(i)));
				assertFalse(spare, () -> slot + " is empty of what lies in the bag: " + before + " became " + bag);
			}
		}
	}

	@Test
	void aKeptSlotFillsItselfAndIsLeftAloneInHand() {
		List<String> bag = bag(".........x");
		assertTrue(Rows.tidy(bag, "."::equals, wishes("x........"), 0));
		assertEquals("x.........", String.join("", bag));
		assertFalse(Rows.tidy(bag, "."::equals, wishes("x........"), 0));

		bag = bag("q........x.");
		assertFalse(Rows.tidy(bag, "."::equals, wishes("x........"), 0), "the player holds something else there");
		assertTrue(Rows.tidy(bag, "."::equals, wishes("x........"), 1));
		assertEquals("x........q.", String.join("", bag));

		bag = bag("q........a.");
		assertTrue(Rows.tidy(bag, "."::equals, wishes("x........"), 1));
		assertEquals(".........aq", String.join("", bag));

		bag = new ArrayList<>(Collections.nCopies(11, "q"));
		assertFalse(Rows.tidy(bag, "."::equals, wishes("x........"), 1), "no room to put it");
	}
}
