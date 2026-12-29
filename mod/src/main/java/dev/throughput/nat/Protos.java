package dev.throughput.nat;

import dev.throughput.world.Laid;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.BitSet;
import java.util.Comparator;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.function.BiFunction;
import java.util.stream.IntStream;
import org.jspecify.annotations.Nullable;

/** The core's prototype tables, read once per world. Row index is the id. */
public final class Protos {
	/** {@code art} is what it is drawn as if somebody put it down, or null if it is natural: see {@link Laid}. */
	/** {@code item} is what one gets for taking it up, -1 if nobody has laid it; on a {@code base} there can be a floor as well; {@code next} is it turned. */
	public record TileProto(String name, int ground, @Nullable String art, long mask, int item, boolean base, int next) {
		public TileProto(String name, int ground, @Nullable String art) {
			this(name, ground, art, 0, -1, false, -1);
		}
	}

	/** {@code places} is the entity it builds, or -1; {@code lays} the tile it lays, or -1, and {@code on} the tiles that bear it, {@link Layout#TILE_NONE} for open space. */
	public record ItemProto(String name, int stackSize, int places, int flags, int lays, BitSet on) {
		public ItemProto(String name, int stackSize, int places, int flags) {
			this(name, stackSize, places, flags, -1, new BitSet());
		}

		public boolean is(int flag) {
			return (this.flags & flag) != 0;
		}
	}

	/** {@code kind} is a {@code Layout.AREA_*}. {@code reach} is half a side of the square, or the radius of a range, in 1/256 tile; {@code least} what is too near. */
	public record Area(int kind, int reach, int least) {
		/** Of one of a quality: each level lets a pole supply a tile more on every side. The core's rule, `Prototypes::pole_reach`. */
		public int reach(QualityProto quality) {
			return this.reach + (this.kind == Layout.AREA_POWER ? quality.level() * Layout.FX : 0);
		}
	}

	/**
	 * What reaches beyond a machine's own ground, of one that faces north: where an arm takes from and puts down, from its
	 * middle in 1/256 tile; how many tiles it goes on under the ground at most and which way; and what it does all round it.
	 */
	public record Around(int fromX, int fromZ, int toX, int toZ, int under, int way, List<Area> areas) {
		public static final Around NONE = new Around(0, 0, 0, 0, 0, 0, List.of());

		public boolean arm() {
			return (this.fromX | this.fromZ | this.toX | this.toZ) != 0;
		}

		public @Nullable Area area(int kind) {
			for (Area a : this.areas) {
				if (a.kind() == kind) {
					return a;
				}
			}

			return null;
		}

		static Around read(MemorySegment s, long o) {
			if (s.byteSize() < o + 11) {
				return NONE;
			}

			Area[] areas = new Area[u8(s, o + 10)];

			for (int i = 0; i < areas.length; i++) {
				long a = o + 11 + i * 9L;
				areas[i] = new Area(u8(s, a), s.get(Layout.I32, a + 1), s.get(Layout.I32, a + 5));
			}

			return new Around(s.get(Layout.U16, o), s.get(Layout.U16, o + 2), s.get(Layout.U16, o + 4), s.get(Layout.U16, o + 6), u8(s, o + 8),
					u8(s, o + 9), List.of(areas));
		}
	}

	/**
	 * {@code entityClass} is a {@code Layout.CLASS_*}; {@code variant} a {@code Layout.BELT_*} for belts, {@code speed} theirs in 1/256 tile a tick.
	 * {@code group} and {@code turnsOver} say what it may be built straight over, see {@link Over}. {@code given} is how many of the item
	 * {@code gives} one gets for it.
	 */
	public record EntityProto(String name, int w, int h, int height, int flags, int entityClass, int moduleSlots, long categories,
			int variant, int filterSlots, long mask, int speed, int points, int group, int turnsOver, int gives, int given, Around around) {
		public EntityProto(String name, int w, int h, int height, int flags, int entityClass, int moduleSlots, long categories,
				int variant, int filterSlots, long mask, int speed, int points, Around around) {
			this(name, w, h, height, flags, entityClass, moduleSlots, categories, variant, filterSlots, mask, speed, points, 0, 0, -1, 0, around);
		}

		public EntityProto(String name, int w, int h, int height, int flags, int entityClass, int moduleSlots, long categories,
				int variant, int filterSlots, long mask, int speed, int points) {
			this(name, w, h, height, flags, entityClass, moduleSlots, categories, variant, filterSlots, mask, speed, points, Around.NONE);
		}

		public EntityProto(String name, int w, int h, int height, int flags, int entityClass, int moduleSlots, long categories) {
			this(name, w, h, height, flags, entityClass, moduleSlots, categories, 0, 0, 0, 0, -1);
		}

		public boolean is(int flag) {
			return (this.flags & flag) != 0;
		}

		/** A robot: it is built by letting go of it, and then stands nowhere. */
		public boolean letGo() {
			return this.entityClass == Layout.CLASS_INERT && this.variant == Layout.LET_GO;
		}

		public boolean makes(RecipeProto r) {
			return (this.categories & r.categories()) != 0;
		}

		/** Where it puts things when it faces so, or the way what runs on it goes; -1 if it has no front. */
		public int arrow(int dir) {
			return this.points < 0 ? -1 : this.points + dir & 15;
		}
	}

