package dev.throughput.world;

import com.mojang.datafixers.kinds.App;
import com.mojang.serialization.Codec;
import com.mojang.serialization.codecs.RecordCodecBuilder;
import dev.throughput.nat.ChunkData;
import dev.throughput.nat.Land;
import dev.throughput.nat.Layout;
import dev.throughput.sim.Action;
import dev.throughput.sim.SimHost;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Comparator;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.concurrent.ConcurrentHashMap;
import java.util.function.Function;
import java.util.stream.Stream;
import net.minecraft.server.MinecraftServer;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.level.ChunkPos;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.gamerules.GameRules;
import org.jspecify.annotations.Nullable;

/**
 * The flat kind of world: its overworld is a surface of the core, whose land the core makes up from the world's seed and
 * opens chunk by chunk as players come near. What the land is like is kept with the generator in the world's own data, so
 * it is there before any core is, and stays as it was chosen.
 */
public final class FactoryLand {
	/** Of the surface: the whole of the overworld, not a level of it. */
	public static final String NAME = Level.OVERWORLD.identifier().toString();
	/** The first there is. */
	public static final int SURFACE = 0;

	/** Of what one can have in the stomach. */
	private static final int FULL = 20;

	/** What a player has on them who comes here for the first time: enough to dig, smelt and move the first plates. */
	public static final Map<String, Integer> OUTFIT = new LinkedHashMap<>();

	static {
		OUTFIT.put("burner-mining-drill", 4);
		OUTFIT.put("stone-furnace", 4);
		OUTFIT.put("burner-inserter", 10);
		OUTFIT.put("transport-belt", 100);
		OUTFIT.put("wooden-chest", 2);
		OUTFIT.put("coal", 50);
		OUTFIT.put("iron-plate", 50);
	}

	/**
	 * How much of what there is; the seed is the world's. {@code ores} are by {@link Land.Ore}, {@code generation} is that of the land's
	 * numbers ({@link Land.Settings}). A world that does not say was begun before there were any.
	 */
	public record Plenty(List<Land.Dial> ores, Land.Dial water, Land.Dial trees, Land.Dial cliffs, Land.Dial nests, int generation) {
		public static final Plenty USUAL = new Plenty(Collections.nCopies(Layout.LAND_KINDS, Land.Dial.USUAL), Land.Dial.USUAL, Land.Dial.USUAL, Land.Dial.USUAL, Land.Dial.USUAL, Layout.LAND_NEWEST);
		private static final Codec<Integer> PART = Codec.intRange(0, 0xFFFF);
		private static final Codec<Land.Dial> DIAL = RecordCodecBuilder.create(i -> i.group(
				PART.optionalFieldOf("frequency", 256).forGetter(Land.Dial::frequency),
				PART.optionalFieldOf("size", 256).forGetter(Land.Dial::size),
				PART.optionalFieldOf("richness", 256).forGetter(Land.Dial::richness)
		).apply(i, Land.Dial::new));
		/** What is not said is as usual. */
		public static final Codec<Plenty> CODEC = RecordCodecBuilder.create(i -> i.group(
				DIAL.listOf(Layout.LAND_KINDS, Layout.LAND_KINDS).optionalFieldOf("ores", USUAL.ores).forGetter(Plenty::ores),
				one("water", Plenty::water), one("trees", Plenty::trees), one("cliffs", Plenty::cliffs), one("nests", Plenty::nests),
				Codec.intRange(0, Layout.LAND_NEWEST).optionalFieldOf("generation", 0).forGetter(Plenty::generation)
		).apply(i, Plenty::new));

		private static App<RecordCodecBuilder.Mu<Plenty>, Land.Dial> one(String name, Function<Plenty, Land.Dial> get) {
			return DIAL.optionalFieldOf(name, Land.Dial.USUAL).forGetter(get);
		}

		Land.Settings of(long seed) {
			return new Land.Settings(seed, this.ores, Collections.nCopies(Layout.LAND_KINDS, 0), this.water, this.trees, this.cliffs, this.nests, this.generation);
		}
	}

	private FactoryLand() {
	}

	/** What the land of a world is to be like, or null if it is not of this kind. */
	static @Nullable Plenty of(MinecraftServer server) {
		ServerLevel level = server.overworld();
		return level != null && level.getChunkSource().getGenerator() instanceof SimChunkGenerator g ? g.land() : null;
	}

	/** Whether a world is of this kind. */
	public static boolean is(MinecraftServer server) {
		return of(server) != null;
	}

	/** The land of a world of this kind, or null. */
	public static @Nullable Land land(MinecraftServer server) {
		Plenty land = of(server);
		return land == null ? null : new Land(land.of(server.overworld().getSeed()));
	}

	/** How far {@link #nearest} looks, in tiles: far more than there is between two patches of the rarest kind. */
	private static final int SEARCH = 8192;

	/** The patch or field of wells whose middle is nearest to a tile, of those that have any left: some lie in a lake. Any thread. */
	public static Optional<Land.Patch> nearest(SimHost host, Land land, int x, int z, Land.Ore ore) {
		for (int r = 128; r <= SEARCH; r *= 2) {
			int most = r;
			Optional<Land.Patch> found = land.patches(x - r, z - r, x + r, z + r).stream().filter(p -> p.ore() == ore && far(p, x, z) <= most)
					.sorted(Comparator.comparingDouble(p -> far(p, x, z))).filter(p -> any(host, p)).findFirst();

			if (found.isPresent()) {
				return found;
			}
		}

		return Optional.empty();
	}

