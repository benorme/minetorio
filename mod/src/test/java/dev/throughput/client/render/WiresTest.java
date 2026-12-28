package dev.throughput.client.render;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;

import dev.throughput.nat.ChunkData;
import dev.throughput.world.Scale;
import org.junit.jupiter.api.Test;

/** Where the cables of a chunk hang. */
class WiresTest {
	private static ChunkData.Wire wire(int ax, int az, int bx, int bz, boolean own) {
		return new ChunkData.Wire(1, 2, ax * 256, az * 256, bx * 256, bz * 256, 0, 0, 0, own);
	}

	@Test
	void onlyThoseThatLeaveTheChunkNeedRoomOfTheirOwn() {
		assertNull(Wires.span(new ChunkData.Wire[0], 0, 0, 8, 60, 70));
		assertNull(Wires.span(new ChunkData.Wire[] {wire(3, 3, 20, 20, true), wire(3, 3, 34, 3, true)}, 0, 0, 8, 60, 70));
		// The other chunk draws it.
		assertNull(Wires.span(new ChunkData.Wire[] {wire(-20, 3, 20, 20, false)}, 0, 0, 8, 60, 70));
		var room = Wires.span(new ChunkData.Wire[] {wire(3, 3, 60, -20, true)}, 0, 0, 8, 60, 70);
		assertEquals(Scale.blocks(60), room.maxX, 1e-9);
		assertEquals(Scale.blocks(-20), room.minZ, 1e-9);
		assertEquals(-8, room.minX, 1e-9);
		assertEquals(60, room.minY, 1e-9);
	}
}
