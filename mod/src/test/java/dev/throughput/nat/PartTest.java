package dev.throughput.nat;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

import dev.throughput.sim.Action;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.stream.IntStream;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

/**
 * Settings changed the way screens change them: read a part, alter it, send it
 * whole, read it again. On snapshots written by tp-ffi's tests.
 */
class PartTest {
	@TempDir
	static Path dir;
	private int seq;

	@BeforeAll
	static void load() throws Exception {
		NativeWorld.loadLibrary(dir.resolve("cache"));
	}

	private static NativeWorld open(String name) throws Exception {
		Path file = dir.resolve(name);

		try (InputStream in = PartTest.class.getResourceAsStream("/" + name)) {
			Files.write(file, in.readAllBytes());
		}

		return NativeWorld.load(file);
	}

	private static EntityDetail first(NativeWorld w, int entityClass) {
		return IntStream.range(0, 2000).mapToObj(w::queryEntity).filter(d -> d != null && d.entityClass() == entityClass).findFirst().orElseThrow();
	}

	private static <T> T part(NativeWorld w, int entity, Part<T> part) {
		T t = w.queryEntity(entity).part(part);
		assertNotNull(t, "no such part");
		return t;
	}

	private void push(NativeWorld w, Action a) {
		assertTrue(w.pushAction(a.encode(0, 0, 1000 + this.seq++)));
		w.tick();
	}

	/** What a new game has and what is open are not the same: one of two locked recipes is researched here. */
	@Test
	void recipesOnOffer() throws Exception {
		try (NativeWorld w = open("recipes.tps")) {
			Protos p = new Protos(w);
			EntityDetail bench = first(w, Layout.CLASS_CRAFTER);
			List<String> open = part(w, bench.entity().id(), Part.RECIPES).stream().map(r -> p.recipes.get(r).name()).toList();
			assertTrue(open.contains("press-ratchet") && open.contains("string-beads"), open.toString());
			assertFalse(open.contains("sift-ash"), open.toString());
			assertFalse(p.recipes.stream().filter(r -> r.name().equals("string-beads")).findFirst().orElseThrow().enabled());
			assertNull(first(w, Layout.CLASS_CHEST).part(Part.RECIPES));
		}
	}

	@Test
	void combinatorsAndLamps() throws Exception {
		try (NativeWorld w = open("circuits.tps")) {
			Protos p = new Protos(w);
			Part.Combinator sum = part(w, 1, Part.COMBINATOR);
			Circuit.Arithmetic a = (Circuit.Arithmetic) sum.params();
			assertEquals("sig-a", p.signal(a.first.signal).name());
			assertEquals("*", Circuit.OPS.get(a.op));

			// Every id names a signal that has that id.
			for (Protos.SignalProto s : p.signals) {
				for (int q = 0; q < p.qualities.size() && s.special() == 0; q++) {
					int id = p.signal(s.kind(), s.index(), q);
					assertEquals(s, p.signal(id));
					assertEquals(q, p.signalQuality(id));
				}
			}

			assertEquals("sig-each", p.signal(Circuit.EACH).name());
			assertNull(p.signal(Circuit.NO_SIGNAL));

			a.second.constant = 5;
			push(w, Action.setCombinator(1, a));
			a = (Circuit.Arithmetic) part(w, 1, Part.COMBINATOR).params();
			assertEquals(5, a.second.constant);

			Circuit.Constant c = (Circuit.Constant) part(w, 0, Part.COMBINATOR).params();
			assertEquals(List.of(7, -1200), c.sections.getFirst().values.stream().map(v -> v.value).toList());
			c.sections.getFirst().values.getFirst().value = 8;
			push(w, Action.setCombinator(0, c));
			w.tick();
			w.tick();
			int id = p.signal(Protos.SignalKind.VIRTUAL, p.signal(a.first.signal).index(), p.baseQuality);
			Part.Network red = part(w, 1, Part.SIGNALS).getFirst();
			assertEquals(8, red.values().stream().filter(v -> v.signal == id).findFirst().orElseThrow().value);

			// A crate held by a condition, which is false.
			Part.Control control = part(w, 8, Part.CONTROL);
			control.settings().reads = Circuit.READ_CONTENTS;
			push(w, Action.setControl(8, control.settings()));
			assertEquals(Circuit.READ_CONTENTS, part(w, 8, Part.CONTROL).settings().reads);

			Part.Device lamp = part(w, 4, Part.DEVICE);
			assertEquals(Circuit.LAMP, lamp.kind());
			((Circuit.Lamp) lamp.settings()).colour = 0x123456;
			push(w, Action.setDevice(4, lamp.settings()));
			assertEquals(0x123456, ((Circuit.Lamp) part(w, 4, Part.DEVICE).settings()).colour);
		}
	}

