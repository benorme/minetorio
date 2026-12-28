package dev.throughput.client.render;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import net.minecraft.core.Direction;
import org.junit.jupiter.api.Test;

/** A face is left out where the next tile covers all of it, and only there. */
class CellTest {
	/** An upright face at the north or south border of a tile, in pixels, 32 to a tile. */
	private static BakedTpModel.BakedQuad face(Direction side, float x0, float y0, float x1, float y1, boolean full) {
		float z = side == Direction.NORTH ? 0 : 2;
		float k = 1 / 16f;
		float[] pos = {x0 * k, y1 * k, z, x0 * k, y0 * k, z, x1 * k, y0 * k, z, x1 * k, y1 * k, z};
		return new BakedTpModel.BakedQuad(pos, new float[8], side, false, -1, null, null, false, full);
	}

	private static BakedTpModel.Cell cell(BakedTpModel.BakedQuad... quads) {
		return new BakedTpModel.Cell(quads);
	}

	private static BakedTpModel.Cell[] north(BakedTpModel.Cell other) {
		return new BakedTpModel.Cell[] {other, null, null, null};
	}

	@Test
	void hiddenBehindTheSame() {
		BakedTpModel.Cell self = cell(face(Direction.NORTH, 0, 0, 5, 15, true), face(Direction.NORTH, 27, 0, 32, 15, true));
		assertEquals(1, self.sides);
		BakedTpModel.Cell other = cell(face(Direction.SOUTH, 0, 0, 5, 15, true));
		assertTrue(self.hidden(0, north(other)));
		assertFalse(self.hidden(1, north(other)));
		assertFalse(self.hidden(0, north(null)));
	}

	@Test
	void hiddenBehindSeveralButNotBehindLess() {
		BakedTpModel.Cell self = cell(face(Direction.NORTH, 0, 0, 32, 20, true));
		assertTrue(self.hidden(0, north(cell(face(Direction.SOUTH, 0, 0, 16, 20, true), face(Direction.SOUTH, 16, 0, 32, 12, true), face(Direction.SOUTH, 16, 12, 32, 24, true)))));
		assertFalse(self.hidden(0, north(cell(face(Direction.SOUTH, 0, 0, 32, 19, true)))));
		assertFalse(self.hidden(0, north(cell(face(Direction.SOUTH, 0.5f, 0, 32, 20, true)))));
	}

	@Test
	void holesHideNothing() {
		BakedTpModel.Cell self = cell(face(Direction.NORTH, 0, 0, 32, 20, false));
		assertFalse(self.hidden(0, north(cell(face(Direction.SOUTH, 0, 0, 32, 20, false)))));
		assertTrue(self.hidden(0, north(cell(face(Direction.SOUTH, 0, 0, 32, 20, true)))));
	}

	@Test
	void facesInsideOrAcrossTheBorderStay() {
		BakedTpModel.BakedQuad inside = face(Direction.NORTH, 4, 0, 8, 8, true);
		inside.pos()[2] = inside.pos()[5] = inside.pos()[8] = inside.pos()[11] = 0.5f;
		assertEquals(0, cell(inside).sides);
		BakedTpModel.Cell wide = cell(face(Direction.NORTH, -2, 0, 8, 8, true));
		assertFalse(wide.hidden(0, north(cell(face(Direction.SOUTH, 0, 0, 32, 32, true)))));
	}
}
