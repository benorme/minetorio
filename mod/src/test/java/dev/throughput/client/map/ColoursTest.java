package dev.throughput.client.map;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertSame;
import static org.junit.jupiter.api.Assertions.assertTrue;

import dev.throughput.nat.Layout;
import dev.throughput.nat.Protos;
import dev.throughput.world.FieldBlock;
import dev.throughput.world.Ground;
import dev.throughput.world.Look;
import java.awt.Color;
import java.awt.image.BufferedImage;
import java.io.IOException;
import java.io.InputStream;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import javax.imageio.ImageIO;
import net.minecraft.SharedConstants;
import net.minecraft.server.Bootstrap;
import net.minecraft.world.level.material.MapColor;
import org.jspecify.annotations.Nullable;
import org.junit.jupiter.api.Test;

class ColoursTest {
	static {
		SharedConstants.tryDetectVersion();
		Bootstrap.bootStrap();
	}

	private static final int N = Layout.CHUNK;
	/** Eyes: all colours, no red, no green (Machado and others, 2009). */
	private static final double[][] EYES = {{1, 0, 0, 0, 1, 0, 0, 0, 1},
			{.152286, 1.052583, -.204868, .114503, .786281, .099216, -.003882, -.048116, 1.051998},
			{.367322, .860646, -.227968, .280085, .672501, .047413, -.011820, .042940, .968881}};

	/** In CIE Lab, where equal steps look equally far apart; 2 is just seen, 10 is seen at a glance. */
	private static double[] lab(int rgb, double[] eye) {
		double[] c = new double[3];

		for (int i = 0; i < 3; i++) {
			double v = (rgb >> 16 - 8 * i & 255) / 255.0;
			c[i] = v <= .04045 ? v / 12.92 : Math.pow((v + .055) / 1.055, 2.4);
		}

		double[] s = new double[3];

		for (int i = 0; i < 3; i++) {
			s[i] = Math.clamp(eye[3 * i] * c[0] + eye[3 * i + 1] * c[1] + eye[3 * i + 2] * c[2], 0, 1);
		}

		double x = bent((.4124 * s[0] + .3576 * s[1] + .1805 * s[2]) / .9505);
		double y = bent(.2126 * s[0] + .7152 * s[1] + .0722 * s[2]);
		double z = bent((.0193 * s[0] + .1192 * s[1] + .9505 * s[2]) / 1.089);
		return new double[] {116 * y - 16, 500 * (x - y), 200 * (y - z)};
	}

	private static double bent(double t) {
		return t > .008856 ? Math.cbrt(t) : 7.787 * t + 16 / 116.0;
	}

	/** For whichever eyes they are nearest. */
	private static double apart(int a, int b) {
		double least = Double.MAX_VALUE;

		for (double[] eye : EYES) {
			double[] p = lab(a, eye);
			double[] q = lab(b, eye);
			least = Math.min(least, Math.sqrt((p[0] - q[0]) * (p[0] - q[0]) + (p[1] - q[1]) * (p[1] - q[1]) + (p[2] - q[2]) * (p[2] - q[2])));
		}

		return least;
	}

	private static int rgb(byte dot) {
		return Colours.argb(dot) & 0xFFFFFF;
	}

	/** All land that ore can lie on, in the factory's worlds and in the game's own. */
	private static Map<String, Integer> grounds() {
		Map<String, Integer> out = new TreeMap<>();

		for (String name : Ground.names()) {
			Protos.TileProto t = new Protos.TileProto(name, Layout.GROUND_SOIL, null);

			// A name for water that is told to be soil becomes other ground.
			if (Ground.of(t) == Ground.named(name)) {
				out.put(name, rgb(Colours.ground(t)));
			}
		}

		for (FieldBlock.Base b : FieldBlock.Base.values()) {
			for (MapColor.Brightness l : new MapColor.Brightness[] {MapColor.Brightness.LOW, MapColor.Brightness.NORMAL, MapColor.Brightness.HIGH}) {
				out.put(b + " " + l, Colours.color(b.block.defaultBlockState()).calculateARGBColor(l) & 0xFFFFFF);
			}
		}

		return out;
	}

