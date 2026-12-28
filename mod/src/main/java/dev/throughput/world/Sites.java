package dev.throughput.world;

import dev.throughput.nat.Land;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Comparator;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.WeakHashMap;
import java.util.concurrent.ConcurrentHashMap;
import java.util.stream.Collectors;
import net.minecraft.core.Holder;
import net.minecraft.core.QuartPos;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.tags.BiomeTags;
import net.minecraft.world.level.ChunkPos;
import net.minecraft.world.level.LevelHeightAccessor;
import net.minecraft.world.level.biome.Biome;
import net.minecraft.world.level.biome.NoiseBiomeResolver;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.chunk.ChunkGenerator;
import net.minecraft.world.level.chunk.ChunkGeneratorStructureState;
import net.minecraft.world.level.levelgen.GenerationStep;
import net.minecraft.world.level.levelgen.NoiseColumn;
import net.minecraft.world.level.levelgen.RandomState;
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
final class Sites {
	/** Level ground round the ore, in tiles: room for a drill at the edge, and a belt past it. */
	static final int FLAT = 5;
	/** From there the land goes back to what it was: gently at first, a block up or down in two along, for so many blocks, then as steep as a hill for as many again. */
	static final int GENTLE = 16;
	static final int HILL = 2 * GENTLE;
	/** Most of the land may be so much higher or lower than a field in it, and all of it twice that. */
	private static final int RELIEF = 14;
	/** Of the places looked at, so many may be under water. */
	private static final int POOLS = 2;
	/** Fields that touch lie at one height. One that would lie so much higher or lower by itself is not there, and with more in a row each is by itself. */
	private static final int STEP = 5;
	private static final int ROW = 12;
	/** Blocks between a field and where a village or the like begins to be built, and between it and one house. */
	private static final int VILLAGE = 72;
	private static final int HOUSE = 24;
	/** Places a field is tried at when its own will not do, and tiles between them; one that a world begins with has to be somewhere. */
	private static final int TRIES = 8;
	private static final int NEAR_BY = 8;
	private static final int START_TRIES = 160;
	private static final int START_STEP = 12;
	/** Tiles from where a player starts to the first of those. */
	private static final int OPEN = 10;
	/** A patch may have been moved by so many tiles. */
	private static final int MOVED = (int) Math.ceil(NEAR_BY * Math.sqrt(TRIES - 1)) + 1;
	private static final int SAMPLES = 20;
	/** From one to the next, places on a spiral are spread evenly. */
	private static final double TURN = Math.PI * (3 - Math.sqrt(5));
	/** Blocks above the sea at which to ask what kind of land it is: lower down the answer may be a cave. */
	private static final int ABOVE = 64;

	/** A patch, the tile that its own are counted from, and the height of the ground it lies in. */
	record Site(Land.Patch patch, int x0, int z0, int y) {
		int x() {
			return this.x0 + this.patch.x();
		}

		int z() {
			return this.z0 + this.patch.z();
		}