	/** Temperatures in 1/1000 degree. */
	public record FluidProto(String name, int defaultTemp, int maxTemp) {
	}

	/** Amounts are whole items, or 1/65536 units of fluid. */
	public record RecipePart(boolean fluid, int id, long min, long max, double chance) {
	}

	/**
	 * {@code ticks} is at crafting speed 1. {@code enabled} is what a new game has, not what is
	 * researched: that is in {@link Part#RECIPES}. {@code byHand}: it takes no machine, and the same comes out every time.
	 */
	public record RecipeProto(String name, long categories, int ticks, boolean enabled, boolean hidden, boolean byHand, List<RecipePart> in,
			List<RecipePart> out) {
	}

	/** {@code power} is a multiplier in basis points; {@code next} is -1 for the best. */
	public record QualityProto(String name, int level, int power, int next) {
	}

	/** {@code phase} is the time of day at tick 0, in 1/2^24 of a day from noon; {@code day} its length in ticks, 0 if the sun stands still. */
	public record SurfaceProto(String name, int spawnX, int spawnZ, int phase, int day) {
	}

	/** {@code item} is what mining yields first, or -1. {@code normal} is in a tile of one that never runs out and yields as much as usual. */
	public record ResourceProto(String name, int item, boolean infinite, int normal) {
	}

	/** Row index is the force id; players belong to the {@code standard} one unless told otherwise. */
	public record ForceProto(String name, boolean standard) {
	}

	public record Pack(int item, int count) {
	}

	/**
	 * {@code ticks} and {@code packs} are per unit, at lab speed 1. {@code needs}
	 * are the technologies that have to be done first.
	 */
	public record TechProto(String name, int maxLevel, int ticks, List<Pack> packs, int firstLevel, List<Integer> needs, Deed deed) {
	}

	/**
	 * What a technology is given for: {@code kind} is a {@code Layout.TRIGGER_*}, {@code what} are items to make or
	 * entities to mine or build, and {@code ores} are resources.
	 */
	public record Deed(int kind, int count, List<Integer> ores, List<Integer> what) {
		public boolean lab() {
			return this.kind == Layout.TRIGGER_LAB;
		}
	}

	/** What a signal stands for; the ordinal is the core's {@code SignalKind}. */
	public enum SignalKind {
		VIRTUAL, ITEM, FLUID, RECIPE, ENTITY, LOCATION, CHUNK, QUALITY
	}

	/**
	 * A signal of the ordinary quality. {@code index} is a row in the table of its
	 * kind; {@code special} is 0, or 1 each, 2 anything, 3 everything; {@code colour}
	 * is 0xRRGGBB, or -1 if it colours nothing.
	 */
	public record SignalProto(String name, SignalKind kind, int index, int special, int colour) {
	}

	/**
	 * Where something stands in the lists a player picks from, which are in this order; groups and rows are counted over all of it.
	 * {@code name} is the group's.
	 */
	public record Place(String name, SignalKind kind, int index, int group, int row) {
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
	/** By signal id divided by the number of qualities. Empty if the core does not list them. */
	public final List<SignalProto> signals;
	public final List<Place> places;
	/** Of each kind of shot, what it is to look like, a {@code Layout.LOOK_*}. */
	public final List<Integer> looks;
	/** Qualities from the lowest level up: the remainder of a signal id. */
	private final List<Integer> ranked;
	private final Map<Long, Integer> signalRows = new HashMap<>();
	private final Map<String, Integer> itemIds = new HashMap<>();
	/** The ordinary quality, which items do not mention. */
	public final int baseQuality;

