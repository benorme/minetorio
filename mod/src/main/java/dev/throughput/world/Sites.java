package dev.throughput.world;

import dev.throughput.nat.Land;
import dev.throughput.nat.NativeWorld;
import dev.throughput.sim.SimHost;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Comparator;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.WeakHashMap;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ConcurrentHashMap;
import java.util.function.ToDoubleFunction;
import java.util.stream.Collectors;
import java.util.stream.Stream;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Holder;
import net.minecraft.core.HolderSet;
import net.minecraft.core.QuartPos;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.tags.BiomeTags;
import net.minecraft.util.Util;
import net.minecraft.world.level.ChunkPos;
import net.minecraft.world.level.LevelHeightAccessor;
import net.minecraft.world.level.biome.Biome;
import net.minecraft.world.level.biome.NoiseBiomeResolver;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.chunk.ChunkGenerator;
import net.minecraft.world.level.chunk.ChunkGeneratorStructureState;
import net.minecraft.world.level.chunk.LevelChunk;
import net.minecraft.world.level.levelgen.GenerationStep;
import net.minecraft.world.level.levelgen.NoiseBasedChunkGenerator;
import net.minecraft.world.level.levelgen.NoiseColumn;
import net.minecraft.world.level.levelgen.NoiseRouter;
import net.minecraft.world.level.levelgen.RandomState;
import net.minecraft.world.level.levelgen.densityfunction.DensityFunction;
import net.minecraft.world.level.levelgen.densityfunction.DensitySamplerSet;
import net.minecraft.world.level.levelgen.densityfunction.SamplerContext;
import net.minecraft.world.level.levelgen.structure.StructureSet;
import net.minecraft.world.level.levelgen.structure.placement.RandomSpreadStructurePlacement;
import net.minecraft.world.level.levelgen.structure.structures.JigsawStructure;
import net.minecraft.world.level.levelgen.structure.structures.WoodlandMansionStructure;
import org.jspecify.annotations.Nullable;

/**
 * Where in the land of one level the patches of {@link Land} come to lie, and how high.
 * That follows from the seed and the shape of the land before anything is dug or built in it,
 * so any chunk may ask first, on any thread. Each is looked into once.
 */
public final class Sites {
	/** Level ground round the ore, in tiles: room for a drill at the edge, and a belt past it. */
	static final int FLAT = 5;
	/** From there the land goes back to what it was: gently at first, a block up or down in two along, for so many blocks, then as steep as a hill for as many again. */
	static final int GENTLE = 16;
	static final int HILL = 2 * GENTLE;
	/** Most of the land may be so much higher or lower than a field in it, and all of it twice that. */
	private static final int RELIEF = 14;
	/** Of twenty places looked at, so many may be under water. */
	private static final int POOLS = 2;
	/** Tiles between the level ground of two fields, for the slopes of both. */
	private static final int GAP = HILL / Scale.BLOCKS_PER_TILE;
	/** Blocks between a field and where a village or the like begins to be built, and between it and one house. */
	private static final int VILLAGE = 72;
	private static final int HOUSE = 24;
	/** Places a field is tried at when its own will not do, and tiles between them; one that a world begins with has to be somewhere. */
	private static final int TRIES = 60;
	private static final int NEAR_BY = 8;
	private static final int START_TRIES = 160;
	private static final int START_STEP = 12;
	/** Tiles from where a player starts to the first of those. */
	private static final int OPEN = 10;
	/** A patch may have been moved by so many tiles. */
	private static final int MOVED = (int) Math.ceil(NEAR_BY * Math.sqrt(TRIES - 1)) + 1;
	/** Places in a field whose height is guessed, whose kind of land is asked for, and whose ground is worked out. */
	private static final int GUESSES = 30;
	private static final int KINDS = 20;
	private static final int COLUMNS = 12;
	private static final int SEARCH = 1024;
	/** Blocks that a guess may be wrong by. */
	private static final int GUESS = 4;
	/** Blocks that the land falls when {@link NoiseRouter#depth} rises by one. */
	private static final int FALL = 128;
	/** From one to the next, places on a spiral are spread evenly. */
	private static final double TURN = Math.PI * (3 - Math.sqrt(5));
	/** Blocks above the sea at which to ask what kind of land it is: lower down the answer may be a cave. */
	private static final int ABOVE = 64;