	/** A field alone in the middle of a chunk of one ground. */
	private static byte rim(byte ore) {
		byte[] dots = new byte[N * N];
		Arrays.fill(dots, Colours.ground(new Protos.TileProto("sand-1", Layout.GROUND_SAND, null)));
		dots[5 * N + 5] = ore;
		return drawn(dots, null)[5 * N + 5];
	}

	@Test
	void everyOreIsSeenOnEveryGround() {
		Map<String, Integer> grounds = grounds();
		assertTrue(grounds.size() > 60, "all grounds: " + grounds.size());

		for (String ore : Colours.ORES.keySet()) {
			byte dot = Colours.ore(ore);
			int fill = rgb(dot);
			int rim = rgb(rim(dot));
			assertTrue(apart(fill, rim) >= 30, ore + " and its rim: " + apart(fill, rim));
			grounds.forEach((name, g) -> assertTrue(apart(fill, g) >= 14 || apart(rim, g) >= 14,
					String.format("%s on %s: %.1f, its rim %.1f", ore, name, apart(fill, g), apart(rim, g))));
		}
	}

	/** Water of the factory's worlds and of the game's, shallow and deep, and ice, which is a lake in winter. */
	@Test
	void ironIsNoPond() {
		List<Integer> water = new ArrayList<>();

		for (String name : List.of("water", "deepwater", "wetland-", "gleba-deep-lake", "oil-ocean-shallow", "ammoniacal-ocean", "brash-ice")) {
			water.add(rgb(Colours.ground(new Protos.TileProto(name, Layout.GROUND_WATER, null))));
		}

		for (MapColor m : List.of(MapColor.WATER, MapColor.ICE)) {
			for (MapColor.Brightness l : MapColor.Brightness.values()) {
				water.add(m.calculateARGBColor(l) & 0xFFFFFF);
			}
		}

		water.forEach(w -> assertTrue(apart(Colours.ORES.get("iron-ore"), w) >= 25, String.format("%06x: %.1f", w, apart(Colours.ORES.get("iron-ore"), w))));
	}

	@Test
	void noOreIsTakenForAnother() {
		for (String a : Colours.ORES.keySet()) {
			for (String b : Colours.ORES.keySet()) {
				double d = apart(Colours.ORES.get(a), Colours.ORES.get(b));
				assertTrue(a.equals(b) || d >= 17, a + " and " + b + ": " + d);
			}
		}
	}

	/** What is on the map has the hue of a good part of what lies on the ground. */
	@Test
	void theColourIsInTheDrawing() throws IOException {
		for (Map.Entry<String, Integer> e : Colours.ORES.entrySet()) {
			BufferedImage drawn;

			try (InputStream in = ColoursTest.class.getResourceAsStream("/assets/throughput/textures/block/laid/" + e.getKey() + "_sheet.png")) {
				assertNotNull(in, e.getKey());
				drawn = ImageIO.read(in);
			}

			int all = 0;
			int like = 0;

			for (int y = drawn.getHeight() / 2; y < drawn.getHeight(); y++) {
				for (int x = drawn.getWidth() * 2 / 3; x < drawn.getWidth(); x++) {
					int c = drawn.getRGB(x, y);
					all += c >>> 24 > 0 ? 1 : 0;
					like += c >>> 24 > 0 && Math.abs(Math.IEEEremainder(hue(c) - hue(e.getValue()), 1)) < 20 / 360.0 ? 1 : 0;
				}
			}

			assertTrue(like > all / 12, e.getKey() + ": " + like + " of " + all);
		}
	}

	private static float hue(int c) {
		return Color.RGBtoHSB(c >> 16 & 255, c >> 8 & 255, c & 255, null)[0];
	}

