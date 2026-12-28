package dev.throughput.world;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.WeakHashMap;
import java.util.concurrent.ConcurrentHashMap;
import net.minecraft.core.Holder;
import net.minecraft.core.QuartPos;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.tags.BiomeTags;
import net.minecraft.world.level.ChunkPos;
import net.minecraft.world.level.LevelHeightAccessor;
import net.minecraft.world.level.biome.Biome;
import net.minecraft.world.level.biome.NoiseBiomeResolver;
import net.minecraft.world.level.chunk.ChunkGenerator;
import net.minecraft.world.level.chunk.ChunkGeneratorStructureState;
import net.minecraft.world.level.levelgen.GenerationStep;
import net.minecraft.world.level.levelgen.NoiseColumn;
import net.minecraft.world.level.levelgen.RandomState;
import net.minecraft.world.level.levelgen.densityfunction.SamplerContext;
import net.minecraft.world.level.levelgen.structure.StructureSet;
import net.minecraft.world.level.levelgen.structure.placement.RandomSpreadStructurePlacement;

/**
 * Where in the land of one level the fields of {@link Deposits} come to lie, and how high.
 * That follows from the seed and the shape of the land before anything is dug or built in it,
 * so any chunk may ask first. Each is looked into once.
 */
final class Sites {
	/** Level ground round the ore, in tiles: room for a drill at the edge, and a belt past it. */
	static final int FLAT = 5;
	/** From there the land goes back to what it was, a block up or down in two along, over so many blocks at most. */
	static final int SLOPE = 24;
	/** The land may be so much higher or lower than a field in it, or the field is not there. */
	private static final int RELIEF = SLOPE / 2;
	/** Blocks between a field and the middle of a village or the like. */
	private static final int BUILT = 72;
	/** Places a field is tried at when its own will not do, and how far off they are; one a world begins with has to be somewhere. */
	private static final int NEAR_BY = 24;
	private static final int TRIES = 6;
	private static final int START_STEP = 24;
	private static final int START_TRIES = 160;
	private static final int SAMPLES = 20;
	/** Blocks above the sea at which to ask what kind of land it is: lower down the answer may be a cave. */
	private static final int ABOVE = 64;

	/** A patch with where its tiles are counted from, in tiles, and the height of the ground it lies in. */
	record Site(Deposits.Patch patch, int x0, int z0, int y) {
		int x() {
			return this.x0 + this.patch.x();
		}

		int z() {
			return this.z0 + this.patch.z();
		}

		/** Blocks from the middle to where the land is as it was. */
		int reach() {
			return Scale.block(this.patch.reach() + FLAT) + SLOPE;
		}

		boolean touches(int minX, int minZ, int maxX, int maxZ, int more) {
			int r = reach() + more;
			return Scale.block(x()) + r >= minX && Scale.block(x()) - r <= maxX && Scale.block(z()) + r >= minZ && Scale.block(z()) - r <= maxZ;
		}
	}

	private static final Map<ChunkGeneratorStructureState, Sites> LEVELS = new WeakHashMap<>();

	private final Deposits deposits;
	private final long seed;
	private final ChunkGenerator generator;
	private final RandomState random;
	private final LevelHeightAccessor height;
	private final ChunkGeneratorStructureState structures;
	private final List<StructureSet> built;
	/** The tile that the deposits count from. */
	private final int zeroX;
	private final int zeroZ;
	private final Map<Long, Optional<Site>> known = new ConcurrentHashMap<>();
	private volatile List<Site> start;

	Sites(Deposits deposits, ChunkGenerator generator, ChunkGeneratorStructureState structures, LevelHeightAccessor height) {
		this.deposits = deposits;
		this.generator = generator;
		this.structures = structures;
		this.random = structures.randomState();
		this.seed = structures.getLevelSeed();
		this.height = height;
		this.zeroX = Scale.tile(structures.getDimensionOrigin().getMiddleBlockX());
		this.zeroZ = Scale.tile(structures.getDimensionOrigin().getMiddleBlockZ());
		this.built = structures.possibleStructureSets().stream().map(Holder::value)
				.filter(s -> s.placement() instanceof RandomSpreadStructurePlacement
						&& s.structures().stream().anyMatch(e -> e.structure().value().step() == GenerationStep.Decoration.SURFACE_STRUCTURES))
				.toList();
	}

	static Sites of(ServerLevel level) {
		ChunkGeneratorStructureState key = level.getChunkSource().getGeneratorState();

		synchronized (LEVELS) {
			return LEVELS.computeIfAbsent(key, k -> new Sites(Deposits.CURRENT, level.getChunkSource().getGenerator(), k, level));
		}
	}

