package dev.throughput.client.render;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

import com.google.gson.JsonObject;
import com.google.gson.JsonParser;
import dev.throughput.nat.ChunkData;
import dev.throughput.nat.Layout;
import dev.throughput.world.Scale;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import net.minecraft.SharedConstants;
import net.minecraft.server.Bootstrap;
import org.junit.jupiter.api.Test;

/** Where the cables of a chunk hang. */
class WiresTest {
	static {
		SharedConstants.tryDetectVersion();
		Bootstrap.bootStrap();
	}

	private static final Path ASSETS = Path.of("src/main/resources/assets/throughput");
	/** The least room between two wires, in blocks: twice as wide as one is. */
	private static final double ROOM = 0.08;

	private static JsonObject read(String name) throws IOException {
		return JsonParser.parseString(Files.readString(ASSETS.resolve(name + ".json"))).getAsJsonObject();
	}

	private static TpModel model(String name) throws IOException {
		JsonObject wires = read("wires");
		return TpModel.parse(read("tpmodels/" + name), wires.has(name) ? wires.getAsJsonObject(name) : null);
	}

	/** Between two of a kind, in every direction and at every length, no wire lies in another, and copper is above red and red above green. */
	@Test
	void threeWiresHangSideBySide() throws IOException {
		for (String name : new String[] {"small-electric-pole", "medium-electric-pole", "big-electric-pole", "substation"}) {
			TpModel m = model(name);

			for (int turn = 0; turn < 48; turn++) {
				for (int span = 4; span <= 60; span += 7) {
					sideBySide(name, m, 0, Math.cos(turn * Math.PI / 24) * span, Math.sin(turn * Math.PI / 24) * span, Layout.WIRE_COPPER, true);
				}
			}
		}
	}

	/** Combinators in a row, side by side and one behind the other: red and green. */
	@Test
	void redAndGreenHangSideBySideAtClamps() throws IOException {
		for (String name : new String[] {"arithmetic-combinator", "decider-combinator", "selector-combinator", "constant-combinator", "power-switch"}) {
			TpModel m = model(name);

			for (int dir = 0; dir < 16; dir += 4) {
				for (double[] to : new double[][] {{6, 0}, {0, 8}, {-14, 0}, {0, -18}}) {
					sideBySide(name, m, dir, to[0], to[1], Layout.WIRE_RED, false);
				}
			}
		}
	}

	private static void sideBySide(String name, TpModel m, int dir, double x, double z, int first, boolean stacked) {
		double span = Math.hypot(x, z);
		double[][][] at = new double[3][][];

		for (int c = first; c < 3; c++) {
			double[] a = Wires.meets(m, m.w(), m.h(), dir, 0, 64, 0, 0, c, x, z);
			double[] b = Wires.meets(m, m.w(), m.h(), dir, x, 64, z, 0, c, 0, 0);
			double sag = Wires.sag(a, b, c, 64);
			at[c] = new double[33][];

			for (int i = 0; i <= 32; i++) {
				at[c][i] = Wires.point(a, b, sag, i / 32.0);
				assertTrue(at[c][i][1] > 64, name + " touches the ground");
			}
		}

		for (int c = first; c < 2; c++) {
			for (int i = 0; i <= 32; i++) {
				double[] p = at[c][i];
				String where = name + " " + dir + " to " + x + " " + z + ", wires " + c + " and " + (c + 1) + " at " + i;
				double least = Double.MAX_VALUE;

				// Across the run, as one sees it from anywhere along the wire.
				for (double[] q : at[c + 1]) {
					double dx = p[0] - q[0];
					double dy = p[1] - q[1];
					double dz = p[2] - q[2];
					least = Math.min(least, Math.sqrt(dx * dx + dy * dy + dz * dz));
				}

				assertTrue(least > ROOM, where + ": " + least + " of " + span);
				assertTrue(!stacked || p[1] > at[c + 1][i][1], where + ": the order from the top");
			}
		}
	}

	/** At the poles, each at the insulator that faces the other one, so that none goes through the mast. */
	@Test
	void theInsulatorThatFacesTheOtherPole() throws IOException {
		TpModel m = model("medium-electric-pole");
		// An insulator is 12 pixels from the middle, and a pixel is a sixteenth of a block.
		assertEquals(0.75, Wires.meets(m, 1, 1, 0, 0, 64, 0, 0, Layout.WIRE_RED, 10, 0)[0], 1e-6);
		assertEquals(-0.75, Wires.meets(m, 1, 1, 0, 0, 64, 0, 0, Layout.WIRE_RED, -10, 1)[0], 1e-6);
		// Past the mast on the same side at both ends.
		assertEquals(0.75, Wires.meets(m, 1, 1, 0, 0, 64, 0, 0, Layout.WIRE_RED, 0, 10)[0], 1e-6);
		assertEquals(0.75, Wires.meets(m, 1, 1, 0, 0, 64, 0, 0, Layout.WIRE_RED, 0, -10)[0], 1e-6);
		assertEquals(64 + 151 / 16.0, Wires.meets(m, 1, 1, 0, 0, 64, 0, 0, Layout.WIRE_COPPER, 0, 10)[1], 1e-6);
	}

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
