package dev.throughput.client.map;

import dev.throughput.nat.Layout;
import dev.throughput.nat.Protos;
import dev.throughput.world.FieldBlock;
import dev.throughput.world.Ground;
import dev.throughput.world.Look;
import dev.throughput.world.ModelInfo;
import dev.throughput.world.PartBlock;
import java.util.HashMap;
import java.util.Map;
import net.minecraft.core.BlockPos;
import net.minecraft.world.level.EmptyBlockGetter;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.material.MapColor;
import org.jspecify.annotations.Nullable;

/**
 * The colours of our maps, no more than 256, so that a dot is one byte. They come from the
 * blocks the ground is made of and from the tones of the models. Any thread.
 */
final class Colours {
	/** Land that nobody has seen, and where there is none. */
	static final byte UNSEEN = 0;
	static final byte NOTHING = 1;
	/** The crown of a tree. */
	static final byte TREE = 2;
	private static final int[] TABLE = new int[256];
	private static final boolean[] BUILT = new boolean[256];
	private static final Map<Integer, Byte> KNOWN = new HashMap<>();
	private static final boolean[] LANDS = new boolean[256];
	/** For the colour of an ore, that of the rim of its field. */
	private static final byte[] RIMS = new byte[256];
	private static final int LIGHT_RIM = 0x6A6F77;
	/**
	 * Of each ore the colour that its drawing on the ground is known by, stronger, so that no ground comes near it: the
	 * grey blue of iron's plates and the orange of copper's nodules. The mean of a drawing is brown for both.
	 */
	static final Map<String, Integer> ORES = Map.of("iron-ore", 0x8FA3BD, "copper-ore", 0xE8782E, "coal", 0x101114, "stone", 0xC6BEA4,
			"uranium-ore", 0x35C46A, "tungsten-ore", 0x5B6CC4, "calcite", 0xF6F1E6, "scrap", 0xB25226);
	/** Of what wells up, the middle of its mark and the ring round it. Oil is as black as coal, so its ring has the brown of the tar at its edge, stronger. */
	static final Map<String, int[]> WELLS = Map.of("crude-oil", new int[] {0x100F0E, 0xD99A3A}, "sulfuric-acid-geyser", new int[] {0xE0C22E, 0x514611},
			"lithium-brine", new int[] {0x25B4C8, 0x0D4148}, "fluorine-vent", new int[] {0xA070E8, 0x3A2854});
	/** For the colour of a well, that of its ring; and how far that is from the middle. */
	private static final byte[] RINGS = new byte[256];
	private static final int WELL = 2;
	/** Land lies back behind what stands on it: so much of its light, and so far towards grey. */
	private static final float LAND = 0.6f;
	private static final float GREY = 0.25f;

	static {
		of(0x15171A);
		of(0x07070C);
		of(0x2E4A26);
		// Before the table is full.
		ORES.keySet().forEach(Colours::ore);
		WELLS.keySet().forEach(Colours::ore);
	}

	private Colours() {
	}

	static int argb(byte dot) {
		return 0xFF000000 | TABLE[dot & 255];
	}

	private static synchronized byte of(int rgb) {
		Byte found = KNOWN.get(rgb);

		if (found == null && KNOWN.size() == TABLE.length) {
			int best = 0;

			for (int i = 1; i < TABLE.length; i++) {
				best = distance(TABLE[i], rgb) < distance(TABLE[best], rgb) ? i : best;
			}

			found = (byte) best;
		} else if (found == null) {
			found = (byte) KNOWN.size();
			TABLE[KNOWN.size()] = rgb;
			KNOWN.put(rgb, found);
		}

		return found;
	}

	private static int distance(int a, int b) {
		int sum = 0;

		for (int at = 0; at < 24; at += 8) {
			int d = (a >> at & 255) - (b >> at & 255);
			sum += d * d;
		}

		return sum;
	}

	private static int times(int rgb, float by) {
		return (int) Math.min(255, (rgb >> 16 & 255) * by) << 16 | (int) Math.min(255, (rgb >> 8 & 255) * by) << 8 | (int) Math.min(255, (rgb & 255) * by);
	}

	/** Lighter than it is, the more so the darker: machines are dark, and a map is small. */
	static byte machine(Look look) {
		int most = Math.max(1, Math.max(look.tone() >> 16 & 255, Math.max(look.tone() >> 8 & 255, look.tone() & 255)));
		byte dot = of(times(look.tone(), (float) Math.sqrt(255.0 / most)));
		BUILT[dot & 255] = true;
		return dot;
	}

	/** Of a tile of ore or a well, before {@link #drawn}. */
	static byte ore(String resource) {
		int[] well = WELLS.get(resource);

		if (well != null) {
			byte dot = of(well[0]);
			RINGS[dot & 255] = of(well[1]);
			return dot;
		}

		Integer own = ORES.get(resource);
		ModelInfo m = own == null ? ModelInfo.of(resource) : null;

		if (own == null) {
			return machine(m == null ? Look.plain() : m.look());
		}

		byte dot = of(own);
		// Round what is black already it is lighter.
		RIMS[dot & 255] = of(resource.equals("coal") ? LIGHT_RIM : times(own, 0.36f));
		return dot;
	}

