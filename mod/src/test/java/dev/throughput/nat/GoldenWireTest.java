package dev.throughput.nat;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import dev.throughput.sim.Action;
import dev.throughput.sim.SimEvent;
import java.io.InputStream;
import java.lang.foreign.MemorySegment;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.HexFormat;
import java.util.List;
import org.junit.jupiter.api.Test;

/**
 * The Rust side writes {@code golden-wire.txt} and reads it back; this side must
 * encode the same actions to the same bytes and decode the same events. The
 * values mirror {@code samples()} in {@code crates/tp-ffi/src/tests.rs}.
 */
class GoldenWireTest {
	private static final int ENTITY = 0x01020304;
	private static final int SURFACE = 0x0506;
	private static final int X = -70_000;
	private static final int Z = 80_000;

	private static final List<Action> ACTIONS = List.of(
			Action.createSurface(),
			Action.setTiles(SURFACE, -2, 3, new int[] {9, Layout.TILE_NONE, 258}),
			Action.build(SURFACE, 0x090A, X, Z, 12, 2, 1),
			Action.mine(ENTITY),
			Action.rotate(ENTITY, 4),
			Action.setRecipe(ENTITY, 0x0B0C, 4),
			Action.putStack(ENTITY, Layout.ROLE_FUEL, 5, 0x0708, 3, 1_000_000),
			Action.takeStack(ENTITY, Layout.ROLE_OUTPUT, Layout.ANY_SLOT, 0x0D0E, 77),
			Action.setFilter(ENTITY, Layout.ROLE_MAIN, 6, 0x0F10),
			Action.setBar(ENTITY, Layout.ROLE_MAIN, 0x1112),
			Action.flip(ENTITY),
			Action.setSplitter(ENTITY, 2, 1, 0x0708),
			Action.setInserter(ENTITY, 7, true, 2),
			Action.wire(ENTITY, 0x191A1B1C, true),
			Action.setResearch(1, 0x1D1E, true),
			Action.setDay(SURFACE, new Action.Day(1, 25_000, 2, 3, 4, 5, 70_000)),
			Action.setOre(SURFACE, List.of(new Action.OreTile(-5, 6, 3, 900_000), new Action.OreTile(7, -8, 1, 0))));

	private static final List<SimEvent> EVENTS = List.of(
			new SimEvent.SurfaceCreated(SURFACE),
			new SimEvent.TilesChanged(SURFACE, -2, 3),
			new SimEvent.Built(SURFACE, new ChunkData.Entity(ENTITY, 0x090A, X, Z, 12, 2, 0)),
			new SimEvent.Removed(SURFACE, new ChunkData.Entity(ENTITY, 0x090A, X, Z, 12, 2, 0)),
			new SimEvent.Changed(ENTITY, 8),
			new SimEvent.GiveItems(0x1314, 0x15161718, 0x0708, 3, 1_000_000),
			new SimEvent.Rejected(0x1314, 0x15161718, Layout.REJECT_BLOCKED),
			new SimEvent.ItemSpilled(SURFACE, X, Z, 0x0708, 3, 1_000_000),
			new SimEvent.ResearchFinished(1, 0x1D1E, 0x1F202122),
			new SimEvent.OreGone(SURFACE, -5, 6));

	private static List<byte[]> golden(String what) throws Exception {
		List<byte[]> out = new ArrayList<>();

		try (InputStream in = GoldenWireTest.class.getResourceAsStream("/golden-wire.txt")) {
			for (String line : new String(in.readAllBytes(), StandardCharsets.UTF_8).split("\n")) {
				String[] part = line.split(" ");

				if (part[0].equals(what)) {
					assertEquals(out.size(), Integer.parseInt(part[1]), "kinds in order, without gaps");
					out.add(HexFormat.of().parseHex(part[2]));
				}
			}
		}

		return out;
	}

	@Test
	void everyActionEncodesToTheGoldenBytes() throws Exception {
		List<byte[]> golden = golden("action");
		assertEquals(golden.size(), ACTIONS.size());

		for (int i = 0; i < golden.size(); i++) {
			assertEquals(i, ACTIONS.get(i).kind());
			byte[] bytes = ACTIONS.get(i).encode(0x1122334455L, 0x1314, 0x15161718);
			assertEquals(HexFormat.of().formatHex(golden.get(i)), HexFormat.of().formatHex(bytes), "action " + i);
		}
	}

	@Test
	void everyEventDecodesFromTheGoldenBytes() throws Exception {
		List<byte[]> golden = golden("event");
		assertEquals(golden.size(), EVENTS.size());
		int size = golden.stream().mapToInt(b -> b.length).sum();
		byte[] stream = new byte[size];
		int at = 0;

		for (int i = 0; i < golden.size(); i++) {
			assertEquals(i, golden.get(i)[0]);
			List<SimEvent> one = new ArrayList<>();
			SimEvent.decode(MemorySegment.ofArray(golden.get(i)), one::add);
			assertEquals(List.of(EVENTS.get(i)), one);
			System.arraycopy(golden.get(i), 0, stream, at, golden.get(i).length);
			at += golden.get(i).length;
		}

		// Back to back, as a drain delivers them.
		List<SimEvent> all = new ArrayList<>();
		SimEvent.decode(MemorySegment.ofArray(stream), all::add);
		assertEquals(EVENTS, all);
	}

