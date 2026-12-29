package dev.throughput.client;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;

import dev.throughput.nat.ChunkData;
import dev.throughput.nat.Layout;
import dev.throughput.nat.Protos;
import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Test;

/** Which two ends are joined under the ground: the core's own rules, told once more. */
class DiveTest {
	private static final int BELT = 0;
	private static final int FAST = 1;
	private static final int PIPE = 2;
	private static final int FAR_PIPE = 3;
	private static final int NORTH = 0;
	private static final int EAST = 4;
	private static final int SOUTH = 8;
	private static final int WEST = 12;
	private final List<ChunkData.Entity> land = new ArrayList<>();

	private static Protos.EntityProto kind(int proto) {
		boolean belt = proto <= FAST;
		// A pipe's end faces its pipe, so the way under the ground is behind it.
		Protos.Around around = new Protos.Around(0, 0, 0, 0, proto == FAR_PIPE ? 10 : proto == PIPE ? 6 : 5, belt ? NORTH : SOUTH, List.of());
		return new Protos.EntityProto("k" + proto, 1, 1, 1, 0, belt ? Layout.CLASS_BELT : Layout.CLASS_INERT, 0, 0, belt ? Layout.BELT_UNDERGROUND : 0, 0, 0, 0, 0, around);
	}

	private ChunkData.Entity put(int proto, int x, int dir, int shape) {
		ChunkData.Entity e = new ChunkData.Entity(this.land.size() + 10, proto, x * 256 + 128, 128, dir, 0, shape);
		this.land.add(e);
		return e;
	}

	private ChunkData.Entity to(ChunkData.Entity e, boolean built) {
		return Dive.other(e, kind(e.proto()), built, (tx, tz) -> this.land.stream().filter(o -> o.x() >> 8 == tx && o.z() >> 8 == tz).findFirst().orElse(null), DiveTest::kind);
	}

	private ChunkData.Entity made(int proto, int x, int dir) {
		return to(new ChunkData.Entity(-1, proto, x * 256 + 128, 128, dir, 0, 0), false);
	}

	@Test
	void aBeltComesUpAsFarAsItReaches() {
		ChunkData.Entity in = put(BELT, 0, EAST, Layout.SHAPE_ENTRY);
		assertEquals(in, made(BELT, 1, EAST));
		assertEquals(in, made(BELT, 5, EAST));
		assertNull(made(BELT, 6, EAST), "too far");
		assertNull(made(BELT, 3, WEST), "the other way round");
		assertNull(made(FAST, 3, EAST), "another belt");
		assertNull(made(BELT, -2, EAST), "before it there is only an entrance");
	}

	@Test
	void aBeltIsLaidBackwardsToo() {
		ChunkData.Entity out = put(BELT, 0, EAST, Layout.SHAPE_EXIT);
		assertEquals(out, made(BELT, -4, EAST));
		assertNull(made(BELT, 3, EAST));
	}

	@Test
	void betweenTwoThatBelongTogether() {
		ChunkData.Entity in = put(BELT, 0, EAST, Layout.SHAPE_ENTRY);
		ChunkData.Entity out = put(BELT, 5, EAST, Layout.SHAPE_EXIT);
		assertEquals(out, to(in, true));
		assertEquals(in, to(out, true));
		// The core makes it an entrance, which then has the nearest exit.
		assertEquals(out, made(BELT, 2, EAST));
	}

	@Test
	void anEntranceHasTheNearestEndOnly() {
		ChunkData.Entity first = put(BELT, 0, EAST, Layout.SHAPE_ENTRY);
		ChunkData.Entity second = put(BELT, 1, EAST, Layout.SHAPE_ENTRY);
		ChunkData.Entity out = put(BELT, 3, EAST, Layout.SHAPE_EXIT);
		assertNull(to(first, true));
		assertEquals(second, to(out, true));
		assertEquals(out, to(new ChunkData.Entity(second.id(), BELT, second.x(), second.z(), EAST, 0, Layout.SHAPE_ENTRY | Layout.SHAPE_STOPPED), true));
	}

	@Test
	void pipesLookAtEachOther() {
		// Its pipe is in the west, so it goes on in the east.
		ChunkData.Entity west = put(PIPE, 0, WEST, 0);
		assertEquals(west, made(PIPE, 6, EAST));
		assertNull(made(PIPE, 7, EAST));
		assertNull(made(PIPE, 4, WEST));
		assertEquals(west, made(FAR_PIPE, 6, EAST), "of another kind, as far as both reach");
		assertNull(made(FAR_PIPE, 8, EAST));
		put(PIPE, 3, WEST, 0);
		assertEquals(3, made(PIPE, 6, EAST).x() >> 8, "what looks the same way lies before it");
	}

	private int toward(int proto, int x, int dir) {
		return Dive.toward(new ChunkData.Entity(-1, proto, x * 256 + 128, 128, dir, 0, 0), kind(proto),
				(tx, tz) -> this.land.stream().filter(o -> o.x() >> 8 == tx && o.z() >> 8 == tz).findFirst().orElse(null), DiveTest::kind);
	}

	@Test
	void theSecondEndTurnsToTheFirst() {
		put(PIPE, 0, WEST, 0);

		for (int dir = NORTH; dir <= WEST; dir += 4) {
			assertEquals(EAST, toward(PIPE, 6, dir));
			assertEquals(dir, toward(PIPE, 7, dir), "too far");
			assertEquals(dir, toward(PIPE, -3, dir), "where the first does not look");
		}

		put(PIPE, 5, EAST, 0);
		assertEquals(WEST, toward(PIPE, 3, WEST), "the first has its other end already");
		assertEquals(NORTH, toward(PIPE, 3, NORTH));
	}
}