	/**
	 * The dots of a chunk as they are drawn. Round each field of ore, inside of it, runs a rim one tile wide, and a well has a mark
	 * of five tiles, or it would be a single dot. {@code nine} are the dots of this chunk in the middle of those round it, row by row,
	 * null where they are not known; there, and against what is built, a field has no rim.
	 */
	static byte[] drawn(byte @Nullable [][] nine) {
		byte[] own = nine[4];
		byte[] out = own;

		for (int i = 0; i < own.length; i++) {
			int x = i % Layout.CHUNK;
			int z = i / Layout.CHUNK;
			byte rim = RIMS[own[i] & 255];

			if (rim != 0 && (ends(own[i], at(nine, x, z - 1)) || ends(own[i], at(nine, x + 1, z)) || ends(own[i], at(nine, x, z + 1)) || ends(own[i], at(nine, x - 1, z)))) {
				out = out == own ? own.clone() : out;
				out[i] = rim;
			}
		}

		for (int z = -WELL; z < Layout.CHUNK + WELL; z++) {
			for (int x = -WELL; x < Layout.CHUNK + WELL; x++) {
				byte well = at(nine, x, z);

				if (RINGS[well & 255] != 0) {
					out = out == own ? own.clone() : out;
					mark(own, out, well, x, z);
				}
			}
		}

		return out;
	}

	private static void mark(byte[] own, byte[] out, byte well, int x, int z) {
		for (int oz = Math.max(0, z - WELL); oz <= Math.min(Layout.CHUNK - 1, z + WELL); oz++) {
			for (int ox = Math.max(0, x - WELL); ox <= Math.min(Layout.CHUNK - 1, x + WELL); ox++) {
				int dx = Math.abs(ox - x);
				int dz = Math.abs(oz - z);
				int i = oz * Layout.CHUNK + ox;
				boolean bare = LANDS[own[i] & 255] || RIMS[own[i] & 255] != 0 || own[i] == TREE;
				boolean ring = dx == WELL || dz == WELL;

				// The ring of one does not cut into the next.
				if (bare && dx + dz < 2 * WELL && !(ring && RINGS[out[i] & 255] != 0)) {
					out[i] = ring ? RINGS[well & 255] : well;
				}
			}
		}
	}

	private static byte at(byte @Nullable [][] nine, int x, int z) {
		byte[] in = nine[(z + Layout.CHUNK) / Layout.CHUNK * 3 + (x + Layout.CHUNK) / Layout.CHUNK];
		return in == null ? UNSEEN : in[Math.floorMod(z, Layout.CHUNK) * Layout.CHUNK + Math.floorMod(x, Layout.CHUNK)];
	}

	private static boolean ends(byte ore, byte next) {
		return next != ore && (LANDS[next & 255] || RIMS[next & 255] != 0);
	}

	/** Whether a chunk has ore or a well so near to the side or corner {@code dx}, {@code dz} that what is drawn beyond hangs on it, or it on that. */
	static boolean reaches(byte @Nullable [] dots, int dx, int dz) {
		for (int z = dz > 0 ? Layout.CHUNK - WELL : 0; dots != null && z < (dz < 0 ? WELL : Layout.CHUNK); z++) {
			for (int x = dx > 0 ? Layout.CHUNK - WELL : 0; x < (dx < 0 ? WELL : Layout.CHUNK); x++) {
				int dot = dots[z * Layout.CHUNK + x] & 255;

				if (RIMS[dot] != 0 || RINGS[dot] != 0) {
					return true;
				}
			}
		}

		return false;
	}

	/** Of a rock, a cliff or a ruin, which lies back with the land. */
	static byte wild(Look look) {
		return of(look.tone());
	}

	/** Of many tiles in one dot: what was built counts three times as much as the land it stands on, or a belt would be gone from far away, and a well too; ore twice. */
	static int weight(byte dot) {
		return BUILT[dot & 255] || RINGS[dot & 255] != 0 ? 3 : RIMS[dot & 255] != 0 ? 2 : 1;
	}

	private static byte land(int rgb) {
		byte dot = of(rgb);
		LANDS[dot & 255] = true;
		return dot;
	}

	private static byte land(int rgb, float by) {
		int grey = ((rgb >> 16 & 255) + (rgb >> 8 & 255) + (rgb & 255)) / 3;
		return land(times(rgb, by * (1 - GREY)) + times(grey << 16 | grey << 8 | grey, by * GREY));
	}

	/** Of the blocks a kind of ground is mixed from, the mean. */
	static byte ground(Protos.TileProto tile) {
		Ground g = Ground.of(tile);

		if (g.form() == Ground.Form.NONE) {
			return NOTHING;
		}

		if (g.laid() != null) {
			return land(color(g.laid()).col, g.form() == Ground.Form.DEEP ? LAND * 0.8f : LAND);
		}

		int[] sum = new int[3];

		for (BlockState s : g.top()) {
			int c = color(s).col;
			sum[0] += c >> 16 & 255;
			sum[1] += c >> 8 & 255;
			sum[2] += c & 255;
		}

		int n = g.top().length;
		return land(sum[0] / n << 16 | sum[1] / n << 8 | sum[2] / n, g.form() == Ground.Form.DEEP ? LAND * 0.8f : LAND);
	}

	static MapColor color(BlockState s) {
		return s.getMapColor(EmptyBlockGetter.INSTANCE, BlockPos.ZERO);
	}

	/** As the game's own maps have it. */
	static byte block(BlockState s, MapColor.Brightness light) {
		return s.getBlock() instanceof FieldBlock f ? ore(f.ore.resource)
				: s.hasProperty(PartBlock.LOOK) ? machine(s.getValue(PartBlock.LOOK)) : land(color(s).calculateARGBColor(light) & 0xFFFFFF);
	}
}