	/** The sim knows what a chunk will have in it before anybody has been there. The middle comes first: there it lasts longest. */
	private static boolean any(SimHost host, Land.Patch p) {
		return holds(host, p, p.x() >> 5, p.z() >> 5) || chunks(p).anyMatch(c -> holds(host, p, c.x(), c.z()));
	}

	private static boolean holds(SimHost host, Land.Patch p, int cx, int cz) {
		for (ChunkData.Ore o : host.read(SURFACE, cx, cz).data().ore) {
			if (host.protos().resources.get(o.resource()).name().equals(p.ore().resource)
					&& Math.hypot((cx << 5) + o.tile() % Layout.CHUNK - p.x(), (cz << 5) + o.tile() / Layout.CHUNK - p.z()) <= p.reach() + 1) {
				return true;
			}
		}

		return false;
	}

	/** The sim chunks that a patch may reach into. */
	private static Stream<ChunkPos> chunks(Land.Patch p) {
		return ChunkPos.rangeClosed(new ChunkPos(p.x() - p.reach() >> 5, p.z() - p.reach() >> 5), new ChunkPos(p.x() + p.reach() >> 5, p.z() + p.reach() >> 5));
	}

	/** What a patch was made with, by patch, of those somebody has asked about in the land of this seed. */
	private record Known(long seed, Plenty land, Map<Long, Long> amounts) {
	}

	private static volatile @Nullable Known known;

	/** As {@link Sites#fields}. */
	static List<Sites.Field> fields(SimHost host, MinecraftServer server, int minX, int minZ, int maxX, int maxZ) {
		Plenty plenty = of(server);
		long seed = server.overworld().getSeed();

		if (plenty == null) {
			return List.of();
		}

		Known k = known;

		if (k == null || k.seed != seed || !k.land.equals(plenty)) {
			known = k = new Known(seed, plenty, new ConcurrentHashMap<>());
		}

		Land land = new Land(plenty.of(seed));
		List<Sites.Field> out = new ArrayList<>();

		for (Land.Patch p : land.patches(Scale.tile(minX), Scale.tile(minZ), Scale.tile(maxX) + 1, Scale.tile(maxZ) + 1)) {
			long amount = k.amounts.computeIfAbsent(p.id(), id -> amount(host, land, p));

			if (amount > 0) {
				out.add(new Sites.Field(p.ore(), Scale.block(p.x()), Surfaces.PART_Y - 1, Scale.block(p.z()), Scale.block(p.reach()), amount));
			}
		}

		return out;
	}

	/** What of a patch does not lie under water. */
	private static long amount(SimHost host, Land land, Land.Patch p) {
		int[] tiles = new int[Layout.CHUNK * Layout.CHUNK];
		return chunks(p).mapToLong(c -> {
			int x = c.x() << 5;
			int z = c.z() << 5;
			long sum = 0;
			List<Land.Well> wells = land.patch(p, x, z, x + Layout.CHUNK, z + Layout.CHUNK, tiles);
			ChunkData ground = null;

			for (int i = 0; i < tiles.length; i++) {
				if (tiles[i] > 0) {
					ground = ground == null ? host.read(SURFACE, c.x(), c.z()).data() : ground;
					sum += wet(host, ground, i % Layout.CHUNK, i / Layout.CHUNK) ? 0 : tiles[i];
				}
			}

			for (Land.Well w : wells) {
				ground = ground == null ? host.read(SURFACE, c.x(), c.z()).data() : ground;
				sum += wet(host, ground, w.x(), w.z()) ? 0 : w.percent();
			}

			return sum;
		}).sum();
	}

	private static boolean wet(SimHost host, ChunkData c, int x, int z) {
		int tile = c.tile(x, z);
		return tile != Layout.TILE_NONE && host.protos().tiles.get(tile).ground() == Layout.GROUND_WATER;
	}

	private static double far(Land.Patch p, int x, int z) {
		return Math.hypot(p.x() - x, p.z() - z);
	}

	/** Told of every core that begins with nothing built. */
	public static void begun(MinecraftServer server, SimHost host) {
		Plenty land = of(server);

		if (land == null || !host.protos().surfaces.isEmpty()) {
			return;
		}

		host.tell(Action.openLand(NAME, land.of(server.overworld().getSeed())));

		// Who comes by here of his own accord does so in the other kinds of world.
		for (var rule : List.of(GameRules.SPAWN_WANDERING_TRADERS, GameRules.SPAWN_PATROLS, GameRules.SPAWN_PHANTOMS)) {
			server.getGameRules().set(rule, false, server);
		}
	}

	/** Nothing to eat grows or runs about in this land, so nobody gets hungry in it. They heal no quicker than one who has eaten. */
	public static void feed(MinecraftServer server) {
		for (ServerPlayer p : server.getPlayerList().getPlayers()) {
			if (p.getFoodData().getFoodLevel() < FULL && wild(p.level())) {
				p.getFoodData().setFoodLevel(FULL);
			}
		}
	}

	/** Whether the core has the land of a surface made up as it goes. */
	public static boolean wild(int surface) {
		return surface == SURFACE && Surfaces.of(Level.OVERWORLD) == surface;
	}

	/** The same of a level, for which there may be no core yet. */
	public static boolean wild(ServerLevel level) {
		return level.dimension() == Level.OVERWORLD && wild(SURFACE) && is(level.getServer());
	}
}
