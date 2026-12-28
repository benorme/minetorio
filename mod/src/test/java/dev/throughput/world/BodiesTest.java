package dev.throughput.world;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import net.minecraft.world.phys.AABB;
import org.junit.jupiter.api.Test;

class BodiesTest {
	/** A player whose feet are there. */
	private static AABB at(double x, double y, double z) {
		return new AABB(x - 0.3, y, z - 0.3, x + 0.3, y + 1.8, z + 0.3);
	}

	/** A machine of 4 by 4 blocks on height 64, the same column everywhere. Three bits a level, in quarters. */
	private static boolean in(AABB body, long column) {
		return Bodies.in(body, 64, 0, 0, 4, 4, (x, z) -> {
			assertTrue(x >= 0 && x < 4 && z >= 0 && z < 4, "asked only for its own blocks");
			return column;
		});
	}

	@Test
	void solidPartsAreInTheWay() {
		assertTrue(in(at(2, 64, 2), 4));
		assertTrue(in(at(2, 64, 2), 3), "three quarters of a block take a jump");
		assertTrue(in(at(-0.2, 64, 2), 4), "a shoulder is enough");
		assertTrue(in(at(2, 63, 2), 4), "from the height below, by the head");
	}

	@Test
	void whatOneWalksOverIsNot() {
		assertFalse(in(at(2, 64, 2), 2), "a belt");
		assertFalse(in(at(2, 64, 2), 1), "between open legs");
	}

	@Test
	void besideAboveAndBelowIsRoom() {
		assertFalse(in(at(-0.35, 64, 2), 4));
		assertFalse(in(at(2, 64, 4.35), 4));
		assertFalse(in(at(2, 65, 2), 4), "on top of it");
		assertFalse(in(at(2, 62, 2), 4), "under its floor");
		assertFalse(in(at(2, 64, 2), 4L << 2 * 3), "under a roof two blocks up");
		assertTrue(in(at(2, 64, 2), 4L << 3), "but not under one a block up");
	}
}
