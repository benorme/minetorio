package dev.throughput.world;

import dev.throughput.Throughput;
import net.minecraft.core.registries.Registries;
import net.minecraft.resources.ResourceKey;
import net.minecraft.world.level.Level;

/**
 * Sim surface {@code n} is the dimension {@code throughput:surface_n}. The pool
 * is fixed because dimensions are data-driven: to grow it, add
 * {@code data/throughput/dimension/surface_<n>.json} and raise {@link #POOL}.
 */
public final class Surfaces {
	public static final int POOL = 16;
	/** Y of the ground block; parts stand one above. */
	public static final int GROUND_Y = 64;
	public static final int PART_Y = GROUND_Y + 1;
	private static final String PREFIX = "surface_";

	private Surfaces() {
	}

	public static ResourceKey<Level> dimension(int surface) {
		return ResourceKey.create(Registries.DIMENSION, Throughput.id(PREFIX + surface));
	}

	/** -1 when the level is not a sim surface. */
	public static int of(Level level) {
		for (int i = 0; i < POOL; i++) {
			if (level.dimension().equals(dimension(i))) {
				return i;
			}
		}

		return -1;
	}
}
