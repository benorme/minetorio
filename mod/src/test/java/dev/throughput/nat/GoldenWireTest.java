package dev.throughput.nat;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import dev.throughput.sim.Action;
import dev.throughput.sim.SimEvent;
import it.unimi.dsi.fastutil.longs.LongList;
import java.io.InputStream;
import java.lang.foreign.MemorySegment;
import java.nio.BufferUnderflowException;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HexFormat;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.function.Function;
import net.minecraft.world.level.ChunkPos;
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
			Action.setDay(SURFACE, new Action.Day(1, 21_000, 2, 3, 4, 5, 70_000)),
			Action.setOre(SURFACE, List.of(new Action.OreTile(-5, 6, 3, 900_000), new Action.OreTile(7, -8, 1, 0))),
			Action.setObstacles(SURFACE, List.of(new Action.Obstacle(-5, 6, true), new Action.Obstacle(7, -8, false))),
			Action.openSurface("meadow@70"),
			Action.openLand("meadow", land()),
			Action.openChunks(SURFACE, LongList.of(ChunkPos.pack(-2, 3), ChunkPos.pack(4, -5))),
			Action.layFloor(SURFACE, 0x0708, 3, 1, List.of(new Action.Spot(-5, 6), new Action.Spot(7, -8))),
			Action.takeFloor(SURFACE, List.of(new Action.Spot(-5, 6))),
			Action.see(SURFACE, 1, -6, 7, 2),
			Action.sort(ENTITY, Layout.ROLE_TRASH));

	private static Land.Settings land() {
		Land.Settings s = Land.Settings.usual(0x0102030405060708L);

		for (int i = 1; i < Land.Ore.values().length; i++) {
			s = s.withLeast(Land.Ore.values()[i], new int[] {0, 1, 2, 3, 400, 0x2726}[i]);
		}

		return s;
	}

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
			new SimEvent.OreGone(SURFACE, -5, 6, 3));

	/** Kinds past the first block are numbered in blocks of their own. */
	private static final int LATER = 25;

	private static List<byte[]> golden(String what) throws Exception {
		List<byte[]> out = new ArrayList<>();

		try (InputStream in = GoldenWireTest.class.getResourceAsStream("/golden-wire.txt")) {
			for (String line : new String(in.readAllBytes(), StandardCharsets.UTF_8).split("\n")) {
				String[] part = line.split(" ");

				if (part[0].equals(what) && Integer.parseInt(part[1]) < LATER) {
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

	private static final int OTHER = 0x05060708;

	private static Circuit.Condition when() {
		return new Circuit.Condition(new Circuit.Operand(0x0A0B0C01, 0, Circuit.RED), Circuit.CMP.indexOf("\u2265"),
				new Circuit.Operand(Circuit.NO_SIGNAL, -9, Circuit.BOTH));
	}

	/** By kind. The values mirror {@code later_samples()} in {@code crates/tp-ffi/src/tests.rs}. */
	private static Map<Integer, Action> laterActions() {
		Circuit.Control control = new Circuit.Control();
		control.gated = true;
		control.when = when();
		control.input = Circuit.GREEN;
		control.output = Circuit.RED;
		control.reads = 0x0D0E0F;
		control.sets = 0x11;
		control.signals = new int[] {0x0A0B0C02, 0x0A0B0C03, Circuit.NO_SIGNAL, Circuit.EACH};
		control.sides.add(when());

		Circuit.Arithmetic sum = new Circuit.Arithmetic();
		sum.first = new Circuit.Operand(0x0A0B0C04, 0, Circuit.BOTH);
		sum.op = Circuit.OPS.indexOf("<<");
		sum.second = new Circuit.Operand(Circuit.NO_SIGNAL, 3, Circuit.BOTH);
		sum.output = 0x0A0B0C05;

		Circuit.Message low = new Circuit.Message();
		low.when = when();
		low.icon = 0x0A0B0C06;
		low.text = "low";
		Circuit.Panel panel = new Circuit.Panel();
		panel.alwaysShow = true;
		panel.messages.add(low);

		Requests.Section ammo = new Requests.Section();
		ammo.multiplier = 0x18000;
		ammo.group = "ammo";
		ammo.filters.add(new Requests.Filter(0x2324, 1, 0x2526, Requests.NO_MAX));
		Requests.Rules rules = new Requests.Rules();
		rules.fromBuffers = true;
		rules.trashUnrequested = true;

		Schedule.Wait load = new Schedule.Wait(false, Schedule.Kind.ITEMS);
		load.what = 0x2324;
		load.quality = 1;
		load.cmp = Schedule.CMP.indexOf("\u2265");
		load.count = 500;
		Schedule.Wait idle = new Schedule.Wait(true, Schedule.Kind.INACTIVITY);
		idle.amount = 0x2526;
		Schedule.Stop yard = new Schedule.Stop("yard");
		yard.wait.addAll(List.of(load, idle));
		Schedule.Stop refuel = new Schedule.Stop("");
		refuel.rail = OTHER;
		refuel.temporary = true;
		refuel.byInterrupt = true;
		Schedule.Wait dry = new Schedule.Wait(false, Schedule.Kind.CIRCUIT);
		dry.when = when();
		Schedule.Interrupt interrupt = new Schedule.Interrupt("dry");
		interrupt.when.add(dry);
		interrupt.targets.add(refuel);
		interrupt.insideInterrupt = true;
		Schedule schedule = new Schedule();
		schedule.stops.add(yard);
		schedule.interrupts.add(interrupt);

		Schedule.Wait time = new Schedule.Wait(false, Schedule.Kind.TIME);
		time.amount = 500;
		Schedule.Wait lit = new Schedule.Wait(true, Schedule.Kind.CIRCUIT);
		lit.when = new Circuit.Condition(new Circuit.Operand(0x0A0B0C01, 0, Circuit.BOTH), Circuit.CMP.indexOf(">"),
				new Circuit.Operand(Circuit.NO_SIGNAL, 9, Circuit.BOTH));
		Schedule.Stop moor = new Schedule.Stop("");
		moor.place = 3;
		moor.wait.addAll(List.of(time, lit));
		Schedule.Wait few = new Schedule.Wait(false, Schedule.Kind.ITEMS);
		few.what = 0x2324;
		few.quality = 2;
		few.count = 5;
		Schedule.Interrupt detour = new Schedule.Interrupt("low");
		detour.when.add(few);
		detour.targets.add(moor);
		detour.insideInterrupt = true;
		Schedule flight = new Schedule();
		flight.stops.add(moor);
		flight.interrupts.add(detour);
		Requests.Section wanted = new Requests.Section();
		wanted.group = "ammo";
		wanted.filters.add(new Requests.Filter(0x2324, 2, 300, Requests.NO_MAX));
		wanted.filters.getFirst().from = 3;

		Action.WireEnd a = new Action.WireEnd(ENTITY, 0);
		Action.WireEnd b = new Action.WireEnd(OTHER, 1);
		return Map.ofEntries(
				Map.entry(40, Action.wireSignal(a, b, true, false)),
				Map.entry(41, Action.wireCopper(new Action.WireEnd(ENTITY, 1), new Action.WireEnd(OTHER, 0), true)),
				Map.entry(42, Action.setControl(ENTITY, control)),
				Map.entry(43, Action.setCombinator(ENTITY, sum)),
				Map.entry(44, Action.setDevice(ENTITY, panel)),
				Map.entry(45, Action.setFiltering(ENTITY, true)),
				Map.entry(46, Action.copySettings(ENTITY, OTHER)),
				Map.entry(50, Action.setPumpFilter(ENTITY, 0x2122)),
				Map.entry(51, Action.flush(ENTITY, Layout.ANY_BOX, true)),
				Map.entry(60, Action.setRequests(ENTITY, List.of(ammo))),
				Map.entry(61, Action.setRequestRules(ENTITY, rules)),
				Map.entry(62, Action.setStorageFilter(ENTITY, 0x2324, 255)),
				Map.entry(63, Action.placeGhost(SURFACE, 0x090A, X, Z, 12, 2, 1)),
				Map.entry(64, Action.cancelGhost(0x25262728)),
				Map.entry(65, Action.markDeconstruct(ENTITY, true)),
				Map.entry(70, Action.setStop(ENTITY, "yard", 3, 60, true)),
				Map.entry(71, Action.setSchedule(ENTITY, schedule, 1)),
				Map.entry(72, Action.setTrainManual(ENTITY, true)),
				Map.entry(73, Action.sendTrain(ENTITY, 2)),
				Map.entry(74, Action.partTrain(ENTITY)),
				Map.entry(75, Action.joinTrain(ENTITY)),
				Map.entry(76, Action.setColour(ENTITY, 0x3B3C3D)),
				Map.entry(80, Action.dropResearch(1, 0x1D1E)),
				Map.entry(81, Action.handmade(SURFACE, 0x1F20, 2, 0x292A)),
				Map.entry(82, Action.gather(SURFACE, X, Z, 0x1B1C)),
				Map.entry(90, Action.setPriority(ENTITY, List.of(0x090A, 0x2F30), true)),
				Map.entry(102, Action.setPlatformSchedule(7, flight, 1)),
				Map.entry(100, Action.createPlatform(1, 3, "scow")),
				Map.entry(103, Action.setPlatformPaused(7, true)),
				Map.entry(109, Action.dropCargo(ENTITY, OTHER, 0x2324, 2, 300)),
				Map.entry(104, Action.sendPlatform(7, 3)),
				Map.entry(105, Action.launchRocket(ENTITY, 7)),
				Map.entry(106, Action.setSpaceRequests(ENTITY, List.of(wanted))),
				Map.entry(107, Action.setSilo(ENTITY, true)),
				Map.entry(108, Action.setCollector(ENTITY, List.of(2))));
	}

	private static Map<Integer, String> laterGolden(String what) throws Exception {
		Map<Integer, String> out = new TreeMap<>();

		try (InputStream in = GoldenWireTest.class.getResourceAsStream("/golden-wire.txt")) {
			for (String line : new String(in.readAllBytes(), StandardCharsets.UTF_8).split("\n")) {
				String[] part = line.split(" ");

				if (part[0].equals(what) && Integer.parseInt(part[1]) >= LATER) {
					out.put(Integer.parseInt(part[1]), part[2]);
				}
			}
		}

		return out;
	}

	@Test
	void laterActionsEncodeToo() throws Exception {
		Map<Integer, String> golden = laterGolden("action");
		// What no screen does yet.
		golden.keySet().removeAll(List.of(91, 92, 93, 94, 95, 96, 101));
		Map<Integer, Action> ours = laterActions();
		assertEquals(golden.keySet(), new TreeMap<>(ours).keySet());
		golden.forEach((kind, bytes) -> {
			assertEquals((int) kind, ours.get(kind).kind());
			assertEquals(bytes, HexFormat.of().formatHex(ours.get(kind).encode(0x1122334455L, 0x1314, 0x15161718)), "action " + kind);
		});
	}

	/** Screens read settings back in the same encoding, so reading must undo writing. */
	@Test
	void settingsReadBackAsWritten() {
		Map<Integer, Action> actions = laterActions();
		same(actions.get(42), in -> Action.setControl(ENTITY, Circuit.Control.read(in)));
		same(actions.get(43), in -> Action.setCombinator(ENTITY, Circuit.Params.read(in)));
		same(actions.get(44), in -> Action.setDevice(ENTITY, Circuit.Device.read(in)));
		same(actions.get(60), in -> Action.setRequests(ENTITY, in.list(Requests.Section::read)));
		same(actions.get(71), in -> Action.setSchedule(ENTITY, Schedule.read(in), in.i32()));
		same(7, actions.get(102), in -> Action.setPlatformSchedule(7, Schedule.readPlatform(in), in.i32()));

		for (int mode = 0; mode < Circuit.Selector.MODES.size(); mode++) {
			for (boolean flag : new boolean[] {false, true}) {
				Circuit.Selector s = new Circuit.Selector();
				s.mode = mode;
				s.high = flag;
				s.qualityFromSignal = flag;
				s.qualityBase = 77;
				s.signals = new int[] {5, Circuit.NO_SIGNAL, 7};
				same(Action.setCombinator(ENTITY, s), in -> Action.setCombinator(ENTITY, Circuit.Params.read(in)));
			}
		}

		for (Schedule.Kind kind : Schedule.Kind.values()) {
			if (kind.platform >= 0) {
				Schedule.Stop place = new Schedule.Stop("");
				place.place = 2;
				place.wait.add(new Schedule.Wait(true, kind));
				Schedule up = new Schedule();
				up.stops.add(place);
				same(Action.setPlatformSchedule(ENTITY, up, 0), in -> Action.setPlatformSchedule(ENTITY, Schedule.readPlatform(in), in.i32()));
			}

			if (kind.train < 0) {
				continue;
			}

			Schedule.Stop stop = new Schedule.Stop("a \u00fc b");
			stop.wait.add(new Schedule.Wait(true, kind));
			Schedule s = new Schedule();
			s.stops.add(stop);
			same(Action.setSchedule(ENTITY, s, 0), in -> Action.setSchedule(ENTITY, Schedule.read(in), in.i32()));
		}

		Circuit.Decider d = new Circuit.Decider();
		d.tests.add(new Circuit.Test());
		d.outputs.add(new Circuit.Output());
		d.otherwise.add(new Circuit.Output());
		same(Action.setCombinator(ENTITY, d), in -> Action.setCombinator(ENTITY, Circuit.Params.read(in)));
		Circuit.Constant c = new Circuit.Constant();
		Circuit.Section section = new Circuit.Section();
		section.values.add(new Circuit.Value(9, -4));
		c.sections.add(section);
		same(Action.setCombinator(ENTITY, c), in -> Action.setCombinator(ENTITY, Circuit.Params.read(in)));

		for (Circuit.Device s : List.of(new Circuit.Plain(), new Circuit.Lamp(), new Circuit.Speaker(), new Circuit.Panel(), new Circuit.Switch())) {
			same(Action.setDevice(ENTITY, s), in -> Action.setDevice(ENTITY, Circuit.Device.read(in)));
		}
	}

	private static void same(Action a, Function<Bytes.In, Action> read) {
		same(ENTITY, a, read);
	}

	private static void same(int whose, Action a, Function<Bytes.In, Action> read) {
		Bytes.In in = new Bytes.In(a.payload());
		assertEquals(whose, in.i32());
		assertEquals(HexFormat.of().formatHex(a.payload()), HexFormat.of().formatHex(read.apply(in).payload()));
		assertEquals(0, in.left());
	}

	@Test
	void damagedSettingsAreRefusedNotGuessed() {
		byte[] whole = laterActions().get(71).payload();

		for (int n = 4; n < whole.length; n++) {
			byte[] cut = Arrays.copyOf(whole, n);
			assertThrows(BufferUnderflowException.class, () -> {
				Bytes.In in = new Bytes.In(cut);
				in.i32();
				Schedule.read(in);
				in.i32();
			}, "cut at " + n);
		}
	}

	@Test
	void theCurrentStopKeepsItsPlaceWhenAScheduleIsRearranged() {
		Schedule s = new Schedule();
		List.of("a", "b", "c", "d").forEach(n -> s.stops.add(new Schedule.Stop(n)));
		int at = s.move(0, 1, 0);
		assertEquals("a", s.stops.get(at).station);
		at = s.move(3, 0, at);
		assertEquals("a", s.stops.get(at).station);
		at = s.move(0, -1, at);
		assertEquals("a", s.stops.get(at).station);
		at = s.remove(0, at);
		assertEquals("a", s.stops.get(at).station);
		at = s.remove(at, at);
		assertEquals("c", s.stops.get(at).station);
		at = s.remove(at, at);
		assertEquals(0, at);
		s.remove(0, at);
		assertEquals(0, s.stops.size());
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
				new SimEvent.PlansChanged(SURFACE, -2, 3),
				new SimEvent.SignalChanged(ENTITY, Layout.SIGNAL_PARTIAL),
				new SimEvent.TrainArrived(ENTITY, 0x05060708),
				new SimEvent.TrainDeparted(ENTITY, -1),
				new SimEvent.TrainsMet(ENTITY, 0x05060708),
				new SimEvent.EntityHurt(ENTITY, SURFACE, X, Z),
				new SimEvent.EntityMended(ENTITY),
				new SimEvent.EntityDestroyed(ENTITY, SURFACE, 0x090A, X, Z, 2),
				new SimEvent.CreatureDied(SURFACE, 0x090A, X, Z, 1, 0x2F303132, 33, 0x3435),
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
		String all = String.join("", laterGolden("event").values());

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
		assertEquals(ACTIONS.size() - 9, ACTIONS.stream().filter(Action::allowedForPlayers).count());
		assertTrue(ACTIONS.stream().filter(Action::allowedForPlayers).allMatch(a -> a.payload().length <= Action.MAX_PAYLOAD));
		// The server says for whom and where; a player's own game would say wherever it likes.
		assertFalse(Action.gather(SURFACE, X, Z, 256).allowedForPlayers());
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
		// A crater's rim is told as it lies, and covers the tiles it would snap to.
		assertEquals(offGrid.snapped(p).minX(p), offGrid.minX(p));
		assertEquals(-1, new ChunkData.Entity(0, 0, 127, 128, 0, 0, 1).minX(p));
		// Diagonals keep the north footprint, east and west swap it.
		assertEquals(2, new ChunkData.Entity(0, 0, 0, 0, 6, 0, 0).width(p));
		assertEquals(1, new ChunkData.Entity(0, 0, 0, 0, 12, 0, 0).width(p));
		ChunkData.Entity wide = offGrid.widened(2);
		assertTrue(wide.minX(p) <= -1 && wide.minX(p) + wide.width(p) >= 1);
	}
}