		/** Tiles from the middle to the end of the level ground. */
		int level() {
			return this.patch.reach() + FLAT;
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
	/** By patch: where it would lie by itself, and where it does. */
	private final Map<Long, Optional<Site>> alone = new ConcurrentHashMap<>();
	private final Map<Long, Optional<Site>> known = new ConcurrentHashMap<>();
	private volatile @Nullable List<Site> start;

	Sites(ChunkGenerator generator, ChunkGeneratorStructureState structures, LevelHeightAccessor height) {
		this.generator = generator;
		this.structures = structures;
		this.random = structures.randomState();
		this.seed = structures.getLevelSeed();
		this.land = new Land(Land.Settings.usual(this.seed));
		this.height = height;
		this.zeroX = Scale.tile(structures.getDimensionOrigin().getMiddleBlockX());
		this.zeroZ = Scale.tile(structures.getDimensionOrigin().getMiddleBlockZ());
		this.built = structures.possibleStructureSets().stream().map(Holder::value)
				.filter(s -> s.placement() instanceof RandomSpreadStructurePlacement
						&& s.structures().stream().anyMatch(e -> e.structure().value().step() == GenerationStep.Decoration.SURFACE_STRUCTURES))
				.collect(Collectors.toMap(s -> s, s -> s.structures().stream().map(e -> e.structure().value())
						.anyMatch(b -> b instanceof JigsawStructure || b instanceof WoodlandMansionStructure) ? VILLAGE : HOUSE));
	}

	static Sites of(ServerLevel level) {
		ChunkGeneratorStructureState key = level.getChunkSource().getGeneratorState();

		synchronized (LEVELS) {
			return LEVELS.computeIfAbsent(key, k -> new Sites(level.getChunkSource().getGenerator(), k, level));
		}
	}

	/** Those that change anything of a rectangle of blocks. */
	List<Site> within(int minX, int minZ, int maxX, int maxZ) {
		List<Site> out = new ArrayList<>(0);
		start().stream().filter(s -> s.touches(minX, minZ, maxX, maxZ)).forEach(out::add);

		for (Land.Patch p : patches(Scale.tile(minX), Scale.tile(minZ), Scale.tile(maxX), Scale.tile(maxZ), FLAT + HILL / Scale.BLOCKS_PER_TILE + 1)) {
			Optional<Site> s = this.known.get(p.id());

			if (s == null) {
				s = this.known.computeIfAbsent(p.id(), id -> among(p));
			}

			if (s.isPresent() && s.get().touches(minX, minZ, maxX, maxZ)) {
				out.add(s.get());
			}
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

				if (out.stream().noneMatch(o -> o.meets(at, 0)) && Math.hypot(at.x() - this.zeroX, at.z() - this.zeroZ) > at.level() + OPEN) {
					Found f = look(at, true);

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

	private Optional<Site> alone(Land.Patch p) {
		Optional<Site> s = this.alone.get(p.id());
		return s != null ? s : this.alone.computeIfAbsent(p.id(), id -> {
			for (int i = 0; i < TRIES; i++) {
				Site at = moved(p, i, NEAR_BY);

				// The generator keeps clear of those of the start, but not of where they had to go.
				if (start().stream().noneMatch(o -> o.meets(at, HILL / Scale.BLOCKS_PER_TILE))) {
					Found f = look(at, false);

					if (f.wrong == 0) {
						return Optional.of(new Site(p, at.x0, at.z0, f.y));
					}
				}
			}

			return Optional.empty();
		});
	}

	/** Where a patch lies, given all that touch it, and touch those. */
	private Optional<Site> among(Land.Patch p) {
		Optional<Site> self = alone(p);

		if (self.isEmpty()) {
			return self;
		}

		List<Site> row = new ArrayList<>(List.of(self.get()));

		for (int i = 0; i < row.size() && row.size() <= ROW; i++) {
			Site s = row.get(i);

			for (Land.Patch q : patches(s.x() - s.level(), s.z() - s.level(), s.x() + s.level(), s.z() + s.level(), FLAT)) {
				alone(q).filter(o -> o.meets(s, 0) && !row.contains(o)).ifPresent(row::add);
			}
		}

		if (row.size() == 1 || row.size() > ROW) {
			return self;
		}

		// The height that suits most of them; of two such, that of the first by number, whoever asks.
		row.sort(Comparator.comparingLong(s -> s.patch.id()));
		int y = 0;
		long most = 0;

		for (Site s : row) {
			long n = row.stream().filter(o -> Math.abs(o.y - s.y) <= STEP).count();

			if (n > most) {
				most = n;
				y = s.y;
			}
		}

		int at = y;
		return self.filter(s -> Math.abs(s.y - at) <= STEP).map(s -> new Site(s.patch, s.x0, s.z0, at));
	}

	/** The height of the ground that suits a place best, and how much is wrong with the place, 0 if it will do. */
	private record Found(int y, int wrong) {
	}

	private static final Found NOWHERE = new Found(0, Integer.MAX_VALUE);

	private Found look(Site at, boolean always) {
		int x = Scale.block(at.x());
		int z = Scale.block(at.z());
		int r = Scale.block(at.level());
		int wrong = near(x, z, r) ? 100 : 0;

		// From here on the dear questions, and for most it is over before they are asked.
		if (wrong > 0 && !always) {
			return NOWHERE;
		}

		NoiseBiomeResolver biomes = this.generator.getBiomeSource().createResolver(this.random.createClimateSampler(SamplerContext.EMPTY_UNCACHED));
		int sea = this.generator.getSeaLevel();
		int water = 0;

		for (int i = 0; i < SAMPLES; i++) {
			Holder<Biome> b = biomes.getNoiseBiome(QuartPos.fromBlock(across(x, r, i, true)), QuartPos.fromBlock(sea + ABOVE), QuartPos.fromBlock(across(z, r, i, false)));
			water += b.is(BiomeTags.IS_OCEAN) || b.is(BiomeTags.IS_RIVER) ? 1 : 0;
		}

		int[] tops = new int[SAMPLES];
		int pools = 0;

		for (int i = 0; i < SAMPLES; i++) {
			if (Math.max(water, pools) > POOLS && !always) {
				return NOWHERE;
			}

			NoiseColumn c = this.generator.getBaseColumn(across(x, r + HILL / 2, i, true), across(z, r + HILL / 2, i, false), this.height, this.random);
			BlockState top = c.getBlock(c.topBlockY());
			tops[i] = c.findTopSolidBlockY();
			pools += top != NoiseColumn.SOLID && top != NoiseColumn.AIR ? 1 : 0;
		}

		Arrays.sort(tops);
		int y = Math.max(tops[SAMPLES / 2], sea);
		int most = Math.max(y - tops[SAMPLES / 10], tops[SAMPLES - 1 - SAMPLES / 10] - y);
		int all = Math.max(y - tops[0], tops[SAMPLES - 1] - y);
		wrong += 10 * Math.max(0, Math.max(water, pools) - POOLS) + 3 * Math.max(0, most - RELIEF) + Math.max(0, all - 2 * RELIEF);
		return new Found(y, wrong);
	}

	/** Points spread evenly over a disc. */
	private static int across(int middle, int r, int i, boolean x) {
		double turn = i * TURN;
		return middle + (int) Math.round(r * Math.sqrt((i + 0.5) / SAMPLES) * (x ? Math.cos(turn) : Math.sin(turn)));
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