	/** A patch, the tile that its own are counted from, and the height of the ground it lies in. */
	public record Site(Land.Patch patch, int x0, int z0, int y) {
		public int x() {
			return this.x0 + this.patch.x();
		}

		public int z() {
			return this.z0 + this.patch.z();
		}

		/** Tiles from the middle to the end of the level ground. */
		int level() {
			return this.patch.reach() + FLAT;
		}

		/** Tiles from the middle to where the level ground ends for the most part: the rim of a patch is ragged. */
		int usual() {
			return this.patch.reach() * 3 / 4 + FLAT;
		}

		/** Whether anything of a rectangle of blocks is other than it was for it. */
		boolean touches(int minX, int minZ, int maxX, int maxZ) {
			int r = Scale.block(level()) + HILL;
			return Scale.block(x()) + r >= minX && Scale.block(x()) - r <= maxX && Scale.block(z()) + r >= minZ && Scale.block(z()) - r <= maxZ;
		}

		/** Whether less than so many tiles lie between the level ground of the two. */
		boolean meets(Site o, int between) {
			return Math.hypot(x() - o.x(), z() - o.z()) < level() + o.level() + between;
		}
	}

	private static final Map<ChunkGeneratorStructureState, Sites> LEVELS = new WeakHashMap<>();
	private static final Map<ChunkGenerator, Boolean> GROWS = new WeakHashMap<>();

	final Land land;
	private final long seed;
	private final ChunkGenerator generator;
	private final RandomState random;
	private final LevelHeightAccessor height;
	private final ChunkGeneratorStructureState structures;
	/** What Minecraft builds on the ground, and how far that is to be from a field. */
	private final Map<StructureSet, Integer> built;
	/** The tile a player starts from. */
	private final int zeroX;
	private final int zeroZ;
	/** How deep a place lies in the land, before caves and the like; null if this land is not made so. */
	private final @Nullable DensityFunction depth;
	/** By patch. */
	private final Map<Long, Optional<Site>> known = new ConcurrentHashMap<>();
	private volatile @Nullable List<Site> start;
	/** What a patch holds, by patch, of those somebody has asked about. */
	private final Map<Long, Long> amounts = new ConcurrentHashMap<>();

	/** {@code generation}: of the land's numbers, as the world was begun with. */
	Sites(ChunkGenerator generator, ChunkGeneratorStructureState structures, LevelHeightAccessor height, int generation) {
		this.generator = generator;
		this.structures = structures;
		this.random = structures.randomState();
		this.seed = structures.getLevelSeed();
		this.land = new Land(settings(this.seed, generation));
		this.height = height;
		this.zeroX = Scale.tile(structures.getDimensionOrigin().getMiddleBlockX());
		this.zeroZ = Scale.tile(structures.getDimensionOrigin().getMiddleBlockZ());
		this.depth = generator instanceof NoiseBasedChunkGenerator g ? g.generatorSettings().value().noiseRouter().depth() : null;
		this.built = structures.possibleStructureSets().stream().map(Holder::value)
				.filter(s -> s.placement() instanceof RandomSpreadStructurePlacement
						&& s.structures().stream().anyMatch(e -> e.structure().value().step() == GenerationStep.Decoration.SURFACE_STRUCTURES))
				.collect(Collectors.toMap(s -> s, s -> s.structures().stream().map(e -> e.structure().value())
						.anyMatch(b -> b instanceof JigsawStructure || b instanceof WoodlandMansionStructure) ? VILLAGE : HOUSE));
	}

	static Sites of(ServerLevel level) {
		ChunkGeneratorStructureState key = level.getChunkSource().getGeneratorState();

		synchronized (LEVELS) {
			return LEVELS.computeIfAbsent(key, k -> new Sites(level.getChunkSource().getGenerator(), k, level, WorldKind.now().land()));
		}
	}

