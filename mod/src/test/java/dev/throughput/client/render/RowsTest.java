package dev.throughput.client.render;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import dev.throughput.nat.Layout;
import dev.throughput.nat.SectionFrame;
import org.junit.jupiter.api.Test;

class RowsTest {
	private static HerdMesh.Kind kind(float behind) {
		return new HerdMesh.Kind(new HerdMesh(new int[4 * HerdMesh.STRIDE]), new HerdMesh(new int[4 * HerdMesh.STRIDE]), 1, 1, null, behind);
	}

	/** A head of the biggest size. */
	private static HerdMesh.Kind head() {
		HerdMesh.Kind out = kind(2);
		out.ring = kind(1.36f);
		out.tail = kind(0);
		return out;
	}

	private static SectionFrame.Creature at(int life, double x, double z, int facing) {
		return new SectionFrame.Creature(3, life, 0, 0, (int) (x * Layout.FX), (int) (z * Layout.FX), 0, 0, facing, 0, 255, 0, 0);
	}

	@Test
	void ringsFollowWhereTheHeadWent() {
		Rows rows = new Rows();
		HerdMesh.Kind head = head();
		// Facing north, so its rings lie south of it, the first as far off as the model says.
		rows.follow(at(1, 10, 10, 0), head, 100);
		assertEquals(12, rows.ringZ[0], 1e-6);
		double length = rows.ringZ[Rows.RINGS] - 10;
		assertTrue(length > 30 && length < 50, "" + length);

		for (int i = 0; i <= Rows.RINGS; i++) {
			assertEquals(10, rows.ringX[i], 1e-6);
			assertTrue(i == 0 || rows.ringZ[i] - rows.ringZ[i - 1] > 0.5, "ring " + i);
		}

		// Eight tiles to the east, then the first rings are round the corner and the rest still south of it.
		for (int t = 1; t <= 80; t++) {
			rows.follow(at(1, 10 + t / 10.0, 10, 16384), head, 100 + t);
		}

		assertEquals(16, rows.ringX[0], 0.01);
		assertEquals(10, rows.ringZ[0], 0.01);

		for (int i = 0; i <= Rows.RINGS; i++) {
			double way = 18 - rows.ringX[i] + rows.ringZ[i] - 10;
			assertTrue(Math.abs(rows.ringZ[i] - 10) < 0.01 || Math.abs(rows.ringX[i] - 10) < 0.01, "ring " + i + " is beside the way");
			assertEquals(i == Rows.RINGS ? length : way, way, 0.01);
		}

		// Another life with its number starts straight again, and one that rests stays as it lies.
		rows.follow(at(2, 18, 10, 16384), head, 181);
		assertEquals(10, rows.ringZ[Rows.RINGS], 1e-6);
		rows.follow(at(2, 18, 10, 0), head, 90_000);
		assertEquals(10, rows.ringZ[Rows.RINGS], 1e-6);
		assertEquals(1, rows.count());
	}

	@Test
	void eachRingFacesTheOneBeforeIt() {
		Rows rows = new Rows();
		HerdMesh.Kind head = head();
		SectionFrame.Creature r = at(1, 0, 0, 49152);
		Herd.Flock to = new Herd.Flock();
		// Heads west, so the row lies east; ground from tile 20 on is not there yet.
		rows.add(rows.follow(r, head, 1), r, head, 0, 0, (x, z) -> x < 20 ? 7 : -1, to);
		Herd herd = new Herd();
		herd.begin();
		herd.add(to, 0, 0, 0, Double.MAX_VALUE, true);
		java.nio.IntBuffer out = herd.lay();
		assertTrue(herd.count() > 10 && herd.count() < Rows.RINGS, "" + herd.count());

		for (int i = 0; i < herd.count(); i++) {
			assertEquals(1.5 * Math.PI, (Float.intBitsToFloat(out.get(i * Herd.STRIDE + 4)) + 2 * Math.PI) % (2 * Math.PI), 1e-3);
			assertEquals(7, out.get(i * Herd.STRIDE + 11));
		}
	}
}
