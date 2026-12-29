package dev.throughput.nat;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertSame;
import static org.junit.jupiter.api.Assertions.assertTrue;

import dev.throughput.world.TrackGrid;
import java.io.InputStream;
import java.lang.foreign.ValueLayout;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Collections;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

/** Sections, on snapshots written by tp-ffi's tests. */
class SectionFrameTest {
	@TempDir
	static Path dir;

	@BeforeAll
	static void load() throws Exception {
		NativeWorld.loadLibrary(dir.resolve("cache"));
	}

	private static NativeWorld open(String name) throws Exception {
		Path file = dir.resolve(name);

		try (InputStream in = SectionFrameTest.class.getResourceAsStream("/" + name)) {
			Files.write(file, in.readAllBytes());
		}

		return NativeWorld.load(file);
	}

	private static byte[] bytes(SectionFrame.Section s, int kind) {
		return s.records(kind).toArray(ValueLayout.JAVA_BYTE);
	}

	@Test
	void sectionsHoldWhatTheFlatFrameLists() throws Exception {
		try (NativeWorld w = open("line.tps")) {
			w.setView(0, 0, 0, 0, 1, 0);
			w.setView(1, 0, 0, 0, 1, 1);
			SectionFrame f = new SectionFrame();
			Frame flat = new Frame();
			Map<SectionFrame.Section, byte[]> before = new HashMap<>();
			Map<SectionFrame.Section, Integer> versions = new HashMap<>();
			boolean kept = false;

			for (int t = 0; t < 300; t++) {
				w.tick();
				w.copySections(1, f);
				w.copyFrame(1, flat);
				assertEquals(w.now(), f.tick);
				assertEquals(9, f.sections.length);
				assertEquals(3, flat.arms);
				assertEquals(3, flat.anims);
				List<Long> a = new ArrayList<>();
				List<Long> b = new ArrayList<>();

				for (SectionFrame.Section s : f.sections) {
					for (int i = 0; i < s.count(Layout.KIND_ITEMS); i++) {
						int x = s.i32(Layout.KIND_ITEMS, i, 0);
						int z = s.i32(Layout.KIND_ITEMS, i, 4);
						assertEquals(s.cx, Math.floorDiv(x, 256 * 32));
						a.add((long) x << 32 | z & 0xFFFFFFFFL);
					}

					// Same version, same records.
					Integer v = versions.put(s, s.version(Layout.KIND_ITEMS));
					byte[] old = before.put(s, bytes(s, Layout.KIND_ITEMS));

					if (v != null && v == s.version(Layout.KIND_ITEMS)) {
						assertEquals(-1, java.util.Arrays.mismatch(old, before.get(s)));
						kept = true;
					}

				}

				for (int i = 0; i < flat.items; i++) {
					b.add((long) flat.itemX(i) << 32 | flat.itemZ(i) & 0xFFFFFFFFL);
				}

				Collections.sort(a);
				Collections.sort(b);
				assertEquals(b, a);
			}

			assertTrue(kept);
			assertTrue(f.at(0, 0).moves(Layout.KIND_ITEMS));
			assertTrue(f.total(Layout.KIND_ITEMS) > 5);

			// Items have a radius of their own: 0 is the centre chunk only.
			w.copySections(0, f);
			assertTrue((f.at(0, 0).flags & Layout.SECTION_HAS_ITEMS) != 0);
			assertEquals(0, f.at(1, 0).flags & Layout.SECTION_HAS_ITEMS);

			// Asked again without a tick, nothing is copied and nothing replaced.
			SectionFrame.Section centre = f.at(0, 0);
			w.copySections(0, f);
			assertEquals(0, f.copied);
			assertSame(centre, f.at(0, 0));

			// Sections stay the same objects while in view.
			w.setView(0, 0, 1, 0, 1, 0);
			w.tick();
			w.copySections(0, f);
			assertSame(centre, f.at(0, 0));
			assertNotNull(f.at(2, 0));
			assertNull(f.at(-1, 0));
			assertNull(f.at(0, 2));
		}
	}

