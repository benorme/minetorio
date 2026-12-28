package dev.throughput.world;

import dev.throughput.Throughput;
import dev.throughput.nat.Protos;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.function.IntPredicate;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import net.minecraft.core.registries.Registries;
import net.minecraft.resources.Identifier;
import net.minecraft.resources.ResourceKey;
import net.minecraft.world.level.Level;

/**
 * Where the surfaces of the sim are. Surface {@code n} is the dimension
 * {@code throughput:surface_n}, a world of its own, unless its name says that it is a
 * sheet: a level of an ordinary dimension, {@code minecraft:overworld@71}, on which
 * somebody has built, or the whole of one, {@code minecraft:overworld}, ground and all
 * ({@link FactoryLand}). The pool of own worlds is fixed because dimensions are
 * data-driven: to grow it, add {@code data/throughput/dimension/surface_<n>.json} and
 * raise {@link #POOL}.
 */
public final class Surfaces {
	public static final int POOL = 16;
	/** The most there can be, sheets included. */
	public static final int MOST = 256;
	/** Y of the ground block in a world of the sim's own; parts stand one above. */
	public static final int GROUND_Y = 64;
	public static final int PART_Y = GROUND_Y + 1;
	private static final String PREFIX = "surface_";
	/** The same surfaces under an open, starry sky. */
	private static final String SPACE = "space_";
	/** The name of a level of an ordinary dimension, as {@link #name} makes it: which dimension, and how high if that is fixed. */
	public static final Pattern SHEET = Pattern.compile("([a-z0-9_.-]+:[a-z0-9_./-]+)(?:@(-?\\d{1,5}))?");

	/** A level of an ordinary dimension that is a surface: machines stand on y. */
	public record Sheet(int surface, ResourceKey<Level> dimension, int y) {
	}

	/**
	 * As the sim's table of surfaces has it. {@code floating} has a bit per surface in space.
	 * {@code sheets} is by surface, null for a world of its own; {@code in} by dimension, highest first.
	 * {@code whole} are the ordinary dimensions that are a surface as they are.
	 */
	private record Table(int floating, Sheet[] sheets, Map<ResourceKey<Level>, List<Sheet>> in, Map<ResourceKey<Level>, Integer> whole) {
	}

	private static final Table NONE = new Table(0, new Sheet[0], Map.of(), Map.of());
	/** Set when a world opens or a surface is made. */
	private static volatile Table table = NONE;

	private Surfaces() {
	}

	/** Reads from their names what and where the surfaces are. */
	public static void bind(List<Protos.SurfaceProto> surfaces) {
		int floating = 0;
		Sheet[] sheets = new Sheet[Math.min(MOST, surfaces.size())];
		Map<ResourceKey<Level>, List<Sheet>> in = new HashMap<>();
		Map<ResourceKey<Level>, Integer> whole = new HashMap<>();

		for (int i = 0; i < sheets.length; i++) {
			Matcher m = SHEET.matcher(surfaces.get(i).name());

			if (m.matches() && m.group(2) == null) {
				whole.putIfAbsent(ResourceKey.create(Registries.DIMENSION, Identifier.parse(m.group(1))), i);
			} else if (m.matches()) {
				sheets[i] = new Sheet(i, ResourceKey.create(Registries.DIMENSION, Identifier.parse(m.group(1))), Integer.parseInt(m.group(2)));
				in.computeIfAbsent(sheets[i].dimension, k -> new ArrayList<>()).add(sheets[i]);
			} else if (i < POOL && floats(surfaces.get(i).name())) {
				floating |= 1 << i;
			}
		}

		in.values().forEach(l -> l.sort(Comparator.comparingInt(Sheet::y).reversed()));
		table = new Table(floating, sheets, Map.copyOf(in), Map.copyOf(whole));
	}

	public static void unbind() {
		table = NONE;
	}

	/** What the surface for a level of an ordinary dimension is called. */
	public static String name(ResourceKey<Level> dimension, int y) {
		return dimension.identifier() + "@" + y;
	}

	/** Whether a surface of this name is a platform in space. */
	static boolean floats(String name) {
		return name.startsWith("platform");
	}

	/** Null for a surface that has a world of its own. */
	public static Sheet sheet(int surface) {
		Table t = table;
		return surface < t.sheets.length ? t.sheets[surface] : null;
	}

	public static ResourceKey<Level> dimension(int surface) {
		Sheet s = sheet(surface);

		for (Map.Entry<ResourceKey<Level>, Integer> w : table.whole.entrySet()) {
			if (w.getValue() == surface) {
				return w.getKey();
			}
		}

		return s != null ? s.dimension : key((table.floating >> surface & 1) != 0 ? SPACE : PREFIX, surface);
	}

	/** Where its machines stand. */
	public static int partY(int surface) {
		Sheet s = sheet(surface);
		return s == null ? PART_Y : s.y;
	}

	private static ResourceKey<Level> key(String prefix, int surface) {
		return ResourceKey.create(Registries.DIMENSION, Identifier.fromNamespaceAndPath(Throughput.MOD_ID, prefix + surface));
	}

	/** The surface that has this level to itself, or -1. */
	public static int of(Level level) {
		return of(level.dimension());
	}

	public static int of(ResourceKey<Level> dimension) {
		Integer pool = BY_KEY.get(dimension);
		return pool != null ? pool : table.whole.getOrDefault(dimension, -1);
	}

	/** The sheets of an ordinary level, highest first; none in a world of the sim's own. */
	public static List<Sheet> in(Level level) {
		Map<ResourceKey<Level>, List<Sheet>> in = table.in;
		return in.isEmpty() ? List.of() : in.getOrDefault(level.dimension(), List.of());
	}

	/** Whether there is anything of the sim's in a level. */
	public static boolean shown(Level level) {
		return of(level) >= 0 || !in(level).isEmpty();
	}

	/**
	 * The surface a block belongs to, or -1. In an ordinary level a tall machine may reach past
	 * the next sheet, so {@code has} tells whether a surface has something on the tile.
	 */
	public static int at(Level level, int y, IntPredicate has) {
		int own = of(level);

		if (own >= 0) {
			return own;
		}

		for (Sheet s : in(level)) {
			if (y >= s.y && y < s.y + Volume.LEVELS && has.test(s.surface)) {
				return s.surface;
			}
		}

		return -1;
	}

	private static final Map<ResourceKey<Level>, Integer> BY_KEY = new HashMap<>();

	static {
		for (int i = 0; i < POOL; i++) {
			BY_KEY.put(key(PREFIX, i), i);
			BY_KEY.put(key(SPACE, i), i);
		}
	}
}