	/** Whether there are fields in the land of a level at all: not in the flat land one only builds in, nor under the earth. */
	public static boolean grows(ServerLevel level) {
		if (FactoryLand.wild(level)) {
			return true;
		}

		ChunkGenerator g = level.getChunkSource().getGenerator();

		synchronized (GROWS) {
			return WorldKind.fields() && NativeWorld.loaded() && GROWS.computeIfAbsent(g, k -> g.getBiomeSource().possibleBiomes().stream().anyMatch(b -> g.getBiomeGenerationSettings(b).features().stream()
					.flatMap(HolderSet::stream).anyMatch(f -> f.value().feature().value() instanceof FieldFeature)));
		}
	}

	/** A field as a map shows it, in blocks. {@code amount} is what the land was made with: units, or for oil what its wells yield together, in percent. */
	public record Field(Land.Ore ore, int x, int y, int z, int reach, long amount) {
	}

	/**
	 * The fields whose ore reaches into a rectangle of blocks, whether anybody has been there or not. Any thread, and not the server's
	 * for land that nobody has asked about: each is worked out once, for some milliseconds. After that a look costs next to nothing.
	 */
	public static List<Field> fields(ServerLevel level, int minX, int minZ, int maxX, int maxZ) {
		SimHost host = SimHost.active();

		if (host != null && FactoryLand.wild(level)) {
			return FactoryLand.fields(host, level.getServer(), minX, minZ, maxX, maxZ);
		}

		return grows(level) ? of(level).fields(minX, minZ, maxX, maxZ) : List.of();
	}

	List<Field> fields(int minX, int minZ, int maxX, int maxZ) {
		List<Field> out = new ArrayList<>();

		for (Site s : within(minX, minZ, maxX, maxZ)) {
			int r = Scale.block(s.patch.reach());

			if (Scale.block(s.x()) + r >= minX && Scale.block(s.x()) - r <= maxX && Scale.block(s.z()) + r >= minZ && Scale.block(s.z()) - r <= maxZ) {
				out.add(new Field(s.patch.ore(), Scale.block(s.x()), s.y, Scale.block(s.z()), r, this.amounts.computeIfAbsent(s.patch.id(), k -> amount(s.patch))));
			}
		}

		return out;
	}

	private long amount(Land.Patch p) {
		int side = 2 * p.reach() + 1;
		int[] tiles = new int[side * side];
		long wells = 0;

		for (Land.Well w : this.land.patch(p, p.x() - p.reach(), p.z() - p.reach(), p.x() + p.reach() + 1, p.z() + p.reach() + 1, tiles)) {
			wells += w.percent();
		}

		return Arrays.stream(tiles).asLongStream().sum() + wells;
	}

	/** Whether the land of a field is there now and has none of its ore: it is mined out, or was made before there were fields. */
	private boolean bare(ServerLevel level, Site s) {
		if (level.getChunkSource().getChunkNow(Scale.gameChunk(s.x()), Scale.gameChunk(s.z())) == null) {
			return false;
		}

		BlockPos.MutableBlockPos pos = new BlockPos.MutableBlockPos();
		int r = s.patch.reach();

		for (int z = s.z() - r; z <= s.z() + r; z++) {
			for (int x = s.x() - r; x <= s.x() + r; x++) {
				LevelChunk c = level.getChunkSource().getChunkNow(Scale.gameChunk(x), Scale.gameChunk(z));

				if (c != null && c.getBlockState(pos.set(Scale.block(x), s.y, Scale.block(z))).getBlock() instanceof FieldBlock) {
					return false;
				}
			}
		}

		return true;
	}

	private static final String[] WAYS = {"east", "south-east", "south", "south-west", "west", "north-west", "north", "north-east"};

	/** In which direction something lies that is so many blocks further along x and z. */
	public static String way(double dx, double dz) {
		return WAYS[Math.floorMod(Math.round(Math.atan2(dz, dx) / (Math.PI / 4)), WAYS.length)];
	}