	@Test
	void creaturesAttack() throws Exception {
		try (NativeWorld w = open("battle.tps")) {
			Protos p = new Protos(w);
			w.setView(0, 0, 0, 0, 2, 0);
			SectionFrame f = new SectionFrame();
			Map<Integer, SectionFrame.Creature> before = new HashMap<>();
			java.util.Set<Long> shots = new java.util.HashSet<>();
			long seen = 0;
			int followed = 0;
			int beams = 0;
			int hurt = 0;
			int strikes = 0;

			for (int t = 0; t < 900; t++) {
				w.tick();

				// A reader that comes late still sees every beam once.
				if (t % 4 != 0) {
					continue;
				}

				w.copySections(0, f);
				Map<Integer, SectionFrame.Creature> now = new HashMap<>();

				for (SectionFrame.Section s : f.sections) {
					for (int i = 0; i < s.count(Layout.KIND_CREATURES); i++) {
						SectionFrame.Creature c = s.creature(i);
						SectionFrame.Creature old = before.get(c.body());
						assertEquals(s.cx, Math.floorDiv(c.x(), 256 * 32));
						assertEquals(s.cz, Math.floorDiv(c.z(), 256 * 32));
						assertTrue(p.entities.get(c.proto()).name().startsWith("zzz-"));
						assertTrue(c.health() > 0 && c.state() <= Layout.CREATURE_RETURN);
						assertEquals(c.state() == Layout.CREATURE_STRIKE, c.pause() > 0);
						strikes += c.pause() > 0 ? 1 : 0;

						if (old != null && old.life() == c.life() && (old.x() != c.x() || old.z() != c.z())) {
							followed++;
						}

						hurt += c.health() < 255 ? 1 : 0;
						now.put(c.body(), c);
					}

					for (int i = 0; i < s.count(Layout.KIND_SHOTS); i++) {
						SectionFrame.Shot shot = s.shot(i);
						assertTrue(shot.progress(f.tick, 0) >= 0 && shot.arrive() >= (int) f.tick);
						assertTrue(p.looks.get(shot.spec()) != Layout.LOOK_NONE);
						shots.add((long) shot.id() << 32 | shot.depart());
					}

					for (int i = 0; i < s.count(Layout.KIND_BEAMS); i++) {
						beams += s.beam(i).since(seen) ? 1 : 0;
					}
				}

				before = now;
				seen = f.tick;
			}

			assertTrue(followed > 100 && strikes > 0, "followed " + followed + ", strikes " + strikes);
			assertTrue(beams > 10 && hurt > 0 && !shots.isEmpty(), beams + " beams, " + hurt + " hurt, " + shots.size() + " shots");
		}
	}

	@Test
	void robotsFly() throws Exception {
		try (NativeWorld w = open("robots.tps")) {
			Protos p = new Protos(w);
			w.setView(0, 0, 0, 0, 2, 0);
			SectionFrame f = new SectionFrame();
			Map<Integer, SectionFrame.Robot> before = new HashMap<>();
			int followed = 0;
			int loaded = 0;

			for (int t = 0; t < 300; t++) {
				w.tick();
				w.copySections(0, f);
				Map<Integer, SectionFrame.Robot> now = new HashMap<>();

				for (SectionFrame.Section s : f.sections) {
					for (int i = 0; i < s.count(Layout.KIND_ROBOTS); i++) {
						SectionFrame.Robot r = s.robot(i);
						SectionFrame.Robot old = before.get(r.id());
						now.put(r.id(), r);
						assertEquals("zz-porter", p.item(r.item()).name());
						assertEquals(Layout.ROBOT_LOGISTIC, r.kind());

						if (old != null) {
							assertEquals(r.x(), old.x() + r.vx());
							assertEquals(r.z(), old.z() + r.vz());
							followed += r.vx() != 0 ? 1 : 0;
						}

						if (r.cargo() != Layout.NO_ITEM) {
							assertEquals("ratchet", p.item(r.cargo()).name());
							loaded += r.cargoCount();
						}
					}
				}

				before = now;
			}

			assertTrue(followed > 100 && loaded > 0, followed + " followed, " + loaded + " carried");
			// The players' force is number two, as in the game.
			assertEquals(3, p.forces.size());
			assertTrue(p.forces.get(2).standard());
		}
	}