	/** In {@code circuits.tps} each is wired in red to the one before it, three tiles apart. */
	@Test
	void whereAWireGoes() throws Exception {
		try (NativeWorld w = open("circuits.tps")) {
			WirePlaces two = w.queryWiring(Layout.WIRE_RED, -1, 1);
			assertEquals(List.of(0, 1), two.places().stream().map(WirePlaces.Place::side).toList());
			assertEquals(0, two.at(3.5, 1.9).side());
			assertEquals(1, two.at(3.5, 0.1).side());
			assertEquals(1, two.at(3.5, -5).side());

			WirePlaces red = w.queryWiring(Layout.WIRE_RED, 0, 1);
			assertEquals(9 * Layout.FX, red.toRest());
			assertEquals(Layout.WIRING_THERE, red.side(0).from(0));
			assertEquals(Layout.WIRING_FREE, red.side(1).from(0));
			assertEquals(Layout.WIRING_FAR, w.queryWiring(Layout.WIRE_RED, 0, 8).side(0).from(0));
			assertNull(w.queryWiring(Layout.WIRE_COPPER, -1, 4).at(12.5, 0.5));
			assertNull(w.queryWiring(Layout.WIRE_RED, -1, 999));

			// As a second click does it, whichever end is named first.
			push(w, Action.wireSignal(new Action.WireEnd(1, 0), new Action.WireEnd(0, 0), false, false));
			assertEquals(Layout.WIRING_FREE, w.queryWiring(Layout.WIRE_RED, 0, 1).side(0).from(0));
		}
	}

	@Test
	void trainsStopsAndSignals() throws Exception {
		try (NativeWorld w = open("railway.tps")) {
			int car = first(w, Layout.CLASS_STOCK).entity().id();
			Part.Train t = part(w, car, Part.TRAIN);
			assertTrue(t.cars().contains(car));
			assertNotNull(w.queryEntity(car).part(Part.CARRIAGE));
			List<String> names = part(w, car, Part.STATIONS);
			assertFalse(names.isEmpty());

			Schedule s = t.schedule();
			int stops = s.stops.size();
			Schedule.Stop more = new Schedule.Stop(names.getFirst());
			Schedule.Wait wait = new Schedule.Wait(false, Schedule.Kind.TIME);
			wait.amount = 600;
			more.wait.add(wait);
			s.stops.add(more);
			push(w, Action.setSchedule(car, s, 0));
			Schedule now = part(w, car, Part.TRAIN).schedule();
			assertEquals(stops + 1, now.stops.size());
			assertEquals(600, now.stops.getLast().wait.getFirst().amount);
			push(w, Action.setTrainManual(car, !t.manual()));
			assertEquals(!t.manual(), part(w, car, Part.TRAIN).manual());

			int stop = first(w, Layout.CLASS_TRAIN_STOP).entity().id();
			Part.TrainStop old = part(w, stop, Part.STOP);
			push(w, Action.setStop(stop, "W\u00fcste 7", 4, 9, old.enabled()));
			Part.TrainStop renamed = part(w, stop, Part.STOP);
			assertEquals("W\u00fcste 7", renamed.name());
			assertEquals(4, renamed.limit());
			assertEquals(9, renamed.priority());

			// Paint is a setting of its own, and the client is told of it where it draws.
			assertEquals(-1, renamed.colour());
			assertEquals(-1, part(w, car, Part.CARRIAGE).colour());
			ChunkData.Entity at = w.queryEntity(stop).entity();
			int cx = Math.floorDiv(at.x(), Layout.CHUNK * Layout.FX);
			int cz = Math.floorDiv(at.z(), Layout.CHUNK * Layout.FX);
			assertEquals(0, w.queryChunk(0, cx, cz).colours.length);
			push(w, Action.setColour(stop, 0x108070));
			push(w, Action.setColour(car, 0xB03020));
			assertEquals(0x108070, part(w, stop, Part.STOP).colour());
			assertEquals("W\u00fcste 7", part(w, stop, Part.STOP).name());
			assertEquals(0xB03020, part(w, car, Part.CARRIAGE).colour());
			assertEquals(List.of(new ChunkData.Colour(stop, 0x108070)), List.of(w.queryChunk(0, cx, cz).colours));
			w.setView(0, 0, 1, 0, 3, 0);
			w.tick();
			SectionFrame f = new SectionFrame();
			w.copySections(0, f);
			int seen = 0;

			for (SectionFrame.Section section : f.sections) {
				for (int i = 0; i < section.count(Layout.KIND_CARRIAGES); i++, seen++) {
					SectionFrame.Carriage c = section.carriage(i);
					assertEquals(c.entity() == car ? 0xB03020 : -1, c.colour());
				}
			}

			assertEquals(3, seen);
			push(w, Action.setColour(stop, -1));
			assertEquals(-1, part(w, stop, Part.STOP).colour());

			Part.RailSignal signal = part(w, first(w, Layout.CLASS_RAIL_SIGNAL).entity().id(), Part.RAIL_SIGNAL);
			assertTrue(signal.state() >= 0 && signal.state() <= Layout.SIGNAL_OPEN && signal.block() >= 0);
		}
	}