	@Test
	void aFieldHasOneRimOverTwoChunks() {
		byte ground = Colours.ground(new Protos.TileProto("grass-1", Layout.GROUND_TURF, null));
		byte iron = Colours.ore("iron-ore");
		byte edge = rim(iron);
		byte[] west = new byte[N * N];
		byte[] east = new byte[N * N];
		Arrays.fill(west, ground);
		Arrays.fill(east, ground);

		for (int z = 10; z < 20; z++) {
			for (int x = 0; x < 5; x++) {
				west[z * N + N - 1 - x] = iron;
				east[z * N + x] = z < 15 ? iron : ground;
			}
		}

		byte[] w = drawn(west, east);
		byte[][] nine = new byte[9][];
		nine[3] = west;
		nine[4] = east;
		byte[] e = Colours.drawn(nine);
		assertEquals(iron, w[12 * N + N - 1], "it goes on next door");
		assertEquals(iron, e[12 * N], "and comes from there");
		assertEquals(edge, w[17 * N + N - 1], "here it ends with the chunk");
		assertEquals(edge, w[10 * N + N - 3], "above");
		assertEquals(edge, w[12 * N + N - 5], "to the west");
		assertEquals(iron, w[12 * N + N - 4], "one tile wide");
		assertEquals(ground, w[9 * N + N - 3], "and not outside");
		assertEquals(iron, drawn(west, null)[17 * N + N - 1], "nothing is known of what is next door");
		assertTrue(Colours.reaches(west, 1, 0) && Colours.reaches(east, -1, 0) && !Colours.reaches(west, -1, 0) && !Colours.reaches(west, 0, -1) && !Colours.reaches(west, 1, 1));

		byte[] bare = new byte[N * N];
		assertSame(bare, drawn(bare, null), "nothing to do, nothing made");
	}

	private static byte[] drawn(byte[] dots, byte @Nullable [] east) {
		byte[][] nine = new byte[9][];
		nine[4] = dots;
		nine[5] = east;
		return Colours.drawn(nine);
	}

	/** A well is one tile, and a mark of five is drawn there, over a corner of four chunks as well. */
	@Test
	void aWellIsMoreThanADot() {
		Map<String, Integer> grounds = grounds();

		for (String name : Colours.WELLS.keySet()) {
			byte well = Colours.ore(name);
			byte ground = Colours.ground(new Protos.TileProto("sand-1", Layout.GROUND_SAND, null));
			byte[][] four = new byte[4][N * N];

			for (byte[] f : four) {
				Arrays.fill(f, ground);
			}

			// The last tile of the first, so that the mark lies on all four.
			four[0][N * N - 1] = well;
			four[1][(N - 1) * N] = Colours.machine(Look.plain());
			StringBuilder seen = new StringBuilder();

			for (int z = -2; z <= 2; z++) {
				for (int x = -2; x <= 2; x++) {
					int cx = x > 0 ? 1 : 0;
					int cz = z > 0 ? 1 : 0;
					byte[][] nine = new byte[9][];

					for (int k = 0; k < 4; k++) {
						nine[4 + k % 2 - cx + 3 * (k / 2 - cz)] = four[k];
					}

					byte dot = Colours.drawn(nine)[Math.floorMod(N - 1 + z, N) * N + Math.floorMod(N - 1 + x, N)];
					seen.append(dot == well ? 'o' : dot == ground ? '.' : dot == Colours.machine(Look.plain()) ? 'M' : '#');
				}
			}

			assertEquals(".###." + "#ooo#" + "#ooM#" + "#ooo#" + ".###.", seen.toString(), name);
			int middle = Colours.WELLS.get(name)[0];
			int ring = Colours.WELLS.get(name)[1];
			assertTrue(apart(middle, ring) >= 30, name + " and its ring: " + apart(middle, ring));
			grounds.forEach((on, g) -> assertTrue(Math.max(apart(middle, g), apart(ring, g)) >= 20,
					String.format("%s on %s: %.1f, its ring %.1f", name, on, apart(middle, g), apart(ring, g))));
		}
	}
}
