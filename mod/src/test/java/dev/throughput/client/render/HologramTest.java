package dev.throughput.client.render;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.joml.Matrix4f;
import org.joml.Vector3f;
import org.junit.jupiter.api.Test;

class HologramTest {
	private static final float EYE = 1.62f;

	private static float[][] sizes() {
		// Top, width and depth in blocks: a belt, an arm, an underground belt, a refinery, a silo.
		return new float[][] {{0.6f, 2, 2}, {3, 2, 2}, {2.2f, 2, 2}, {9, 10, 10}, {12, 18, 18}};
	}

	/** From every side, from as near as one builds to as far as one can: broad to the eye, and pointing where it should. */
	@Test
	void anArrowIsSeenFromAllSides() {
		for (float[] size : sizes()) {
			for (int arrow = 0; arrow < 16; arrow += 4) {
				for (int side = 0; side < 32; side++) {
					for (double off = 3; off <= 9; off += 1.5) {
						double from = size[1] / 2 + off;
						double x = Math.sin(side * Math.PI / 16) * from;
						double z = -Math.cos(side * Math.PI / 16) * from;
						Matrix4f at = Hologram.place(arrow, size[0], size[1], size[2], x, EYE, z);
						Vector3f middle = at.transformPosition(new Vector3f());
						Vector3f up = at.transformDirection(new Vector3f(0, 1, 0)).normalize();
						Vector3f sight = new Vector3f((float) x, EYE, (float) z).sub(middle).normalize();
						String what = "arrow " + arrow + " of a shape " + size[0] + " high from side " + side + ", " + off + " blocks off";
						assertTrue(up.dot(sight) > Math.sin(Math.toRadians(38)), what + " is seen at " + Math.toDegrees(Math.asin(up.dot(sight))));
						Vector3f way = at.transformDirection(new Vector3f(0, 0, -1)).normalize();
						double turn = arrow * Math.PI / 8;
						assertTrue(way.x * Math.sin(turn) - way.z * Math.cos(turn) > 0.5, what + " points along " + way);
					}
				}
			}
		}
	}

	@Test
	void itStaysOverWhatIsLowAndBeforeWhatIsTall() {
		Matrix4f belt = Hologram.place(4, 0.6f, 2, 2, 0, EYE, 5);

		for (float z : new float[] {-0.72f, 0.66f}) {
			for (float x : new float[] {-0.56f, 0.56f}) {
				assertTrue(belt.transformPosition(new Vector3f(x, 0, z)).y > 0.6f, "no corner sinks into the belt");
			}
		}

		Vector3f refinery = Hologram.place(0, 9, 10, 10, 0, EYE, 12).transformPosition(new Vector3f());
		assertTrue(refinery.z < -5, "outside the edge it points over, at " + refinery);
		assertTrue(Hologram.place(0, 9, 10, 10, 0, EYE, 12).getScale(new Vector3f()).x > 3, "and as large as the machine is wide");
		// Somebody stands right there: it lies on the other side of the edge.
		assertTrue(Hologram.place(8, 9, 10, 10, 0, EYE, 6.2).transformPosition(new Vector3f()).z < 5);
		assertEquals(1.15f, Hologram.place(0, 3, 2, 2, 0, EYE, 5).getScale(new Vector3f()).x, 1e-3);
	}
}
