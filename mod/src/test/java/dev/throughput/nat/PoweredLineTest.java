package dev.throughput.nat;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

import dev.throughput.sim.Action;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.HashSet;
import java.util.Set;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

/**
 * Belts, arms, machines and a grid: {@code line.tps}, written by
 * {@code java_line_fixture_is_current} in tp-ffi, where {@code line} lays it out.
 */
class PoweredLineTest {
	private static final int BELT = 12;
	private static final int BEND = 20;
	private static final int AUGER = 30;
	private static final int CLAW = 31;
	private static final int BENCH = 32;
	private static final int BIN = 34;
	private static final int STUDY = 35;
	private static final int MAST = 36;
	private static final int DYNAMO = 40;
	private static final int CELL = 41;

	@TempDir
	static Path dir;
	private static Path snapshot;

	@BeforeAll
	static void load() throws Exception {
		NativeWorld.loadLibrary(dir.resolve("cache"));
		snapshot = dir.resolve("line.tps");

		try (InputStream in = PoweredLineTest.class.getResourceAsStream("/line.tps")) {
			Files.copy(in, snapshot);
		}
	}

	@Test
	void framesMove() throws Exception {
		try (NativeWorld w = NativeWorld.load(snapshot)) {
			Protos p = new Protos(w);
			w.setView(0, 0, 0, 0, 1, 0);
			Frame f = new Frame();
			Set<Long> before = new HashSet<>();
			int followed = 0;
			Set<Integer> rotations = new HashSet<>();
			Set<Integer> states = new HashSet<>();

			for (int t = 0; t < 300; t++) {
				assertTrue(w.tick());
				w.copyFrame(0, f);
				assertEquals(3, f.arms);
				assertEquals(3, f.anims);
				Set<Long> now = new HashSet<>();

				for (int i = 0; i < f.items; i++) {
					assertTrue(p.item(f.itemId(i)) != null);
					assertEquals(Layout.BELT_ITEM_Y, f.itemY(i));
					now.add(key(f.itemX(i), f.itemZ(i)));

					if (f.itemVx(i) != 0 && before.contains(key(f.itemX(i) - f.itemVx(i), f.itemZ(i) - f.itemVz(i)))) {
						followed++;
					}
				}

				before = now;

				for (int i = 0; i < f.arms; i++) {
					if (f.armEntity(i) == CLAW) {
						rotations.add(f.armRot(i));
						states.add(f.armState(i));
						assertEquals(f.armItem(i) == Layout.NO_ITEM, w.queryEntity(CLAW).inventory(Layout.ROLE_HAND).slots().get(0).item() < 0);
					}
				}

				for (int i = 0; i < f.anims; i++) {
					EntityDetail d = w.queryEntity(f.animEntity(i));
					assertEquals(d.status(), f.animStatus(i));
					assertEquals(d.progress() >> 8, f.animProgress(i));
					assertEquals(255, f.animPower(i));
				}
			}

			assertTrue(followed > 1000, followed + " items followed");
			assertTrue(rotations.size() > 5 && states.contains(Layout.ARM_TO_DROP), "the arm swings");
			assertEquals(f.items, w.stats().beltItems());
		}
	}

	private static long key(int x, int z) {
		return (long) x << 32 | z & 0xFFFFFFFFL;
	}

