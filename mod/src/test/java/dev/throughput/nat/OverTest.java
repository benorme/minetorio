package dev.throughput.nat;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.List;
import org.junit.jupiter.api.Test;

/** The core's rule, `over.rs`, told once more on the player's side: both are held to the same cases. */
class OverTest {
	private static final int QUARTERS = 0b1110;

	private static Protos.EntityProto thing(int entityClass, int variant, int w, int h, int group, int turnsOver) {
		return new Protos.EntityProto("", w, h, 1, Layout.PF_TURNS, entityClass, 0, 0, variant, 0, 0, 0, 0, group, turnsOver, -1, 0, Protos.Around.NONE);
	}

	private static final Protos.EntityProto BELT = thing(Layout.CLASS_BELT, Layout.BELT_PLAIN, 1, 1, 1, QUARTERS);
	private static final Protos.EntityProto UNDER = thing(Layout.CLASS_BELT, Layout.BELT_UNDERGROUND, 1, 1, 1, 0);
	private static final Protos.EntityProto FORK = thing(Layout.CLASS_BELT, Layout.BELT_SPLITTER, 2, 1, 1, QUARTERS);
	private static final Protos.EntityProto LANES = thing(Layout.CLASS_BELT, Layout.BELT_LANE_SPLITTER, 1, 1, 1, QUARTERS);
	private static final Protos.EntityProto CHEST = thing(Layout.CLASS_CHEST, 0, 1, 1, 2, 0);
	private static final Protos.EntityProto WIDE = thing(Layout.CLASS_CHEST, 0, 2, 2, 2, 0);
	private static final Protos.EntityProto LONE = thing(Layout.CLASS_CHEST, 0, 1, 1, 0, 0);

	private static boolean takes(Protos.EntityProto old, int was, Protos.EntityProto p, int dir, int proto, int quality) {
		return Over.takes(old, new ChunkData.Entity(1, 1, 128, 128, was, 0, 0), p, new ChunkData.Entity(-1, proto, 128, 128, dir, quality, 0));
	}

	@Test
	void ofOneGroupAndEquallyLarge() {
		assertTrue(takes(CHEST, 0, CHEST, 0, 2, 0));
		assertTrue(takes(CHEST, 0, CHEST, 0, 1, 1), "the same of another quality");
		assertFalse(takes(CHEST, 0, CHEST, 0, 1, 0), "the same again");
		assertFalse(takes(CHEST, 0, WIDE, 0, 2, 0));
		assertFalse(takes(CHEST, 0, BELT, 0, 2, 0));
		assertFalse(takes(LONE, 0, LONE, 0, 2, 0), "one without a group");
		assertFalse(Over.takes(CHEST, new ChunkData.Entity(1, 1, 128, 128, 0, 0, 0), CHEST, new ChunkData.Entity(-1, 2, 384, 128, 0, 0, 0)), "beside it");
	}

	@Test
	void beltsAndWhatGoesUnderAndSplits() {
		for (int turn : List.of(0, 4, 8, 12)) {
			assertEquals(true, takes(BELT, 4, BELT, 4 + turn & 15, 2, 0));
			assertEquals(turn != 0, takes(BELT, 4, BELT, 4 + turn & 15, 1, 0));
			assertEquals(turn % 8 == 0, takes(BELT, 4, UNDER, 4 + turn & 15, 2, 0));
			assertEquals(turn % 8 == 0, takes(UNDER, 4, BELT, 4 + turn & 15, 2, 0));
			assertEquals(turn == 0, takes(UNDER, 4, UNDER, 4 + turn & 15, 2, 0));
			assertEquals(true, takes(LANES, 4, UNDER, 4 + turn & 15, 2, 0));
			assertEquals(true, takes(UNDER, 4, LANES, 4 + turn & 15, 2, 0));
			assertEquals(turn == 0, takes(BELT, 4, FORK, 4 + turn & 15, 2, 0));
			assertEquals(turn == 0, takes(FORK, 4, UNDER, 4 + turn & 15, 2, 0));
		}

		assertFalse(takes(UNDER, 4, UNDER, 12, 1, 0), "the same one is not turned");
	}
}
