package dev.throughput.nat;

import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.function.BiFunction;
import org.jspecify.annotations.Nullable;

/** The core's prototype tables, read once per world. Row index is the id. */
public final class Protos {
	public record TileProto(String name, int ground) {
	}

	/** {@code places} is the entity it builds, or -1. */
	public record ItemProto(String name, int stackSize, int places, int flags) {
		public boolean is(int flag) {
			return (this.flags & flag) != 0;
		}
	}

	/** {@code entityClass} is a {@code Layout.CLASS_*}; {@code variant} a {@code Layout.BELT_*} for belts. */
	public record EntityProto(String name, int w, int h, int height, int flags, int entityClass, int moduleSlots, long categories,
			int variant, int filterSlots) {
		public EntityProto(String name, int w, int h, int height, int flags, int entityClass, int moduleSlots, long categories) {
			this(name, w, h, height, flags, entityClass, moduleSlots, categories, 0, 0);
		}

		public boolean is(int flag) {
			return (this.flags & flag) != 0;
		}

		public boolean makes(RecipeProto r) {
			return (this.categories & r.categories()) != 0;
		}
	}

	/** Temperatures in 1/1000 degree. */
	public record FluidProto(String name, int defaultTemp, int maxTemp) {
	}

	/** Amounts are whole items, or 1/65536 units of fluid. */
	public record RecipePart(boolean fluid, int id, long min, long max, double chance) {
	}

	/** {@code ticks} is at crafting speed 1. */
	public record RecipeProto(String name, long categories, int ticks, boolean enabled, boolean hidden, List<RecipePart> in,
			List<RecipePart> out) {
	}

	/** {@code power} is a multiplier in basis points; {@code next} is -1 for the best. */
	public record QualityProto(String name, int level, int power, int next) {
	}

	public record SurfaceProto(String name, int spawnX, int spawnZ) {
	}

	/** {@code item} is what mining yields first, or -1. */
	public record ResourceProto(String name, int item, boolean infinite) {
	}

	/** {@code players} stays empty until the core knows who is on which force. */
	public record ForceProto(String name, List<Integer> players) {
	}

	public record Pack(int item, int count) {
	}

	/** {@code ticks} and {@code packs} are per unit, at lab speed 1. */
	public record TechProto(String name, int maxLevel, int ticks, List<Pack> packs) {
	}

	public final List<TileProto> tiles;
	public final List<ItemProto> items;
	public final List<EntityProto> entities;
	public final List<SurfaceProto> surfaces;
	public final List<FluidProto> fluids;
	public final List<RecipeProto> recipes;
	public final List<QualityProto> qualities;
	public final List<ResourceProto> resources;
	public final List<TechProto> techs;
	public final List<ForceProto> forces;
	private final Map<String, Integer> itemIds = new HashMap<>();
	/** The ordinary quality, which items do not mention. */
	public final int baseQuality;

	public Protos(NativeWorld w) {
		this.tiles = rows(w.protoTable(Layout.TABLE_TILES), (n, s) -> new TileProto(n, u8(s, 0)));
		this.items = rows(w.protoTable(Layout.TABLE_ITEMS), (n, s) -> new ItemProto(n, s.get(Layout.I32, 0), id16(s, 4), u8(s, 6)));
		this.entities = rows(w.protoTable(Layout.TABLE_ENTITIES), (n, s) -> new EntityProto(n, u8(s, 0), u8(s, 1), u8(s, 2), u8(s, 3), u8(s, 4),
				Short.toUnsignedInt(s.get(Layout.U16, 5)), s.get(Layout.I64, 7), u8(s, 15), Short.toUnsignedInt(s.get(Layout.U16, 16))));
		this.surfaces = rows(w.protoTable(Layout.TABLE_SURFACES), (n, s) -> new SurfaceProto(n, s.get(Layout.I32, 0), s.get(Layout.I32, 4)));
		this.fluids = rows(w.protoTable(Layout.TABLE_FLUIDS), (n, s) -> new FluidProto(n, s.get(Layout.I32, 0), s.get(Layout.I32, 4)));
		this.recipes = rows(w.protoTable(Layout.TABLE_RECIPES), Protos::recipe);
		this.qualities = rows(w.protoTable(Layout.TABLE_QUALITIES),
				(n, s) -> new QualityProto(n, s.get(Layout.I32, 0), s.get(Layout.I32, 4), u8(s, 8) == 0xFF ? -1 : u8(s, 8)));
		this.resources = rows(w.protoTable(Layout.TABLE_RESOURCES), (n, s) -> new ResourceProto(n, id16(s, 0), (u8(s, 2) & 1) != 0));
		this.techs = rows(w.protoTable(Layout.TABLE_TECHS), (n, s) -> new TechProto(n, s.get(Layout.I32, 0), s.get(Layout.I32, 4), packs(s)));
		this.forces = rows(w.protoTable(Layout.TABLE_FORCES), (n, s) -> {
			Integer[] players = new Integer[Short.toUnsignedInt(s.get(Layout.U16, 0))];

			for (int i = 0; i < players.length; i++) {
				players[i] = Short.toUnsignedInt(s.get(Layout.U16, 2 + i * 2L));
			}

			return new ForceProto(n, List.of(players));
		});

		int base = 0;

		for (int i = 1; i < this.qualities.size(); i++) {
			base = this.qualities.get(i).level() < this.qualities.get(base).level() ? i : base;
		}

		this.baseQuality = base;

		for (int i = 0; i < this.items.size(); i++) {
			this.itemIds.put(this.items.get(i).name(), i);
		}
	}