	public Protos(NativeWorld w) {
		this.tiles = rows(w.protoTable(Layout.TABLE_TILES), (n, s) -> s.byteSize() < 14 ? new TileProto(n, u8(s, 0), Laid.art(n), mask(s, 1), -1, false, -1)
				: new TileProto(n, u8(s, 0), Laid.art(n), mask(s, 1), id16(s, 9), u8(s, 11) != 0, id16(s, 12)));
		this.items = rows(w.protoTable(Layout.TABLE_ITEMS), (n, s) -> new ItemProto(n, s.get(Layout.I32, 0), id16(s, 4), u8(s, 6), s.byteSize() < 11 ? -1 : id16(s, 7), on(s)));
		this.entities = rows(w.protoTable(Layout.TABLE_ENTITIES), (n, s) -> new EntityProto(n, u8(s, 0), u8(s, 1), u8(s, 2), u8(s, 3), u8(s, 4),
				Short.toUnsignedInt(s.get(Layout.U16, 5)), s.get(Layout.I64, 7), u8(s, 15), Short.toUnsignedInt(s.get(Layout.U16, 16)), mask(s, 18),
				s.byteSize() < 28 ? 0 : Short.toUnsignedInt(s.get(Layout.U16, 26)),
				s.byteSize() < 29 || u8(s, 28) == 0xFF ? -1 : u8(s, 28), s.byteSize() < 32 ? 0 : Short.toUnsignedInt(s.get(Layout.U16, 29)),
				s.byteSize() < 32 ? 0 : u8(s, 31), s.byteSize() < 36 ? -1 : id16(s, 32), s.byteSize() < 36 ? 0 : Short.toUnsignedInt(s.get(Layout.U16, 34)),
				Around.read(s, 36)));
		this.surfaces = rows(w.protoTable(Layout.TABLE_SURFACES), (n, s) -> new SurfaceProto(n, s.get(Layout.I32, 0), s.get(Layout.I32, 4),
				s.get(Layout.I32, 8), s.get(Layout.I32, 12)));
		this.fluids = rows(w.protoTable(Layout.TABLE_FLUIDS), (n, s) -> new FluidProto(n, s.get(Layout.I32, 0), s.get(Layout.I32, 4)));
		this.recipes = rows(w.protoTable(Layout.TABLE_RECIPES), Protos::recipe);
		this.qualities = rows(w.protoTable(Layout.TABLE_QUALITIES),
				(n, s) -> new QualityProto(n, s.get(Layout.I32, 0), s.get(Layout.I32, 4), u8(s, 8) == 0xFF ? -1 : u8(s, 8)));
		this.resources = rows(w.protoTable(Layout.TABLE_RESOURCES), (n, s) -> new ResourceProto(n, id16(s, 0), (u8(s, 2) & 1) != 0, s.get(Layout.I32, 3)));
		this.techs = rows(w.protoTable(Layout.TABLE_TECHS), (n, s) -> new TechProto(n, s.get(Layout.I32, 0), s.get(Layout.I32, 4), packs(s),
				after(s) < s.byteSize() ? s.get(Layout.I32, after(s)) : 1, needs(s), deed(s)));
		this.forces = rows(w.protoTable(Layout.TABLE_FORCES), (n, s) -> new ForceProto(n, (u8(s, 0) & 1) != 0));
		this.signals = rows(w.protoTable(Layout.TABLE_SIGNALS), (n, s) -> new SignalProto(n, SignalKind.values()[u8(s, 0)], id16(s, 1), u8(s, 3),
				s.get(Layout.I32, 4)));
		this.places = rows(w.protoTable(Layout.TABLE_PLACES), (n, s) -> new Place(n, SignalKind.values()[u8(s, 0)], id16(s, 1), id16(s, 3), id16(s, 5)));
		this.looks = rows(w.protoTable(Layout.TABLE_SHOTS), (n, s) -> u8(s, 0));
		this.ranked = IntStream.range(0, this.qualities.size()).boxed().sorted(Comparator.comparing(q -> this.qualities.get(q).level())).toList();

		for (int i = 0; i < this.signals.size(); i++) {
			this.signalRows.put(row(this.signals.get(i).kind(), this.signals.get(i).index()), i);
		}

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

	/** Layers of collision; a core that does not tell them, such as the synthetic one, has none. */
	private static long mask(MemorySegment s, long o) {
		return s.byteSize() < o + 8 ? 0 : s.get(Layout.I64, o);
	}

	private static int id16(MemorySegment s, long o) {
		int id = Short.toUnsignedInt(s.get(Layout.U16, o));
		return id == 0xFFFF ? -1 : id;
	}

	private static BitSet on(MemorySegment s) {
		BitSet out = new BitSet();

		for (int i = s.byteSize() < 11 ? 0 : Short.toUnsignedInt(s.get(Layout.U16, 9)); i > 0; i--) {
			out.set(Short.toUnsignedInt(s.get(Layout.U16, 9 + i * 2L)));
		}

		return out;
	}

	private static RecipeProto recipe(String name, MemorySegment s) {
		int flags = u8(s, 12);
		int in = u8(s, 13);
		int out = u8(s, 14);
		return new RecipeProto(name, s.get(Layout.I64, 0), s.get(Layout.I32, 8), (flags & Layout.RF_ENABLED) != 0,
				(flags & Layout.RF_HIDDEN) != 0, (flags & Layout.RF_BY_HAND) != 0, parts(s, 15, in), parts(s, 15 + (long) in * Layout.RECIPE_PART, out));
	}

	/** Where a technology's packs end. */
	private static long after(MemorySegment s) {
		return 9 + u8(s, 8) * 6L;
	}

	private static Deed deed(MemorySegment s) {
		long o = after(s) + 4;
		o += 2 + 2L * id16(s, o);
		List<Integer> ores = new ArrayList<>();
		List<Integer> what = new ArrayList<>();
		int kind = u8(s, o);
		int count = s.get(Layout.I32, o + 1);
		int n = u8(s, o + 5);
		o += 6;

		for (int i = 0; i < n; i++) {
			ores.add(u8(s, o++));
		}

		n = id16(s, o);

		for (int i = 0; i < n; i++) {
			what.add(id16(s, o + 2 + 2L * i));
		}

		return new Deed(kind, count, List.copyOf(ores), List.copyOf(what));
	}

	private static List<Integer> needs(MemorySegment s) {
		List<Integer> out = new ArrayList<>();
		long o = after(s) + 4;

		for (int i = o < s.byteSize() ? id16(s, o) : 0; i > 0; i--) {
			out.add(id16(s, o += 2));
		}

		return List.copyOf(out);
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

	private static long row(SignalKind kind, int index) {
		return (long) kind.ordinal() << 32 | index;
	}

	/** The id of a signal, or {@link Circuit#NO_SIGNAL} if there is none. */
	public int signal(SignalKind kind, int index, int quality) {
		Integer base = this.signalRows.get(row(kind, index));

		if (base == null || this.ranked.indexOf(quality) < 0) {
			return Circuit.NO_SIGNAL;
		}

		return this.signals.get(base).special() == 0 ? base * this.ranked.size() + this.ranked.indexOf(quality)
				: Circuit.NO_SIGNAL - this.signals.get(base).special();
	}

	/** What a signal id stands for, or null for none and unknown ones. */
	public @Nullable SignalProto signal(int id) {
		if (id >= Circuit.EVERYTHING && id < Circuit.NO_SIGNAL) {
			return this.signals.stream().filter(s -> s.special() == Circuit.NO_SIGNAL - id).findFirst().orElse(null);
		}

		int base = this.ranked.isEmpty() || id < 0 ? -1 : id / this.ranked.size();
		return base < 0 || base >= this.signals.size() ? null : this.signals.get(base);
	}

	public int signalQuality(int id) {
		return id < 0 || this.ranked.isEmpty() ? this.baseQuality : this.ranked.get(id % this.ranked.size());
	}

	/** Whether the ground of a tile bears such a machine: they must have no layer of collision in common. */
	public boolean carries(int tile, EntityProto p) {
		return tile < 0 || tile >= this.tiles.size() || (this.tiles.get(tile).mask() & p.mask()) == 0;
	}

	public @Nullable EntityProto entity(int id) {
		return id >= 0 && id < this.entities.size() ? this.entities.get(id) : null;
	}

	public @Nullable ItemProto item(int id) {
		return id >= 0 && id < this.items.size() ? this.items.get(id) : null;
	}

	/** The tile an item lays, turned so many times, or -1. */
	public int laid(int item, int turns) {
		int t = item(item) == null ? -1 : item(item).lays();

		for (int i = 0; t >= 0 && i < (turns & 15); i++) {
			t = this.tiles.get(t).next();
		}

		return t;
	}

	/** Whether an item's floor can be laid on a tile and makes a difference. Open space round a platform has no tile. */
	public boolean goesOn(int item, int turns, int tile, boolean space) {
		int t = laid(item, turns);
		return t >= 0 && t != tile && (space || tile != Layout.TILE_NONE) && item(item).on().get(tile);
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