	@Test
	void detailsOfEveryClass() throws Exception {
		try (NativeWorld w = NativeWorld.load(snapshot)) {
			Protos p = new Protos(w);
			EntityDetail auger = w.queryEntity(AUGER);
			assertEquals(Layout.CLASS_DRILL, auger.entityClass());
			assertEquals(Layout.STATUS_WORKING, auger.status());
			assertEquals("murk-seam", p.resources.get((int) auger.fact(Layout.FACT_ORE, -1)).name());
			assertTrue(auger.fact(Layout.FACT_ORE_LEFT, 0) > 24_000);
			assertEquals(2, auger.fact(Layout.FACT_DROP_ENTITY, -1));
			assertEquals(-7, auger.fact(9999, -7));

			EntityDetail claw = w.queryEntity(CLAW);
			assertEquals(Layout.CLASS_INSERTER, claw.entityClass());
			assertEquals(BELT, claw.fact(Layout.FACT_PICKUP_ENTITY, -1));
			assertEquals(BENCH, claw.fact(Layout.FACT_DROP_ENTITY, -1));
			EntityDetail.Inventory filters = claw.inventory(Layout.ROLE_MAIN);
			assertTrue(filters.is(Layout.INV_FILTERS) && filters.is(Layout.INV_SETTINGS));
			assertEquals(p.itemId("plate-blank"), filters.slots().get(1).filter());
			assertEquals(-1, filters.slots().get(0).filter());

			EntityDetail.Inventory bin = w.queryEntity(BIN).inventory(Layout.ROLE_MAIN);
			assertEquals(20, bin.bar());
			assertEquals(p.itemId("ash"), bin.slots().get(39).filter());

			EntityDetail study = w.queryEntity(STUDY);
			assertEquals(Layout.CLASS_LAB, study.entityClass());
			assertEquals("broad-claws", p.techs.get((int) study.fact(Layout.FACT_RESEARCH, -1)).name());

			EntityDetail mast = w.queryEntity(MAST);
			EntityDetail cell = w.queryEntity(CELL);
			assertEquals(Layout.CLASS_POLE, mast.entityClass());
			assertEquals(65536, mast.fact(Layout.FACT_NET_SATISFACTION, 0));
			assertTrue(mast.fact(Layout.FACT_NET_SUPPLY, 0) >= mast.fact(Layout.FACT_NET_DEMAND, 0));
			assertEquals(cell.fact(Layout.FACT_CHARGE, -1), mast.fact(Layout.FACT_NET_STORED, -2));
			assertEquals(5_000_000_000_000L, cell.fact(Layout.FACT_CHARGE_CAPACITY, 0));

			EntityDetail belt = w.queryEntity(BELT);
			assertEquals(8, belt.fact(Layout.FACT_BELT_SPEED, 0));
			assertTrue(belt.inventory(Layout.ROLE_LANE).is(Layout.INV_READ_ONLY));
			assertEquals(belt.fact(Layout.FACT_BELT_ITEMS, -1), belt.inventories().stream().flatMap(i -> i.slots().stream())
					.mapToLong(EntityDetail.Slot::count).sum());
			assertEquals(Layout.SHAPE_BELT_RIGHT, w.queryEntity(BEND).entity().shape());
			assertNull(belt.inventory(Layout.ROLE_FUEL));
		}
	}

	@Test
	void oreAndTables() throws Exception {
		try (NativeWorld w = NativeWorld.load(snapshot)) {
			Protos p = new Protos(w);
			ChunkData chunk = w.queryChunk(0, 0, 0);
			assertEquals(25, chunk.ore.length);
			assertEquals(ChunkData.index(0, 6), chunk.ore[0].tile());
			assertEquals("murk-seam", p.resources.get(chunk.ore[0].resource()).name());
			assertEquals(p.itemId("murk-lump"), p.resources.get(1).item());
			assertTrue(p.resources.get(0).infinite() && !p.resources.get(1).infinite());
			assertEquals(new Protos.Pack(p.itemId("ratchet"), 1), p.techs.get(0).packs().get(0));
			assertEquals(30, p.techs.get(0).ticks());
			Protos.EntityProto fork = p.entities.stream().filter(e -> e.name().equals("slat-fork")).findFirst().orElseThrow();
			assertEquals(Layout.BELT_SPLITTER, fork.variant());
			Protos.EntityProto claw = p.entities.stream().filter(e -> e.name().equals("claw")).findFirst().orElseThrow();
			assertEquals(5, claw.filterSlots());
			assertEquals(Layout.GROUND_WATER, p.tiles.get(0).ground());
		}
	}

	@Test
	void aDeadGridShows() throws Exception {
		try (NativeWorld w = NativeWorld.load(snapshot)) {
			assertTrue(w.pushAction(Action.mine(DYNAMO).encode(0, 7, 1)));
			assertTrue(w.pushAction(Action.mine(CELL).encode(0, 7, 2)));

			for (int i = 0; i < 3; i++) {
				w.tick();
			}

			EntityDetail auger = w.queryEntity(AUGER);
			assertEquals(Layout.STATUS_NO_POWER, auger.status());
			assertEquals(0, auger.clockRate());
			assertEquals(0, w.queryEntity(MAST).fact(Layout.FACT_NET_SATISFACTION, -1));
		}
	}
}
