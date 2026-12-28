package dev.throughput.client.map;

import dev.throughput.nat.Protos;
import dev.throughput.world.Ground;
import dev.throughput.world.Look;
import dev.throughput.world.PartBlock;
import java.util.HashMap;
import java.util.Map;
import net.minecraft.core.BlockPos;
import net.minecraft.world.level.EmptyBlockGetter;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.material.MapColor;

/**
 * The colours of our maps, no more than 256, so that a dot is one byte. They come from the
 * blocks the ground is made of and from the tones of the models. Any thread.
 */
final class Colours {
	/** Land that nobody has seen, and where there is none. */
	static final byte UNSEEN = 0;
	static final byte NOTHING = 1;
	private static final int[] TABLE = new int[256];
	private static final Map<Integer, Byte> KNOWN = new HashMap<>();
	/** Machines are dark, and a map is small: so much lighter than seen from above. */
	private static final float LIFT = 1.45f;

	static {
		of(0x15171A);
		of(0x07070C);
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

	static byte machine(Look look) {
		return of(times(look.tone(), LIFT));
	}

	/** Of the blocks a kind of ground is mixed from, the mean. */
	static byte ground(Protos.TileProto tile) {
		Ground g = Ground.of(tile);

		if (g.form() == Ground.Form.NONE) {
			return NOTHING;
		}

		if (g.laid() != null) {
			return block(g.laid(), g.form() == Ground.Form.DEEP ? MapColor.Brightness.LOW : MapColor.Brightness.NORMAL);
		}

		int[] sum = new int[3];

		for (BlockState s : g.top()) {
			int c = color(s).col;
			sum[0] += c >> 16 & 255;
			sum[1] += c >> 8 & 255;
			sum[2] += c & 255;
		}

		int n = g.top().length;
		return of(times(sum[0] / n << 16 | sum[1] / n << 8 | sum[2] / n, g.form() == Ground.Form.DEEP ? 0.7f : 0.86f));
	}

	static MapColor color(BlockState s) {
		return s.getMapColor(EmptyBlockGetter.INSTANCE, BlockPos.ZERO);
	}

	/** As the game's own maps have it. */
	static byte block(BlockState s, MapColor.Brightness light) {
		return s.hasProperty(PartBlock.LOOK) ? machine(s.getValue(PartBlock.LOOK)) : of(color(s).calculateARGBColor(light) & 0xFFFFFF);
	}
}