	@Test
	void roboportsAndTheirNetwork() throws Exception {
		try (NativeWorld w = open("robots.tps")) {
			EntityDetail port = first(w, Layout.CLASS_ROBOPORT);
			Part.Roboport r = part(w, port.entity().id(), Part.ROBOPORT);
			assertTrue(r.logisticRadius() > 0);
			EntityDetail.Inventory docked = port.inventory(Layout.ROLE_ROBOTS);
			assertEquals(r.logistic() + r.construction(), docked.slots().stream().mapToInt(EntityDetail.Slot::count).sum());
			Part.LogisticNetwork net = part(w, port.entity().id(), Part.LOGISTIC_NETWORK);
			assertTrue(net.roboports() >= 1 && net.logistic().total() >= r.logistic());
			EntityDetail chest = IntStream.range(0, 2000).mapToObj(w::queryEntity)
					.filter(d -> d != null && d.has(Part.LOGISTIC_CHEST) && d.part(Part.LOGISTIC_CHEST).mode() == Part.LogisticChest.REQUESTER).findFirst().orElseThrow();
			int id = chest.entity().id();
			List<Requests.Section> sections = chest.part(Part.LOGISTIC_CHEST).sections();
			Requests.Section extra = new Requests.Section();
			extra.multiplier = Requests.ONE / 2;
			extra.filters.add(new Requests.Filter(0, 0, 10, 20));
			sections.add(extra);
			push(w, Action.setRequests(id, sections));
			List<Requests.Section> now = part(w, id, Part.LOGISTIC_CHEST).sections();
			assertEquals(sections.size(), now.size());
			assertEquals(20, now.getLast().filters.getFirst().max);
			assertEquals(Requests.ONE / 2, now.getLast().multiplier);
		}
	}

	@Test
	void researchFromALab() throws Exception {
		try (NativeWorld w = open("line.tps")) {
			EntityDetail lab = first(w, Layout.CLASS_LAB);
			Part.Research r = part(w, lab.entity().id(), Part.RESEARCH);
			assertEquals(new Protos(w).techs.size(), r.techs().size());
			push(w, Action.setResearch(lab.force(), -1, false));
			assertEquals(-1, part(w, lab.entity().id(), Part.RESEARCH).current());
		}
	}

	@Test
	void chestsAreSorted() throws Exception {
		try (NativeWorld w = open("workshop.tps")) {
			int chest = first(w, Layout.CLASS_CHEST).entity().id();
			List<EntityDetail.Slot> old = w.queryEntity(chest).inventory(Layout.ROLE_MAIN).slots();
			assertEquals(List.of(50, 10, 0, 0), old.stream().map(EntityDetail.Slot::count).toList());
			int item = old.getFirst().item();
			int quality = old.getFirst().quality();
			push(w, Action.putStack(chest, Layout.ROLE_MAIN, 3, item, quality, 45));
			push(w, Action.sort(chest, Layout.ROLE_MAIN));
			List<EntityDetail.Slot> now = w.queryEntity(chest).inventory(Layout.ROLE_MAIN).slots();
			assertEquals(List.of(50, 50, 5, 0), now.stream().map(EntityDetail.Slot::count).toList());
			assertEquals(item, now.get(2).item());
		}
	}

	@Test
	void turretsTellWhatTheyDid() throws Exception {
		try (NativeWorld w = open("battle.tps")) {
			for (int t = 0; t < 1500; t++) {
				w.tick();
			}

			List<EntityDetail> guns = IntStream.range(0, 2000).mapToObj(w::queryEntity)
					.filter(d -> d != null && d.entityClass() == Layout.CLASS_TURRET).toList();
			assertEquals(3, guns.size());
			long kills = guns.stream().mapToLong(d -> d.fact(Layout.FACT_KILLS, -1)).sum();
			long dealt = guns.stream().mapToLong(d -> d.fact(Layout.FACT_DAMAGE_DEALT, -1)).sum();
			assertTrue(kills > 5, kills + " kills");
			assertTrue(dealt > kills * 65536, dealt + " dealt");
		}
	}
}