	/**
	 * The field of an ore nearest to a block that has any left, as far as one can tell from here, if there is one within {@link #SEARCH} tiles.
	 * In land that nobody has asked about that takes a while, so it is looked for on another thread; the answer comes on the server's.
	 */
	public static CompletableFuture<Optional<Site>> nearest(ServerLevel level, BlockPos from, Land.Ore ore) {
		SimHost host = SimHost.active();
		Land flat = host == null || !FactoryLand.wild(level) ? null : FactoryLand.land(level.getServer());

		if (flat != null) {
			return CompletableFuture.supplyAsync(() -> FactoryLand.nearest(host, flat, Scale.tile(from.getX()), Scale.tile(from.getZ()), ore), Util.backgroundExecutor())
					.thenApplyAsync(found -> found.map(p -> new Site(p, 0, 0, Surfaces.PART_Y - 1)), level.getServer());
		}

		return grows(level) ? nearest(level, of(level), Scale.tile(from.getX()), Scale.tile(from.getZ()), ore, SEARCH / 8) : CompletableFuture.completedFuture(Optional.empty());
	}

	private static CompletableFuture<Optional<Site>> nearest(ServerLevel level, Sites sites, int x, int z, Land.Ore ore, int within) {
		return CompletableFuture.supplyAsync(() -> sites.near(x, z, ore, within), Util.backgroundExecutor()).thenComposeAsync(all -> {
			Optional<Site> best = all.stream().filter(s -> !sites.bare(level, s)).findFirst();
			return best.isPresent() || within >= SEARCH ? CompletableFuture.completedFuture(best) : nearest(level, sites, x, z, ore, 2 * within);
		}, level.getServer());
	}

	/** The fields of an ore within so many tiles of one, the nearest first. */
	List<Site> near(int x, int z, Land.Ore ore, int within) {
		ToDoubleFunction<Site> far = s -> Math.hypot(s.x() - x, s.z() - z);
		return Stream.concat(start().stream().filter(s -> s.patch.ore() == ore), patches(x, z, x, z, within).stream().filter(p -> p.ore() == ore).flatMap(p -> place(p).stream()))
				.filter(s -> far.applyAsDouble(s) <= within).sorted(Comparator.comparingDouble(far)).toList();
	}

	/** Those that change anything of a rectangle of blocks. */
	List<Site> within(int minX, int minZ, int maxX, int maxZ) {
		List<Site> out = new ArrayList<>(0);
		start().stream().filter(s -> s.touches(minX, minZ, maxX, maxZ)).forEach(out::add);

		for (Land.Patch p : patches(Scale.tile(minX), Scale.tile(minZ), Scale.tile(maxX), Scale.tile(maxZ), FLAT + HILL / Scale.BLOCKS_PER_TILE + 1)) {
			place(p).filter(s -> s.touches(minX, minZ, maxX, maxZ)).ifPresent(out::add);
		}

		return out;
	}

	/** Those not of the start that may lie within so many tiles of a rectangle of them. */
	private List<Land.Patch> patches(int x0, int z0, int x1, int z1, int more) {
		int m = more + MOVED;
		List<Land.Patch> out = this.land.patches(x0 - m - this.zeroX, z0 - m - this.zeroZ, x1 + m + 1 - this.zeroX, z1 + m + 1 - this.zeroZ);
		out.removeIf(Land.Patch::first);
		return out;
	}

	List<Site> start() {
		List<Site> found = this.start;

		if (found == null) {
			synchronized (this) {
				found = this.start == null ? this.start = begin() : this.start;
			}
		}

		return found;
	}

	/** A place for each patch the world begins with: the nearest to its own that will do, or the best there is. */
	private List<Site> begin() {
		List<Site> out = new ArrayList<>();
		int far = 1024;

		for (Land.Patch p : this.land.patches(-far, -far, far, far)) {
			Site best = null;
			int least = Integer.MAX_VALUE;

			for (int i = 0; i < START_TRIES && least > 0 && p.first(); i++) {
				Site at = moved(p, i, START_STEP);

				if (out.stream().noneMatch(o -> o.meets(at, 0)) && far(at) > at.level() + OPEN) {
					Found f = look(at, least);

					if (f.wrong < least) {
						least = f.wrong;
						best = new Site(p, at.x0, at.z0, f.y);
					}
				}
			}

			if (best != null) {
				out.add(best);
			}
		}

		return List.copyOf(out);
	}