	private static int u8(MemorySegment s, long o) {
		return Byte.toUnsignedInt(s.get(ValueLayout.JAVA_BYTE, o));
	}

	private static int id16(MemorySegment s, long o) {
		int id = Short.toUnsignedInt(s.get(Layout.U16, o));
		return id == 0xFFFF ? -1 : id;
	}

	private static RecipeProto recipe(String name, MemorySegment s) {
		int flags = u8(s, 12);
		int in = u8(s, 13);
		int out = u8(s, 14);
		return new RecipeProto(name, s.get(Layout.I64, 0), s.get(Layout.I32, 8), (flags & Layout.RF_ENABLED) != 0,
				(flags & Layout.RF_HIDDEN) != 0, parts(s, 15, in), parts(s, 15 + (long) in * Layout.RECIPE_PART, out));
	}

	private static List<Pack> packs(MemorySegment s) {
		Pack[] packs = new Pack[u8(s, 8)];

		for (int i = 0; i < packs.length; i++) {
			packs[i] = new Pack(id16(s, 9 + i * 6L), s.get(Layout.I32, 11 + i * 6L));
		}

		return List.of(packs);
	}

	private static List<RecipePart> parts(MemorySegment s, long o, int n) {
		RecipePart[] parts = new RecipePart[n];

		for (int i = 0; i < n; i++, o += Layout.RECIPE_PART) {
			parts[i] = new RecipePart(u8(s, o) != 0, id16(s, o + 1), s.get(Layout.I64, o + 3), s.get(Layout.I64, o + 11),
					Short.toUnsignedInt(s.get(Layout.U16, o + 19)) / 65535.0);
		}

		return List.of(parts);
	}

	private static <T> List<T> rows(MemorySegment s, BiFunction<String, MemorySegment, T> row) {
		List<T> out = new ArrayList<>();

		if (s.byteSize() < 4) {
			return List.of();
		}

		long o = 4;

		for (int i = s.get(Layout.I32, 0); i > 0; i--) {
			int len = Short.toUnsignedInt(s.get(Layout.U16, o));
			int nameLen = Short.toUnsignedInt(s.get(Layout.U16, o + 2));
			String name = new String(s.asSlice(o + 4, nameLen).toArray(ValueLayout.JAVA_BYTE), StandardCharsets.UTF_8);
			out.add(row.apply(name, s.asSlice(o + 4 + nameLen, len - 2 - nameLen)));
			o += 2 + len;
		}

		return List.copyOf(out);
	}

	public @Nullable EntityProto entity(int id) {
		return id >= 0 && id < this.entities.size() ? this.entities.get(id) : null;
	}

	public @Nullable ItemProto item(int id) {
		return id >= 0 && id < this.items.size() ? this.items.get(id) : null;
	}

	/** Tiles along the longest side of the largest entity. */
	public int maxSpan() {
		return this.entities.stream().mapToInt(e -> Math.max(e.w(), e.h())).max().orElse(1);
	}

	/** Null names the ordinary quality; -1 when the name is unknown to this world. */
	public int qualityId(@Nullable String name) {
		for (int i = 0; name != null && i < this.qualities.size(); i++) {
			if (this.qualities.get(i).name().equals(name)) {
				return i;
			}
		}

		return name == null ? this.baseQuality : -1;
	}

	/** -1 when the name is unknown to this world. */
	public int itemId(String name) {
		return this.itemIds.getOrDefault(name, -1);
	}
}