	/** Kinds past the first block, numbered in blocks of their own. */
	@Test
	void laterEventsDecodeToo() throws Exception {
		List<SimEvent> want = List.of(
				new SimEvent.Speaker(ENTITY, true, -5),
				new SimEvent.GhostPlaced(SURFACE, new ChunkData.Entity(0x25262728, 0x090A, X, Z, 12, 2, 0)),
				new SimEvent.GhostRemoved(0x25262728, 0x05060708),
				new SimEvent.DeconstructMarked(ENTITY, true),
				new SimEvent.RobotLost(0x292A, 3, 1, 0x2B2C, 3, 0x2D2E),
				new SimEvent.SignalChanged(ENTITY, Layout.SIGNAL_PARTIAL),
				new SimEvent.TrainArrived(ENTITY, 0x05060708),
				new SimEvent.TrainDeparted(ENTITY, -1),
				new SimEvent.TrainsMet(ENTITY, 0x05060708),
				new SimEvent.EntityHurt(ENTITY, SURFACE, X, Z),
				new SimEvent.EntityMended(ENTITY),
				new SimEvent.EntityDestroyed(ENTITY, SURFACE, 0x090A, X, Z, 2),
				new SimEvent.CreatureDied(SURFACE, 0x090A, X, Z, 1),
				new SimEvent.GateMoved(ENTITY, true),
				new SimEvent.ChunksSeen(ENTITY, SURFACE, -6, 7, 3),
				new SimEvent.PlatformCreated(7, SURFACE),
				new SimEvent.PlatformState(7, 2),
				new SimEvent.PlatformArrived(7, 3),
				new SimEvent.PlatformDeparted(7, 3),
				new SimEvent.PodSent(9, ENTITY),
				new SimEvent.PodLanded(9, -1),
				new SimEvent.AsteroidHit(7, -5, 6, 100),
				new SimEvent.PlatformPassed(7, 3));
		List<SimEvent> got = new ArrayList<>();
		StringBuilder all = new StringBuilder();

		try (InputStream in = GoldenWireTest.class.getResourceAsStream("/golden-wire-later.txt")) {
			for (String line : new String(in.readAllBytes(), StandardCharsets.UTF_8).split("\n")) {
				if (line.startsWith("event ")) {
					all.append(line.split(" ")[2]);
				}
			}
		}

		// All in one buffer, so a wrong length would derail the next.
		SimEvent.decode(MemorySegment.ofArray(HexFormat.of().parseHex(all)), got::add);
		assertEquals(want, got);
	}

	/** Events carry no length, so nothing after an unknown one can be read. */
	@Test
	void anUnknownKindStopsTheDecoder() {
		byte[] stream = {Layout.EV_SURFACE_CREATED, 1, 0, 39, 0, 0, Layout.EV_SURFACE_CREATED, 2, 0};
		List<SimEvent> got = new ArrayList<>();
		IllegalStateException e = assertThrows(IllegalStateException.class, () -> SimEvent.decode(MemorySegment.ofArray(stream), got::add));
		assertTrue(e.getMessage().contains("kind 39 at byte 3 of 9"), e.getMessage());
		assertEquals(List.of(new SimEvent.SurfaceCreated(1)), got);
	}

	@Test
	void playersMayNotShapeTheWorld() {
		assertEquals(ACTIONS.size() - 4, ACTIONS.stream().filter(Action::allowedForPlayers).count());
		assertTrue(ACTIONS.stream().filter(Action::allowedForPlayers).allMatch(a -> a.payload().length <= Action.MAX_PAYLOAD));
	}

	@Test
	void outlinesMatchTheCoresFootprints() {
		// The same cases as `footprints_snap_across_zero` in tp-sim.
		Protos.EntityProto p = new Protos.EntityProto("p", 2, 1, 1, 0, 0, 0, 0);
		ChunkData.Entity flat = new ChunkData.Entity(0, 0, 0, 128, 0, 0, 0);
		assertEquals(-1, flat.snapped(p).minX(p));
		assertEquals(0, flat.snapped(p).minZ(p));
		ChunkData.Entity offGrid = new ChunkData.Entity(0, 0, 100, 128, 0, 0, 0);
		assertEquals(0, offGrid.snapped(p).x());
		// Diagonals keep the north footprint, east and west swap it.
		assertEquals(2, new ChunkData.Entity(0, 0, 0, 0, 6, 0, 0).width(p));
		assertEquals(1, new ChunkData.Entity(0, 0, 0, 0, 12, 0, 0).width(p));
		ChunkData.Entity wide = offGrid.widened(2);
		assertTrue(wide.minX(p) <= -1 && wide.minX(p) + wide.width(p) >= 1);
	}
}