	/** The i-th place to try, on a spiral out from its own. */
	private Site moved(Land.Patch p, int i, int step) {
		double r = step * Math.sqrt(i);
		return new Site(p, this.zeroX + (int) Math.round(r * Math.cos(i * TURN)), this.zeroZ + (int) Math.round(r * Math.sin(i * TURN)), 0);
	}

	/** Tiles from where a player starts. */
	private double far(Site s) {
		return Math.hypot(s.x() - this.zeroX, s.z() - this.zeroZ);
	}

	/**
	 * Where a patch lies: at the nearest place to its own that will do and that is clear of the others, or nowhere.
	 * It gives way to those of the kinds before its own, and keeps to its side of the middle between it and the next
	 * of its kind. So whoever asks for one place needs few others, and the answer is the same whichever is asked for first.
	 */
	private Optional<Site> place(Land.Patch p) {
		Optional<Site> known = this.known.get(p.id());

		if (known != null) {
			return known;
		}

		List<Site> others = new ArrayList<>(start());
		List<Land.Patch> kind = new ArrayList<>();
		int x = this.zeroX + p.x();
		int z = this.zeroZ + p.z();

		for (Land.Patch q : patches(x, z, x, z, p.reach() + 2 * FLAT + GAP + MOVED)) {
			if (q.ore().ordinal() < p.ore().ordinal()) {
				place(q).ifPresent(others::add);
			} else if (q.ore() == p.ore() && q.id() != p.id()) {
				kind.add(q);
			}
		}

		Optional<Site> found = Optional.empty();

		for (int i = 0; i < TRIES && found.isEmpty(); i++) {
			Site at = moved(p, i, NEAR_BY);

			if (far(at) >= this.land.least(p.ore()) && kind.stream().allMatch(q -> keeps(at, q)) && others.stream().noneMatch(o -> o.meets(at, GAP))) {
				Found f = look(at, 1);
				found = f.wrong == 0 ? Optional.of(new Site(p, at.x0, at.z0, f.y)) : found;
			}
		}

		Optional<Site> before = this.known.putIfAbsent(p.id(), found);
		return before == null ? found : before;
	}

	/** Whether all of a field is on its side of the middle between its patch and another. */
	private boolean keeps(Site s, Land.Patch q) {
		double dx = q.x() - s.patch.x();
		double dz = q.z() - s.patch.z();
		double d = Math.hypot(dx, dz);
		return ((s.x0 - this.zeroX) * dx + (s.z0 - this.zeroZ) * dz) / d <= d / 2 - s.level() - GAP / 2;
	}

	/** As measured, but uranium and oil are something to set out for. */
	static Land.Settings settings(long seed, int generation) {
		return Land.Settings.usual(seed).of(generation).withLeast(Land.Ore.URANIUM, 400).withLeast(Land.Ore.OIL, 300);
	}

	/** The height of the ground that suits a place best, and how much is wrong with the place, 0 if it will do. */
	private record Found(int y, int wrong) {
	}

	private static final Found NOWHERE = new Found(0, Integer.MAX_VALUE);

