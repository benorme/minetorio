package dev.throughput.world;

import dev.throughput.Throughput;
import dev.throughput.nat.Protos;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import net.minecraft.core.registries.Registries;
import net.minecraft.resources.Identifier;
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
	/** The same surfaces under an open, starry sky. */
	private static final String SPACE = "space_";
	/** Bit per surface that floats in space. Set when a world opens, read by the server only. */
	private static volatile int floating;

	private Surfaces() {
	}

	/** Tells which surfaces are platforms; the others lie on ground. */
	public static void bind(List<Protos.SurfaceProto> surfaces) {
		int bits = 0;

		for (int i = 0; i < Math.min(POOL, surfaces.size()); i++) {
			bits |= floats(surfaces.get(i).name()) ? 1 << i : 0;
		}

		floating = bits;
	}

	/** Whether a surface of this name is a platform in space. */
	static boolean floats(String name) {
		return name.startsWith("platform");
	}

	public static ResourceKey<Level> dimension(int surface) {
		return key((floating >> surface & 1) != 0 ? SPACE : PREFIX, surface);
	}

	private static ResourceKey<Level> key(String prefix, int surface) {
		return ResourceKey.create(Registries.DIMENSION, Identifier.fromNamespaceAndPath(Throughput.MOD_ID, prefix + surface));
	}

	/** -1 when the level is not a sim surface. */
	public static int of(Level level) {
		return BY_KEY.getOrDefault(level.dimension(), -1);
	}

	private static final Map<ResourceKey<Level>, Integer> BY_KEY = new HashMap<>();

	static {
		for (int i = 0; i < POOL; i++) {
			BY_KEY.put(key(PREFIX, i), i);
			BY_KEY.put(key(SPACE, i), i);
		}
	}
}