	@Test
	void trainsRun() throws Exception {
		try (NativeWorld w = open("railway.tps")) {
			Protos p = new Protos(w);
			w.setView(0, 0, 1, 0, 3, 0);
			SectionFrame f = new SectionFrame();
			Map<Integer, SectionFrame.Carriage> before = new HashMap<>();
			java.util.Set<Integer> states = new java.util.HashSet<>();
			int moved = 0;
			int bent = 0;

			for (int t = 0; t < 1500; t++) {
				w.tick();
				w.copySections(0, f);
				assertEquals(3, f.total(Layout.KIND_CARRIAGES));
				assertTrue(f.total(Layout.KIND_SIGNALS) > 0);

				for (SectionFrame.Section s : f.sections) {
					for (int i = 0; i < s.count(Layout.KIND_CARRIAGES); i++) {
						SectionFrame.Carriage c = s.carriage(i);
						SectionFrame.Carriage old = before.put(c.entity(), c);
						assertEquals(Layout.CLASS_STOCK, p.entity(c.proto()).entityClass());
						assertEquals("hauler", p.entity(before.getOrDefault(c.train(), c).proto()).name());
						assertEquals(0, c.tilt());
						bent += Math.abs(c.front()) > 400 && Math.abs(c.back()) > 400 ? 1 : 0;

						if (old != null && c.speed() != 0) {
							double d = Math.hypot(c.x() - old.x(), c.z() - old.z());
							assertEquals(Math.abs(c.speed()), d, 24);
							moved++;
						}
					}

					for (int i = 0; i < s.count(Layout.KIND_SIGNALS); i++) {
						states.add(s.u8(Layout.KIND_SIGNALS, i, 4));
					}
				}
			}

			assertTrue(moved > 500, moved + " moves");
			assertTrue(bent > 100, bent + " in curves");
			assertTrue(states.contains(Layout.SIGNAL_OPEN) && states.contains(Layout.SIGNAL_CLOSED));
			int kept = 0;

			for (int cx = -2; cx < 5; cx++) {
				for (int cz = -2; cz < 3; cz++) {
					for (ChunkData.Entity e : w.queryChunk(0, cx, cz).entities) {
						if (TrackGrid.keeps(p.entity(e.proto()))) {
							// Up to half a step off it comes back to where it is, and further off it goes to the next.
							for (int off : new int[] {0, -256, 255}) {
								assertEquals(e.x(), TrackGrid.x(p.entity(e.proto()), e.dir(), e.x() + off));
								assertEquals(e.z(), TrackGrid.z(p.entity(e.proto()), e.dir(), e.z() + off));
							}

							assertEquals(e.x() + 512, TrackGrid.x(p.entity(e.proto()), e.dir(), e.x() + 256));
							kept++;
						}
					}
				}
			}

			assertTrue(kept > 50, kept + " pieces and stops on their grid");

			for (int cx = -2; cx < 5; cx++) {
				for (int cz = -2; cz < 3; cz++) {
					for (ChunkData.Rail r : w.queryChunk(0, cx, cz).rails) {
						assertTrue(TrackGrid.on(r), "by its ends too: " + r);
						assertFalse(TrackGrid.on(new ChunkData.Rail(0, r.ax() + 256, r.az(), r.bx() + 256, r.bz(), r.aDir(), r.bDir(), r.aHigh(), r.bHigh(), r.kind())), "beside it: " + r);
						assertFalse(TrackGrid.on(new ChunkData.Rail(0, r.ax(), r.az() + 256, r.bx(), r.bz() + 256, r.aDir(), r.bDir(), r.aHigh(), r.bHigh(), r.kind())), "beside it: " + r);
					}
				}
			}

			ChunkData.Rail first = w.queryChunk(0, 0, 0).rails[0];
			assertEquals(Layout.RAIL_STRAIGHT, first.kind());
			assertEquals(512, Math.abs(first.ax() - first.bx()) + Math.abs(first.az() - first.bz()));
			assertEquals(8, Math.floorMod(first.aDir() - first.bDir(), 16));
		}
	}

	@Test
	void wiresAreListed() throws Exception {
		try (NativeWorld w = open("line.tps")) {
			ChunkData c = w.queryChunk(0, 0, 0);
			assertTrue(c.wires.length >= 3);

			for (ChunkData.Wire wire : c.wires) {
				assertTrue(wire.a() < wire.b() && wire.own());
				assertEquals(Layout.WIRE_COPPER, wire.colour());
				assertEquals(w.queryEntity(wire.a()).entity().x(), wire.ax());
				assertEquals(w.queryEntity(wire.b()).entity().z(), wire.bz());
			}
		}
	}
}