	/** {@link #NOWHERE} as soon as it is clear that as much is wrong as {@code below}, or more: the cheap questions come first. */
	private Found look(Site at, int below) {
		int x = Scale.block(at.x());
		int z = Scale.block(at.z());
		int r = Scale.block(at.usual());
		int sea = this.generator.getSeaLevel();
		int[] tops = new int[GUESSES];

		if (this.depth != null) {
			DensitySamplerSet samplers = this.random.samplersWithContext(SamplerContext.EMPTY_UNCACHED);

			for (int i = 0; i < GUESSES; i++) {
				tops[i] = Math.round(FALL * samplers.sampleValue(this.depth, across(x, r + GENTLE, i, GUESSES, true), 0, across(z, r + GENTLE, i, GUESSES, false)));
			}

			if (relief(tops, sea, GUESS).wrong >= below) {
				return NOWHERE;
			}
		}

		int wrong = near(x, z, r) ? 100 : 0;

		if (wrong >= below) {
			return NOWHERE;
		}

		NoiseBiomeResolver biomes = this.generator.getBiomeSource().createResolver(this.random.createClimateSampler(SamplerContext.EMPTY_UNCACHED));
		int water = 0;

		for (int i = 0; i < KINDS; i++) {
			Holder<Biome> b = biomes.getNoiseBiome(QuartPos.fromBlock(across(x, r, i, KINDS, true)), QuartPos.fromBlock(sea + ABOVE), QuartPos.fromBlock(across(z, r, i, KINDS, false)));
			water += b.is(BiomeTags.IS_OCEAN) || b.is(BiomeTags.IS_RIVER) ? 1 : 0;
		}

		wrong += 10 * Math.max(0, water - POOLS);

		if (wrong >= below) {
			return NOWHERE;
		}

		tops = new int[COLUMNS];
		int pools = 0;

		for (int i = 0; i < COLUMNS; i++) {
			NoiseColumn c = this.generator.getBaseColumn(across(x, r + GENTLE, i, COLUMNS, true), across(z, r + GENTLE, i, COLUMNS, false), this.height, this.random);
			BlockState top = c.getBlock(c.topBlockY());
			tops[i] = c.findTopSolidBlockY();
			pools += top != NoiseColumn.SOLID && top != NoiseColumn.AIR ? 1 : 0;
		}

		Found f = relief(tops, sea, 0);
		return new Found(f.y, f.wrong + wrong + 10 * Math.max(0, pools - POOLS));
	}

	/** The height that suits ground of these heights, and how much too uneven it is. */
	private static Found relief(int[] tops, int sea, int more) {
		Arrays.sort(tops);
		int n = tops.length;
		int y = Math.max(tops[n / 2], sea);
		int most = Math.max(y - tops[n / 10], tops[n - 1 - n / 10] - y);
		int all = Math.max(y - tops[0], tops[n - 1] - y);
		return new Found(y, 3 * Math.max(0, most - RELIEF - more) + Math.max(0, all - 2 * RELIEF - more));
	}

	/** Points spread evenly over a disc. */
	private static int across(int middle, int r, int i, int of, boolean x) {
		double turn = i * TURN;
		return middle + (int) Math.round(r * Math.sqrt((i + 0.5) / of) * (x ? Math.cos(turn) : Math.sin(turn)));
	}

	/** Whether Minecraft means to build something on the ground close by. */
	private boolean near(int x, int z, int r) {
		for (Map.Entry<StructureSet, Integer> e : this.built.entrySet()) {
			StructureSet set = e.getKey();
			RandomSpreadStructurePlacement p = (RandomSpreadStructurePlacement) set.placement();
			int far = r + e.getValue();
			int cx0 = x - far >> 4;
			int cz0 = z - far >> 4;
			int cx1 = x + far >> 4;
			int cz1 = z + far >> 4;

			for (int gz = Math.floorDiv(cz0, p.spacing()); gz <= Math.floorDiv(cz1, p.spacing()); gz++) {
				for (int gx = Math.floorDiv(cx0, p.spacing()); gx <= Math.floorDiv(cx1, p.spacing()); gx++) {
					ChunkPos c = p.getPotentialStructureChunk(this.seed, gx * p.spacing(), gz * p.spacing());

					if (c.x() >= cx0 && c.x() <= cx1 && c.z() >= cz0 && c.z() <= cz1 && p.isStructureChunk(this.structures, c.x(), c.z()) && lives(set, c)) {
						return true;
					}
				}
			}
		}

		return false;
	}

	/** Whether the land there is of a kind that anything of a set is built in. */
	private boolean lives(StructureSet set, ChunkPos c) {
		Holder<Biome> b = this.generator.getBiomeSource().createResolver(this.random.createClimateSampler(SamplerContext.EMPTY_UNCACHED))
				.getNoiseBiome(QuartPos.fromBlock(c.getMiddleBlockX()), QuartPos.fromBlock(this.generator.getSeaLevel() + ABOVE), QuartPos.fromBlock(c.getMiddleBlockZ()));
		return set.structures().stream().anyMatch(e -> e.structure().value().biomes().contains(b));
	}
}