	/** Those that change anything of a rectangle of blocks. */
	List<Site> within(int minX, int minZ, int maxX, int maxZ) {
		List<Site> out = new ArrayList<>(0);

		for (Site s : start()) {
			if (s.touches(minX, minZ, maxX, maxZ, 0)) {
				out.add(s);
			}
		}

		int more = Scale.tile(SLOPE + NEAR_BY) + FLAT + 1;

		for (Deposits.Patch p : this.deposits.within(this.seed, Scale.tile(minX) - more - this.zeroX, Scale.tile(minZ) - more - this.zeroZ,
				Scale.tile(maxX) + more - this.zeroX, Scale.tile(maxZ) + more - this.zeroZ)) {
			if (!p.start()) {
				this.known.computeIfAbsent(p.id(), id -> find(p)).filter(s -> s.touches(minX, minZ, maxX, maxZ, 0)).ifPresent(out::add);
			}
		}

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
		// The middle of the world is for whoever comes into it.
		int far = 1 << 10;

		for (Deposits.Patch p : this.deposits.within(this.seed, -far, -far, far, far)) {
			if (!p.start()) {
				continue;
			}

			Site best = null;
			double least = Double.MAX_VALUE;

			for (int i = 0; i < START_TRIES && least > RELIEF; i++) {
				Site at = moved(p, i, START_STEP);

				if (out.stream().anyMatch(o -> o.touches(Scale.block(at.x()) - at.reach(), Scale.block(at.z()) - at.reach(), Scale.block(at.x()) + at.reach(),
						Scale.block(at.z()) + at.reach(), -SLOPE))) {
					continue;
				}

				Found f = look(at, true);

				if (f.wrong < least) {
					least = f.wrong;
					best = new Site(p, at.x0, at.z0, f.y);
				}
			}

			if (best != null) {
				out.add(best);
			}
		}

		return List.copyOf(out);
	}

	/** The i-th place to try, on a spiral out from its own. */
	private Site moved(Deposits.Patch p, int i, int step) {
		double r = step * Math.sqrt(i);
		double turn = i * 2.399963;
		return new Site(p, this.zeroX + Scale.tile((int) Math.round(r * Math.cos(turn))), this.zeroZ + Scale.tile((int) Math.round(r * Math.sin(turn))), 0);
	}

	private Optional<Site> find(Deposits.Patch p) {
		for (int i = 0; i < TRIES; i++) {
			Site at = moved(p, i, NEAR_BY * 2 / 5);

			// Its own neighbours are the generator's care, those of the start are where that did not put them.
			if (start().stream().anyMatch(o -> o.touches(Scale.block(at.x()) - at.reach(), Scale.block(at.z()) - at.reach(), Scale.block(at.x()) + at.reach(),
					Scale.block(at.z()) + at.reach(), 0))) {
				continue;
			}

			Found f = look(at, false);

			if (f.wrong <= RELIEF) {
				return Optional.of(new Site(p, at.x0, at.z0, f.y));
			}
		}

		return Optional.empty();
	}

	/** The height of the ground that suits a place best, and how much is wrong with it: blocks the land differs from that, and far more for water. */
	private record Found(int y, double wrong) {
	}

	private Found look(Site at, boolean always) {
		int x = Scale.block(at.x());
		int z = Scale.block(at.z());
		int r = Scale.block(at.patch.reach() + FLAT);
		double wrong = near(x, z, r) ? 100 : 0;

		if (wrong > 0 && !always) {
			return new Found(0, wrong);
		}

		NoiseBiomeResolver biomes = this.generator.getBiomeSource().createResolver(this.random.createClimateSampler(SamplerContext.EMPTY_UNCACHED));
		int sea = this.generator.getSeaLevel();

		for (int i = 0; i < SAMPLES; i++) {
			Holder<Biome> b = biomes.getNoiseBiome(QuartPos.fromBlock(across(x, r, i, true)), QuartPos.fromBlock(sea + ABOVE), QuartPos.fromBlock(across(z, r, i, false)));

			if (b.is(BiomeTags.IS_OCEAN) || b.is(BiomeTags.IS_RIVER)) {
				wrong += 40;

				if (!always) {
					return new Found(0, wrong);
				}
			}
		}

		int[] tops = new int[SAMPLES];

		for (int i = 0; i < SAMPLES; i++) {
			NoiseColumn c = this.generator.getBaseColumn(across(x, r + SLOPE / 2, i, true), across(z, r + SLOPE / 2, i, false), this.height, this.random);
			tops[i] = c.findTopSolidBlockY();
			wrong += c.topBlockY() > tops[i] ? 20 : 0;

			if (wrong > RELIEF && !always) {
				return new Found(0, wrong);
			}
		}

		Arrays.sort(tops);
		int y = Math.max(tops[SAMPLES / 2], sea);
		return new Found(y, wrong + Math.max(tops[SAMPLES - 1] - y, y - tops[0]));
	}

	/** Points spread evenly over a disc. */
	private static int across(int middle, int r, int i, boolean x) {
		double turn = i * 2.399963;
		return middle + (int) Math.round(r * Math.sqrt((i + 0.5) / SAMPLES) * (x ? Math.cos(turn) : Math.sin(turn)));
	}

	/** Whether Minecraft means to build something on the ground close by. */
	private boolean near(int x, int z, int r) {
		int cx0 = x - r - BUILT >> 4;
		int cz0 = z - r - BUILT >> 4;
		int cx1 = x + r + BUILT >> 4;
		int cz1 = z + r + BUILT >> 4;

		for (StructureSet set : this.built) {
			RandomSpreadStructurePlacement p = (RandomSpreadStructurePlacement) set.placement();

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
