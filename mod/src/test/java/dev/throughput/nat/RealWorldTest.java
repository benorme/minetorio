package dev.throughput.nat;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertInstanceOf;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

import dev.throughput.sim.Action;
import dev.throughput.sim.SimEvent;
import java.io.InputStream;
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

/** A real world: {@code workshop.tps}, written by {@code java_fixture_is_current} in tp-ffi. */
class RealWorldTest {
	private static final int BENCH = 0;
	private static final int CRATE = 1;

	@TempDir
	static Path dir;
	private static Path snapshot;

	@BeforeAll
	static void load() throws Exception {
		NativeWorld.loadLibrary(dir.resolve("cache"));
		snapshot = dir.resolve("workshop.tps");

		try (InputStream in = RealWorldTest.class.getResourceAsStream("/workshop.tps")) {
			Files.copy(in, snapshot);
		}
	}

	private static List<SimEvent> events(NativeWorld w) {
		List<SimEvent> out = new ArrayList<>();

		try (Arena arena = Arena.ofConfined()) {
			MemorySegment buf = arena.allocate(64);
			int n;

			while ((n = w.drainEvents(buf)) > 0) {
				SimEvent.decode(buf.asSlice(0, n), out::add);
			}

			assertEquals(0, n);
		}

		return out;
	}

	@Test
	void tables() throws Exception {
		try (NativeWorld w = NativeWorld.load(snapshot)) {
			Protos p = new Protos(w);
			assertEquals(1, p.surfaces.size());
			// By name, so the plain one is not number 0.
			assertEquals(List.of("b-fine", "c-plain"), p.qualities.stream().map(Protos.QualityProto::name).toList());
			assertEquals(1, p.baseQuality);
			assertEquals(-1, p.qualities.get(0).next());
			assertEquals(0, p.qualities.get(1).next());
			assertEquals(13_000, p.qualities.get(0).power());
			assertEquals("brine", p.fluids.get(0).name());

			Protos.ItemProto peat = p.item(p.itemId("peat-brick"));
			assertEquals(50, peat.stackSize());
			assertEquals(-1, peat.places());
			assertTrue(peat.is(Layout.IF_FUEL) && !peat.is(Layout.IF_MODULE));

			Protos.EntityProto bench = p.entities.stream().filter(e -> e.name().equals("bench-mid")).findFirst().orElseThrow();
			assertEquals(3, bench.w());
			assertEquals(Layout.CLASS_CRAFTER, bench.entityClass());
			assertEquals(2, bench.moduleSlots());
			assertTrue(bench.is(Layout.PF_ANIMATED));

			Protos.RecipeProto brew = p.recipes.stream().filter(r -> r.name().equals("brew-ratchet")).findFirst().orElseThrow();
			assertTrue(bench.makes(brew) && brew.enabled() && !brew.hidden());
			assertEquals(60, brew.ticks());
			assertEquals(List.of(new Protos.RecipePart(false, p.itemId("glow-bead"), 1, 1, 1),
					new Protos.RecipePart(true, 0, 10 << 16, 10 << 16, 1)), brew.in());
			assertEquals(2, brew.out().size());
			Protos.RecipeProto sift = p.recipes.stream().filter(r -> r.name().equals("sift-ash")).findFirst().orElseThrow();
			assertEquals(0.5, sift.out().get(0).chance(), 1e-4);
			assertEquals(3, sift.out().get(1).max());
			assertFalse(p.recipes.stream().filter(r -> r.name().equals("fire-ash")).anyMatch(bench::makes));
		}
	}

	@Test
	void chunksAndDetails() throws Exception {
		try (NativeWorld w = NativeWorld.load(snapshot)) {
			assertEquals(63, w.now());
			Protos p = new Protos(w);
			ChunkData chunk = w.queryChunk(0, 0, 0);
			assertEquals("turf", p.tiles.get(chunk.tile(5, 5)).name());
			assertEquals(Layout.GROUND_TURF, p.tiles.get(chunk.tile(5, 5)).ground());
			assertEquals(3, chunk.entities.length);
			short[] cover = chunk.coverage(p);
			assertEquals(1, cover[ChunkData.index(4, 4)]);
			assertEquals(1, cover[ChunkData.index(6, 6)]);
			assertEquals(0, cover[ChunkData.index(7, 7)]);
			assertEquals(2, cover[ChunkData.index(1, 1)]);

			EntityDetail bench = w.queryEntity(BENCH);
			assertNotNull(bench);
			assertEquals(Layout.CLASS_CRAFTER, bench.entityClass());
			assertEquals(Layout.STATE_WORKING, bench.state());
			assertEquals(Layout.ENERGY_ELECTRIC, bench.energy());
			assertEquals("press-ratchet", p.recipes.get(bench.recipe()).name());
			assertEquals(40L << 20, bench.craftLen());
			assertEquals(1, bench.cycles());
			assertEquals(36, bench.inventory(Layout.ROLE_INPUT).slots().get(0).count());
			assertEquals(1, bench.inventory(Layout.ROLE_OUTPUT).slots().get(0).count());
			assertEquals(2, bench.inventory(Layout.ROLE_MODULES).slots().size());
			assertEquals(new EntityDetail.Slot(-1, 0, 0, -1), bench.inventory(Layout.ROLE_MODULES).slots().get(0));

			EntityDetail crate = w.queryEntity(CRATE);
			assertEquals(Layout.CLASS_CHEST, crate.entityClass());
			assertEquals(List.of(50, 10, 0, 0), crate.inventory(Layout.ROLE_MAIN).slots().stream().map(EntityDetail.Slot::count).toList());
		}
	}

