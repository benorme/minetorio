package dev.throughput.bar;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;
import java.util.Random;
import java.util.stream.Collectors;
import java.util.stream.IntStream;
import org.jspecify.annotations.Nullable;
import org.junit.jupiter.api.Test;

/** Letters are things, dots are empty places: nine in the bar, then the bag. A capital is as good as its small letter, but not the same. */
class BagTest {
	private static final Bag.Wish<String> EMPTY = t -> t.equals(".") ? Bag.SAME : Bag.NO;

	private static Bag.Wish<String> wish(String w) {
		return t -> t.equals(w) ? Bag.SAME : t.equalsIgnoreCase(w) ? Bag.LIKE : Bag.NO;
	}

	private static List<String> bag(String of) {
		return new ArrayList<>(Arrays.asList(of.split("")));
	}

	private static List<Bag.@Nullable Wish<String>> wishes(String of) {
		return new ArrayList<>(Arrays.stream(of.split("")).map(w -> w.equals(".") ? null : wish(w)).toList());
	}

	private static String laid(String bag, String wishes) {
		List<String> b = bag(bag);
		Bag.lay(b, EMPTY, wishes(wishes));
		return String.join("", b);
	}

	private static int stuck(String bag, String wishes) {
		return Bag.lay(bag(bag), EMPTY, wishes(wishes));
	}

	@Test
	void aRowComesOutOfTheBag() {
		assertEquals("xy.......ab.......", laid("ab.......xy.......", "xy......."));
		assertEquals("a........b........", laid("ba................", "a........"));
		assertEquals(0, stuck("ab.......xy.......", "xy......."));
	}

	@Test
	void aFullBagHasRoomForWhatItSwaps() {
		// Nobody wishes for c to i, and there is nowhere to put them.
		assertEquals("xycdefghiab", laid("abcdefghixy", "xy......."));
		assertEquals(0b111111100, stuck("abcdefghixy", "xy......."));
		// What is wished for is not there: what is in its slot goes where nothing is wished for.
		assertEquals(".bcdefgha", laid("abcdefgh.", "z........"));
		assertEquals(0b111111110, stuck("abcdefgh.", "z........"));
	}

	@Test
	void twoSlotsForOneThingGetAStackEach() {
		assertEquals("xx.......ab", laid("ab.......xx", "xx......."));
		assertEquals("x........ab", laid("ab.......x.", "xx......."));
	}

	@Test
	void theVerySameComesBeforeOneAsGood() {
		assertEquals("xX.......", laid("Xx.......", "xX......."));
		assertEquals("x........X", laid(".........Xx".substring(0, 9) + "Xx", "x........").substring(0, 10));
		assertEquals("X.........", laid(".........X", "x........"));
	}

	private static String filled(String bag, String wishes, int hand) {
		List<String> b = bag(bag);
		Bag.fill(b, EMPTY, wishes(wishes), hand);
		return String.join("", b);
	}

	@Test
	void aSlotThatWaitsIsFilledFromTheBag() {
		assertEquals("x.........", filled(".........x", "x........", 0));
		assertEquals("x.........", filled("x.........", "x........", 0));
		assertEquals("q........x.", filled("q........x.", "x........", 0), "the player holds something else there");
		assertEquals("x........q.", filled("q........x.", "x........", 1));
		assertEquals("q........a.", filled("q........a.", "x........", 1), "there is nothing to give for it");
		assertEquals("....x......", filled("....x......", "x........", 0), "what lies in the bar stays where the player has put it");
	}

	@Test
	void whoTakesASlotInHandGetsItsThingFromAnywhere() {
		List<String> b = bag("....x......");
		Bag.fetch(b, wishes("x........"), 0);
		assertEquals("x..........", String.join("", b));
		b = bag("x..........");
		Bag.fetch(b, wishes("x...x...."), 4);
		assertEquals("....x......", String.join("", b), "even from another slot for the same");
		b = bag("...........");
		Bag.fetch(b, wishes("x........"), 0);
		assertEquals("...........", String.join("", b));
	}

	@Test
	void nothingIsEverLostOrDoubled() {
		Random random = new Random(7);

		for (int n = 0; n < 20_000; n++) {
			String letters = "abcdABCD....".substring(random.nextInt(4), 9 + random.nextInt(4));
			List<String> bag = new ArrayList<>();

			for (int i = 0; i < 36; i++) {
				bag.add("" + letters.charAt(random.nextInt(letters.length())));
			}

			List<Bag.@Nullable Wish<String>> wishes = new ArrayList<>(Collections.nCopies(Bag.WIDE, null));

			for (int i = 0; i < Bag.WIDE; i++) {
				String w = "" + letters.charAt(random.nextInt(letters.length()));
				wishes.set(i, w.equals(".") ? null : wish(w));
			}

			List<String> before = List.copyOf(bag);
			int hand = random.nextInt(Bag.WIDE);
			int way = random.nextInt(3);
			int stuck = 0;

			switch (way) {
			case 0 -> stuck = Bag.lay(bag, EMPTY, wishes);
			case 1 -> Bag.fill(bag, EMPTY, wishes, hand);
			default -> {
				if (wishes.get(hand) != null) {
					Bag.fetch(bag, wishes, hand);
				}
			}
			}

			assertEquals(before.stream().sorted().collect(Collectors.joining()), bag.stream().sorted().collect(Collectors.joining()));

			for (int s = 0; way == 0 && s < Bag.WIDE; s++) {
				Bag.Wish<String> w = wishes.get(s);
				int slot = s;
				boolean right = w != null && w.fit(bag.get(s)) != Bag.NO;
				boolean spare = w != null && !right && IntStream.range(Bag.WIDE, 36).anyMatch(i -> w.fit(bag.get(i)) != Bag.NO);
				assertFalse(spare, () -> slot + " is without what lies in the bag: " + before + " became " + bag);
				assertEquals(!right && !bag.get(s).equals("."), (stuck >> s & 1) == 1);
				// It only stays there if there was nowhere to put it.
				assertFalse((stuck >> s & 1) == 1 && bag.subList(Bag.WIDE, 36).contains("."));
			}
		}
	}
}