	@Test
	void whatASideHasSeen() throws Exception {
		try (NativeWorld w = NativeWorld.load(snapshot)) {
			assertEquals(0, w.querySeen(0, 0).count());
			assertTrue(w.pushAction(Action.see(0, 0, -1, 0, 2).encode(0, Layout.HOST, 1)));
			assertTrue(w.tick());
			Seen seen = w.querySeen(0, 0);
			assertEquals(25, seen.count());
			assertTrue(seen.has(-3, -2) && seen.has(1, 2));
			assertFalse(seen.has(-4, 0) || seen.has(2, 0) || seen.has(0, 3));
			assertEquals(0, w.querySeen(1, 0).count());
		}
	}

	@Test
	void marksOfAChunk() throws Exception {
		try (NativeWorld w = NativeWorld.load(snapshot)) {
			Protos p = new Protos(w);
			Marks all = w.queryMarks(0, 0, 0, 0);
			assertNotNull(all);
			Marks.Entity bench = Arrays.stream(all.entities()).filter(e -> e.id() == BENCH).findFirst().orElseThrow();
			assertEquals("bench-mid", p.entity(bench.proto()).name());
			assertEquals(w.queryEntity(BENCH).entity().x(), bench.x());
			assertEquals(1, bench.marks().length);
			assertEquals(Layout.MARK_MAKES, bench.marks()[0].place());
			assertEquals(Layout.MARK_RECIPE, bench.marks()[0].kind());
			assertEquals("press-ratchet", p.recipes.get(bench.marks()[0].id()).name());

			Marks.Entity crate = Arrays.stream(all.entities()).filter(e -> e.id() == CRATE).findFirst().orElseThrow();
			assertEquals(Layout.MARK_HOLDS, crate.marks()[0].place());
			assertEquals("ratchet", p.item(crate.marks()[0].id()).name());

			// Nothing new, so nothing to read.
			assertNull(w.queryMarks(0, 0, 0, all.sum()));
			assertEquals(0, w.queryMarks(0, 50, 50, 0).entities().length);
			Marks one = w.queryMarksOf(new int[] {CRATE, 999}, 0);
			assertEquals(1, one.entities().length);
			assertEquals(CRATE, one.entities()[0].id());
		}
	}

	@Test
	void framesFollowTheMachines() throws Exception {
		try (NativeWorld w = NativeWorld.load(snapshot)) {
			w.setView(0, 0, 0, 0, 2, 0);
			Frame f = new Frame();
			int before = w.queryEntity(BENCH).progress();

			for (int i = 0; i < 5; i++) {
				assertTrue(w.tick());
				w.copyFrame(0, f);
				assertEquals(w.now(), f.tick);
				assertEquals(1, f.anims);
				assertEquals(BENCH, f.animEntity(0));
				assertEquals(1, f.animState(0));
				assertEquals(w.queryEntity(BENCH).progress() >> 8, f.animProgress(0));
			}

			// Five of forty ticks.
			assertEquals(before + 65536 * 5 / 40, w.queryEntity(BENCH).progress());
			NativeWorld.Stats s = w.stats();
			assertEquals(5, s.ticksRun());
			assertEquals(NativeWorld.STAGES.size(), s.stageNanos().length);
			assertEquals(List.of("robots", "combat", "space"), NativeWorld.STAGES.subList(8, 11));
			assertTrue(Arrays.stream(s.stageNanos()).sum() > 0);
		}
	}

	@Test
	void actionsAndEvents() throws Exception {
		try (NativeWorld w = NativeWorld.load(snapshot)) {
			// Left undrained and left pending when the snapshot was written.
			assertEquals(List.of(new SimEvent.Rejected(0, 8, Layout.REJECT_BLOCKED)), events(w));
			w.tick();
			SimEvent.Built late = assertInstanceOf(SimEvent.Built.class, events(w).get(0));
			assertEquals(3, late.entity().id());

			Protos p = new Protos(w);
			int ratchet = p.itemId("ratchet");
			// Nobody was given a side, so all are on the players' own.
			assertEquals(p.forces.stream().map(Protos.ForceProto::standard).toList().indexOf(true), w.playerForce(7));
			assertTrue(w.pushAction(Action.takeStack(CRATE, Layout.ROLE_MAIN, Layout.ANY_SLOT, ratchet, 55).encode(0, 7, 1)));
			assertTrue(w.pushAction(Action.rotate(2, 4).encode(0, 7, 2)));
			assertTrue(w.pushAction(Action.mine(late.entity().id()).encode(0, 7, 3)));
			assertTrue(w.pushAction(Action.mine(999).encode(0, 7, 4)));
			assertFalse(w.pushAction(new byte[] {1, 2, 3}));
			w.tick();
			List<SimEvent> got = events(w);
			assertEquals(new SimEvent.GiveItems(7, 1, ratchet, p.baseQuality, 55), got.get(0));
			assertEquals(new SimEvent.Changed(2, 0), got.get(1));
			assertTrue(got.contains(new SimEvent.Removed(0, late.entity())));
			assertEquals(new SimEvent.Rejected(7, 4, Layout.REJECT_NO_ENTITY), got.get(got.size() - 1));
			assertEquals(4, w.queryEntity(2).entity().dir());
		}
	}

	@Test
	void savesContinueTheSame() throws Exception {
		Path copy = dir.resolve("copy.tps");

		try (NativeWorld a = NativeWorld.load(snapshot)) {
			for (int i = 0; i < 100; i++) {
				a.tick();
			}

			try (NativeWorld.Copy c = a.copy()) {
				c.write(copy);
			}

			try (NativeWorld b = NativeWorld.load(copy)) {
				for (int i = 0; i < 100; i++) {
					a.tick();
					b.tick();
				}

				assertEquals(a.checksum(), b.checksum());
				assertEquals(events(a), events(b));
			}
		}
	}
}
