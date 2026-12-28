package dev.throughput.test;

import dev.throughput.Throughput;
import dev.throughput.client.Interaction;
import dev.throughput.client.ThroughputClient;
import dev.throughput.nat.ChunkData;
import dev.throughput.nat.Layout;
import dev.throughput.nat.NativeWorld;
import dev.throughput.nat.Protos;
import dev.throughput.nat.SectionFrame;
import dev.throughput.sim.Action;
import dev.throughput.sim.SimHost;
import dev.throughput.world.LayerGenerator;
import dev.throughput.world.ModelBox;
import dev.throughput.world.ModelInfo;
import dev.throughput.world.Planet;
import dev.throughput.world.Scale;
import dev.throughput.world.Surfaces;
import dev.throughput.world.Terrain;
import java.lang.reflect.Field;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.EnumSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.TreeMap;
import java.util.function.BiFunction;
import net.fabricmc.fabric.api.client.gametest.v1.FabricClientGameTest;
import net.fabricmc.fabric.api.client.gametest.v1.context.ClientGameTestContext;
import net.fabricmc.fabric.api.client.gametest.v1.context.TestSingleplayerContext;
import net.fabricmc.fabric.api.client.gametest.v1.screenshot.TestScreenshotOptions;
import net.fabricmc.fabric.api.client.gametest.v1.world.TestWorldSave;
import net.minecraft.core.BlockPos;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.chunk.LevelChunk;
import net.minecraft.world.level.chunk.status.ChunkStatus;
import net.minecraft.world.level.levelgen.Heightmap;
import net.minecraft.world.level.material.FluidState;
import net.minecraft.world.level.saveddata.WanderingTraderData;
import org.jspecify.annotations.Nullable;

/** Photographs the natural world of every planet of a factory given with {@code -Pland=}. Does nothing otherwise. */
public final class LandscapeTest implements FabricClientGameTest {
	/** Nobody's in particular, so that the core takes the players'; number 0 is the enemy's. */
	private static final int OWN_FORCE = 255;
	/** Nobody the game knows: the core wants every action of a player numbered, and these are not the player's. */
	private static final int TESTER = 60_000;
	private static int seq;
	/** From a block of water: planks in it, and on the way to the land a tower and a pit. Filled in by {@link #lake}. */
	private static final List<BlockPos> TOUCHED = new ArrayList<>();
	private ClientGameTestContext context;
	private TestSingleplayerContext game;

	@Override
	public void runTest(ClientGameTestContext context) {
		String factory = System.getProperty("throughput.test.land");

		if (factory == null) {
			return;
		}

		this.context = context;
		String only = System.getenv().getOrDefault("TP_LAND", "nauvis,vulcanus,fulgora,gleba,aquilo,platform-1");
		context.runOnClient(mc -> {
			mc.options.renderDistance().set(16);
			// The game draws a vignette at the size of its window, not of the picture.
			mc.options.vignette().set(false);
			mc.options.broadcastOptions();
		});

		TestWorldSave save;
		BlockPos shore = null;
		int surface;

		try (TestSingleplayerContext g = context.worldBuilder().create()) {
			this.game = g;
			save = g.getWorldSave();
			command("gamemode spectator @a");
			command("weather clear");
			command("throughput open " + factory);
			g.getServer().runOnServer(s -> {
				int first = SimHost.active().protos().surfaces.size();
				foreign(SimHost.active(), first, "gleba", new String[] {"gleba-deep-lake", "wetland-green-slime", "lowland-olive-blubber", "lowland-pale-green",
						"midland-turquoise-bark", "midland-yellow-crust", "highland-dark-rock"});
				foreign(SimHost.active(), first + 1, "aquilo", new String[] {"ammoniacal-ocean", "brash-ice", "ice-smooth", "snow-flat", "snow-patchy", "dust-flat",
						"snow-crests"});
			});
			context.waitTicks(20);

			for (String name : only.split(",")) {
				if (!name.equals("base") && !name.equals("wood")) {
					planet(name);
				}
			}

			surface = g.getServer().computeOnServer(s -> surface(SimHost.active(), "nauvis"));

			if (only.contains("nauvis") || only.contains("base")) {
				base(surface);
				fish(surface);
				floor(surface);
				minute(surface);
				rain(surface);
			}

			if (only.contains("nauvis")) {
				shore = lake(surface);
				touch(surface, shore);
			}

			if (only.contains("nauvis") || only.contains("wood")) {
				wood(surface);
			}
		}

		if (shore != null) {
			try (TestSingleplayerContext g = save.open()) {
				this.game = g;
				kept(surface, shore);
			}
		}

		check(WRONG.isEmpty(), WRONG.size() + " things are wrong: " + String.join("; ", WRONG.subList(0, Math.min(20, WRONG.size()))));
	}

	/** On foot from the south at the trunk of one tree of each kind: it stops one, and not a block before it. */
	private void wood(int surface) {
		List<ChunkData.Entity> trees = ask(surface, LandscapeTest::free);
		check(trees.size() > 5, "kinds of trees to walk at");
		String in = "execute in " + Surfaces.dimension(surface).identifier() + " run ";
		command("gamemode creative @a");

		for (ChunkData.Entity e : trees) {
			Protos.EntityProto p = ask(surface, (h, l) -> h.protos().entity(e.proto()));
			double x = Scale.blocks(stands(e, p, true));
			double z = Scale.blocks(stands(e, p, false));
			go(in, surface, x, Surfaces.PART_Y, z + 5, 180, 10, 60);
			this.context.runOnClient(mc -> {
				mc.player.getAbilities().flying = false;
				mc.player.onUpdateAbilities();
			});
			this.context.waitTicks(10);
			this.context.getInput().holdKeyFor(o -> o.keyUp, 40);
			double stood = this.context.computeOnClient(mc -> mc.player.getZ()) - z;
			Throughput.LOG.info("LAND walked at a {} at {}, {} and stood {} blocks from its middle", p.name(), e.x() / 256.0, e.z() / 256.0, stood);
			shot("walk-" + p.name());

			if (stood < 0.3 || stood > 1.8) {
				WRONG.add("a " + p.name() + " stopped one " + stood + " blocks from its middle");
			}
		}

		command("gamemode spectator @a");

		// The one furthest out over the water, and the one nearest to where two game chunks meet, whose meshes are two.
		double[][] edges = ask(surface, LandscapeTest::edges);
		over(surface, edges[0][0], edges[0][1], new double[] {0, -1}, 4, 1, 2, 18, "nauvis-tree-shore");
		over(surface, edges[1][0], edges[1][1], new double[] {0, -1}, 4, 1, 2, 18, "nauvis-tree-seam");
		Throughput.LOG.info("LAND a tree {} tiles from water, one {} from a seam", edges[0][2], edges[1][2]);
	}

	/** Where a tree is drawn, in tiles to the east or else to the south. */
	private static double stands(ChunkData.Entity e, Protos.EntityProto p, boolean east) {
		int first = east ? e.minX(p) : e.minZ(p);
		int tiles = east ? p.w() : p.h();
		return first + tiles / 2.0 + ModelInfo.of(p.name()).wild().stray(e.x(), e.z(), first, tiles, east);
	}

	/** The tree nearest to water, and the one nearest to a seam: x, z and how far that is, in tiles. */
	private static double[][] edges(SimHost host, ServerLevel level) {
		int surface = Surfaces.of(level);
		int seam = 16 / Scale.BLOCKS_PER_TILE;
		double[][] best = {{0, 0, 99}, {0, 0, 99}};

		for (int cz = -FAR; cz < FAR; cz++) {
			for (int cx = -FAR; cx < FAR; cx++) {
				for (ChunkData.Entity e : host.chunk(surface, cx, cz).data().entities) {
					Protos.EntityProto p = host.protos().entity(e.proto());

					if (p.entityClass() != Layout.CLASS_TREE || !stands(ModelInfo.of(p.name()))) {
						continue;
					}

					double x = stands(e, p, true);
					double z = stands(e, p, false);
					double off = Math.abs(x / seam - Math.rint(x / seam)) * seam;

					if (off < best[1][2]) {
						best[1] = new double[] {x, z, off};
					}

					for (int i = 0; i < 4; i++) {
						int wx = (int) Math.floor(x) + (i == 0 ? 1 : i == 1 ? -1 : 0);
						int wz = (int) Math.floor(z) + (i == 2 ? 1 : i == 3 ? -1 : 0);
						double far = i == 0 ? wx - x : i == 1 ? x - wx - 1 : i == 2 ? wz - z : z - wz - 1;

						if (far < best[0][2] && wet(host, surface, wx, wz)) {
							best[0] = new double[] {x, z, far};
						}
					}
				}
			}
		}

		return best;
	}

	/** Whether it is a tree with a trunk that stands: one steps over what lies. */
	private static boolean stands(@Nullable ModelInfo m) {
		return m != null && m.wild() != null && m.rocks() == null && m.boxes().stream().anyMatch(b -> b.bounds()[4] > ModelBox.UNITS / 2);
	}

	/** The first tree of each kind that has nothing but dry land for five tiles to its south. */
	private static List<ChunkData.Entity> free(SimHost host, ServerLevel level) {
		int surface = Surfaces.of(level);
		Map<String, ChunkData.Entity> found = new TreeMap<>();

		for (int cz = -FAR; cz < FAR; cz++) {
			for (int cx = -FAR; cx < FAR; cx++) {
				ChunkData data = host.chunk(surface, cx, cz).data();

				for (ChunkData.Entity e : data.entities) {
					Protos.EntityProto p = host.protos().entity(e.proto());
					int x = e.x() >> 8;
					int z = e.z() >> 8;

					if (p.entityClass() != Layout.CLASS_TREE || found.containsKey(p.name()) || (x & 31) < 3 || (x & 31) > 28 || (z & 31) > 24 || (z & 31) < 2) {
						continue;
					}

					if (!stands(ModelInfo.of(p.name())) || Arrays.stream(data.entities).anyMatch(
							o -> o.id() != e.id() && Math.abs(o.x() - e.x()) < 3 * 256 && o.z() > e.z() - 256 && o.z() < e.z() + 7 * 256)) {
						continue;
					}

					boolean dry = true;

					for (int i = 0; i < 18; i++) {
						dry &= !wet(host, surface, x - 1 + i % 3, z + i / 3);
					}

					if (dry) {
						found.put(p.name(), e);
					}
				}
			}
		}

		return List.copyOf(found.values());
	}

	/** What a player digs and builds on the ground and in a lake: the height maps follow. */
	private void touch(int surface, BlockPos water) {
		ask(surface, (h, l) -> {
			for (BlockPos p : TOUCHED) {
				l.setBlock(water.offset(p), planks(p) ? Blocks.OAK_PLANKS.defaultBlockState() : Blocks.AIR.defaultBlockState(), Block.UPDATE_ALL);
			}

			return null;
		});
		this.context.waitTicks(20);
		kept(surface, water);
	}

	private static boolean planks(BlockPos touched) {
		return touched.getY() > 0 || touched.equals(BlockPos.ZERO);
	}

	/** That it is all still there, and the height maps are right. */
	private void kept(int surface, BlockPos water) {
		go("execute in " + Surfaces.dimension(surface).identifier() + " run ", surface, water.getX(), Surfaces.PART_Y + 8, water.getZ(), 0, 40, 60);
		ask(surface, (h, l) -> {
			for (BlockPos p : TOUCHED) {
				BlockState is = l.getBlockState(water.offset(p));
				check(planks(p) ? is.is(Blocks.OAK_PLANKS) : is.isAir(), "what a player did at " + p + " is still so, and not " + is);
			}

			heights(l, "touched");
			return null;
		});
	}

	private void command(String line) {
		this.game.getServer().runCommand(line);
	}

	/** A planet the factory has never been to: an island of each kind of ground, from the water up. */
	private static void foreign(SimHost host, int surface, String name, String[] kinds) {
		try {
			Field w = SimHost.class.getDeclaredField("world");
			w.setAccessible(true);
			NativeWorld world = (NativeWorld) w.get(host);
			world.pushAction(Action.createSurface().encode(0, TESTER, ++seq));
			List<String> tiles = host.protos().tiles.stream().map(Protos.TileProto::name).toList();

			for (int cz = -5; cz < 5; cz++) {
				for (int cx = -5; cx < 5; cx++) {
					int[] of = new int[1024];

					for (int i = 0; i < 1024; i++) {
						double x = cx * 32 + i % 32;
						double z = cz * 32 + i / 32;
						double high = 2.6 + 1.8 * Math.sin(x / 17) * Math.cos(z / 23) + 1.4 * Math.sin(x / 41 + z / 29) + 0.7 * Math.sin(x / 7 - z / 9);
						of[i] = tiles.indexOf(kinds[Math.clamp((int) high, 0, kinds.length - 1)]);
					}

					world.pushAction(Action.setTiles(surface, cx, cz, of).encode(0, TESTER, ++seq));
				}
			}

			NAMES[surface] = name;
		} catch (ReflectiveOperationException e) {
			throw new AssertionError(e);
		}
	}

	/** Sim chunks from the middle to look through for something. */
	private static final int FAR = 64;
	/** A view of the core that nothing else here uses. */
	private static final int VIEW = 3;
	/** Height maps found wrong. Told at the end, so that everything else is looked at too. */
	private static final List<String> WRONG = new ArrayList<>();
	private static final String[] NAMES = new String[Surfaces.POOL];

	/** Surfaces made by an action have no name, so they are told what planet they are. */
	private static int surface(SimHost host, String name) {
		for (int i = 0; i < NAMES.length; i++) {
			if (name.equals(NAMES[i])) {
				try {
					Field f = Terrain.Rules.class.getDeclaredField("planets");
					f.setAccessible(true);
					((Planet[]) f.get(host.rules()))[i] = Planet.of(name);
				} catch (ReflectiveOperationException e) {
					throw new AssertionError(e);
				}

				return i;
			}
		}

		return host.protos().surfaces.stream().map(Protos.SurfaceProto::name).toList().indexOf(name);
	}

	private void planet(String name) {
		int surface = this.game.getServer().computeOnServer(s -> surface(SimHost.active(), name));
		String in = "execute in " + Surfaces.dimension(surface).identifier() + " run ";
		long chunks = LayerGenerator.CHUNKS.sum();
		long nanos = LayerGenerator.NANOS.sum();
		int[] shore = this.game.getServer().computeOnServer(s -> shore(SimHost.active(), surface));
		int[] edge = this.game.getServer().computeOnServer(s -> edge(SimHost.active(), surface));
		int[] at = shore == null ? new int[] {0, 0, 0, 1} : shore;
		float yaw = (float) Math.toDegrees(Math.atan2(-at[2], at[3]));
		double x = Scale.blocks(at[0] + 0.5);
		double z = Scale.blocks(at[1] + 0.5);

		go(in, surface, x - at[2] * 30, 112, z - at[3] * 30, yaw, 40, 200);
		hour(surface, 4500);
		shot(name + "-above");
		go(in, surface, x, 190, z, 180, 90, 60);
		hour(surface, 6000);
		shot(name + "-map");

		if (shore != null) {
			go(in, surface, x - at[2] * 3, Surfaces.PART_Y, z - at[3] * 3, yaw, 14, 60);
			hour(surface, 4500);
			shot(name + "-shore");
			go(in, surface, x + at[2] * 2.5, Surfaces.PART_Y, z + at[3] * 2.5, yaw + 75, 22, 40);
			hour(surface, 4500);
			shot(name + "-along");
			go(in, surface, x + at[2] * 9, Surfaces.GROUND_Y - 2.4, z + at[3] * 9, yaw + 215, -4, 40);
			hour(surface, 4500);
			shot(name + "-under");
			go(in, surface, x - at[2] * 3, Surfaces.PART_Y, z - at[3] * 3, yaw, 4, 20);
			hour(surface, 18000);
			shot(name + "-night");
		}

		if (edge != null) {
			go(in, surface, Scale.blocks(edge[0]), 100, Scale.blocks(edge[1]), (float) Math.toDegrees(Math.atan2(-edge[2], edge[3])), 22, 160);
			hour(surface, 4500);
			shot(name + "-edge");
		}

		int[] wood = ask(surface, (h, l) -> trees(h, surface, name));

		if (wood != null) {
			go(in, surface, Scale.blocks(wood[0]), Surfaces.PART_Y + 14, Scale.blocks(wood[1] + 26), 180, 24, 100);
			hour(surface, 4500);
			shot(name + "-trees");
		}

		ask(surface, (h, l) -> {
			heights(l, name);
			return null;
		});
		int made = (int) (LayerGenerator.CHUNKS.sum() - chunks);
		Throughput.LOG.info("LAND {}: {} chunks, {} ms each", name, made,
				String.format(Locale.ROOT, "%.3f", made == 0 ? 0 : (LayerGenerator.NANOS.sum() - nanos) / 1e6 / made));
	}

	/** That every tree and rock of a surface stands on land; the middle of the chunk with the most of them, or null if there are none. */
	private static int @Nullable [] trees(SimHost host, int surface, String name) {
		Map<String, Integer> on = new TreeMap<>();
		int most = 0;
		int rocks = 0;
		int[] where = null;

		for (int cz = -FAR; cz < FAR; cz++) {
			for (int cx = -FAR; cx < FAR; cx++) {
				ChunkData data = host.chunk(surface, cx, cz).data();
				int n = 0;

				for (ChunkData.Entity e : data.entities) {
					// A chunk lists what reaches into it from its neighbours too.
					if (e.x() >> 13 != cx || e.z() >> 13 != cz) {
						continue;
					}

					String thing = host.protos().entity(e.proto()).name();
					ModelInfo model = ModelInfo.of(thing);

					// They lie off the grid: what counts is their middle.
					if (model != null && model.rocks() != null) {
						rocks++;

						// Creatures die in lava too, and lightning strikes the sea.
						if (!thing.endsWith("-corpse") && !thing.startsWith("fulgurite") && wet(host, surface, e.x() >> 8, e.z() >> 8)) {
							WRONG.add(name + ": " + thing + " in water at " + (e.x() >> 8) + ", " + (e.z() >> 8));
						}
					}

					if (host.protos().entity(e.proto()).entityClass() == Layout.CLASS_TREE) {
						int tile = data.tile(e.x() >> 8, e.z() >> 8);
						on.merge(tile == Layout.TILE_NONE ? "nothing" : host.protos().tiles.get(tile).name(), 1, Integer::sum);
						check(tile == Layout.TILE_NONE ? edge(host, surface, e.x() >> 8, e.z() >> 8) : !wet(host, surface, e.x() >> 8, e.z() >> 8),
								"a tree in water or in the unknown at " + (e.x() >> 8) + ", " + (e.z() >> 8));
						n++;
					}
				}

				if (n > most) {
					most = n;
					where = new int[] {cx * 32 + 16, cz * 32 + 16};
				}
			}
		}

		Throughput.LOG.info("TREES {}: {} on {}", name, on.values().stream().mapToInt(i -> i).sum(), on);
		Throughput.LOG.info("ROCKS {}: {}", name, rocks);
		return where;
	}

	/** The height maps laid with the chunks are those the game would find itself. */
	private static void heights(ServerLevel level, String name) {
		BlockPos at = level.players().getFirst().blockPosition();
		int seen = 0;

		for (int z = -8; z <= 8; z++) {
			for (int x = -8; x <= 8; x++) {
				LevelChunk chunk = level.getChunkSource().getChunkNow((at.getX() >> 4) + x, (at.getZ() >> 4) + z);

				if (chunk == null) {
					continue;
				}

				seen++;

				for (Heightmap.Types t : ChunkStatus.FINAL_HEIGHTMAPS) {
					long[] map = chunk.getOrCreateHeightmapUnprimed(t).getRawData();
					long[] laid = map.clone();
					Arrays.fill(map, 0);
					Heightmap.primeHeightmaps(chunk, EnumSet.of(t));

					if (!Arrays.equals(laid, map)) {
						WRONG.add(name + ": " + t + " of chunk " + chunk.getPos());
						// As it was, for the next look at it.
						System.arraycopy(laid, 0, map, 0, map.length);
					}
				}
			}
		}

		Throughput.LOG.info("LAND {}: height maps of {} chunks looked at, {} wrong so far", name, seen, WRONG.size());
		check(seen > 200, name + ": chunks to look at");
	}

	private static void check(boolean ok, String what) {
		if (!ok) {
			throw new AssertionError(what);
		}
	}

	private <T> T ask(int surface, BiFunction<SimHost, ServerLevel, T> what) {
		return this.game.getServer().computeOnServer(s -> what.apply(SimHost.active(), s.getLevel(Surfaces.dimension(surface))));
	}

	private static void act(SimHost host, Action action) {
		try {
			Field w = SimHost.class.getDeclaredField("world");
			w.setAccessible(true);
			((NativeWorld) w.get(host)).pushAction(action.encode(0, TESTER, ++seq));
		} catch (ReflectiveOperationException e) {
			throw new AssertionError(e);
		}
	}

	/** The way from a place to the water within some tiles of it, and how far that is; null if there is none. */
	private static double @Nullable [] water(SimHost host, int surface, double x, double z, int within) {
		double dx = 0;
		double dz = 0;
		double near = within + 1;

		for (int j = -within; j <= within; j++) {
			for (int i = -within; i <= within; i++) {
				double far = Math.hypot(i, j);

				if (far > 0 && far <= within && wet(host, surface, (int) Math.floor(x) + i, (int) Math.floor(z) + j)) {
					dx += i / far;
					dz += j / far;
					near = Math.min(near, far);
				}
			}
		}

		double n = Math.hypot(dx, dz);
		return near > within || n < 1e-6 ? null : new double[] {dx / n, dz / n, near};
	}

	/** A floor laid where grass grows leaves none of it standing. */
	private void floor(int surface) {
		int[] meadow = ask(surface, (h, l) -> {
			int[] best = {0, 0, 0};

			for (int cz = -FAR; cz < FAR; cz++) {
				for (int cx = -FAR; cx < FAR; cx++) {
					ChunkData data = h.chunk(surface, cx, cz).data();
					int grass = 0;
					int wet = 0;

					for (int i = 0; i < 1024 && data.entities.length == 0; i++) {
						int tile = data.tile(cx * 32 + i % 32, cz * 32 + i / 32);
						int ground = tile == Layout.TILE_NONE ? -1 : h.protos().tiles.get(tile).ground();
						grass += ground == Layout.GROUND_TURF ? 1 : 0;
						wet += ground == Layout.GROUND_WATER ? 1 : 0;
					}

					if (Math.min(grass, wet) > best[2]) {
						best = new int[] {cx * 32 + 16, cz * 32 + 16, Math.min(grass, wet)};
					}
				}
			}

			return best;
		});
		check(meadow[2] > 0, "a meadow at a lake");
		over(surface, meadow[0], meadow[1], new double[] {0, -1}, 5, 0, 5, 40, "nauvis-meadow");
		BlockPos at = ask(surface, (h, l) -> {
			BlockPos player = l.players().getFirst().blockPosition();

			for (int i = 0; i < 120 * 120; i++) {
				BlockPos p = new BlockPos(player.getX() - 60 + i % 120, Surfaces.PART_Y, player.getZ() - 60 + i / 120);

				if (l.getBlockState(p).is(Blocks.SHORT_GRASS) && h.at(surface, p) == null && !wet(h, surface, Scale.tile(p.getX()), Scale.tile(p.getZ()))) {
					return p;
				}
			}

			return null;
		});
		check(at != null, "grass near the lake");
		int tx = Scale.tile(at.getX());
		int tz = Scale.tile(at.getZ());
		int[] was = new int[1024];
		int[] laid = new int[1024];
		ask(surface, (h, l) -> {
			int stone = h.protos().tiles.stream().map(Protos.TileProto::name).toList().indexOf("stone-path");
			check(stone >= 0, "a floor to lay");

			for (int i = 0; i < 1024; i++) {
				int x = (tx & ~31) + i % 32;
				int z = (tz & ~31) + i / 32;
				was[i] = h.chunk(surface, tx >> 5, tz >> 5).data().tile(x, z);
				laid[i] = Math.abs(x - tx) < 3 && Math.abs(z - tz) < 3 && !wet(h, surface, x, z) ? stone : was[i];
			}

			act(h, Action.setTiles(surface, tx >> 5, tz >> 5, laid));
			return null;
		});
		this.context.waitTicks(30);
		int standing = ask(surface, (h, l) -> {
			int n = 0;

			for (int i = 0; i < 1024; i++) {
				for (int j = 0; j < 4 && laid[i] != was[i]; j++) {
					BlockPos p = new BlockPos(Scale.block((tx & ~31) + i % 32) + j % 2, Surfaces.PART_Y, Scale.block((tz & ~31) + i / 32) + j / 2);
					n += l.getBlockState(p).isAir() || h.at(surface, p) != null ? 0 : 1;
				}
			}

			return n;
		});
		over(surface, tx, tz, new double[] {0, -1}, 5, 0, 5, 40, "nauvis-floor");
		check(standing == 0, standing + " blocks of grass stand on a new floor");
		ask(surface, (h, l) -> {
			act(h, Action.setTiles(surface, tx >> 5, tz >> 5, was));
			return null;
		});
		Throughput.LOG.info("LAND floor: grass goes under it");
	}

	private static final String[] MOVING = {"advance_time", "advance_weather", "spawn_mobs"};

	/** What the server has only one of must go on at its own pace, however many worlds there are. */
	private void minute(int surface) {
		// A test's world has all of this switched off; an ordinary one has not.
		for (String rule : MOVING) {
			command("gamerule " + rule + " true");
		}

		command("weather clear 100000");
		this.context.waitTicks(2);
		long[] before = ask(surface, LandscapeTest::shared);
		BlockState[] ground = ask(surface, LandscapeTest::ground);
		this.context.waitTicks(1200);
		long[] after = ask(surface, LandscapeTest::shared);
		BlockState[] now = ask(surface, LandscapeTest::ground);
		int other = 0;
		Map<String, Integer> what = new TreeMap<>();

		for (int i = 0; i < ground.length; i++) {
			if (ground[i] != now[i]) {
				other++;
				what.merge(ground[i].getBlock() + " to " + now[i].getBlock(), 1, Integer::sum);
			}
		}

		Throughput.LOG.info("LAND a minute, 1200 ticks: weather {}, game time {}, overworld clock {}, trader {}, entities in our worlds {} to {}, {} of {} blocks by chance {}",
				before[0] - after[0], after[1] - before[1], after[2] - before[2], before[4] - after[4], before[3], after[3], other, ground.length, what);
		check(Math.abs(before[0] - after[0] - 1200) < 5, "a minute of weather takes a minute, not " + (before[0] - after[0]) + " ticks");
		check(Math.abs(after[1] - before[1] - 1200) < 5 && Math.abs(after[2] - before[2] - 1200) < 5, "and so do the clocks");
		check(before[4] - after[4] <= 1200, "a trader comes no sooner");
		check(after[3] == before[3], "no creature of the game's appears");

		for (String rule : MOVING) {
			command("gamerule " + rule + " false");
		}
	}

	private static long[] shared(SimHost host, ServerLevel level) {
		ServerLevel over = level.getServer().overworld();
		long entities = 0;

		for (ServerLevel l : level.getServer().getAllLevels()) {
			if (l != over && l.dimension().identifier().getNamespace().equals(Throughput.MOD_ID)) {
				for (Entity e : l.getAllEntities()) {
					entities += e instanceof ServerPlayer ? 0 : 1;
				}
			}
		}

		return new long[] {level.getWeatherData().getClearWeatherTime(), over.getGameTime(), over.getDefaultClockTime(), entities,
				level.getServer().getDataStorage().computeIfAbsent(WanderingTraderData.TYPE).spawnDelay()};
	}

	/** The ground and what is on it, for four chunks around the player. */
	private static BlockState[] ground(SimHost host, ServerLevel level) {
		BlockPos at = level.players().getFirst().blockPosition();
		BlockState[] out = new BlockState[128 * 128 * 8];

		for (int i = 0; i < out.length; i++) {
			out[i] = level.getBlockState(new BlockPos(at.getX() - 64 + i % 128, Surfaces.GROUND_Y - 4 + i / (128 * 128), at.getZ() - 64 + i / 128 % 128));
		}

		return out;
	}

	/** Even a storm is light rain here. */
	private void rain(int surface) {
		command("weather thunder");
		this.context.waitTicks(160);
		float server = ask(surface, (h, l) -> l.getRainLevel(1));
		float[] client = this.context.computeOnClient(mc -> new float[] {mc.level.getRainLevel(1), mc.level.getThunderLevel(1)});
		shot("nauvis-rain");
		Throughput.LOG.info("LAND storm: rain {} on the server, {} and thunder {} here", server, client[0], client[1]);
		check(server > 0.2f && server < 0.5f && Math.abs(client[0] - server) < 0.01f && client[1] == 0, "light rain on nauvis");
		command("weather clear");
		this.context.waitTicks(160);
		check(this.context.computeOnClient(mc -> mc.level.getRainLevel(1)) == 0, "and none after it");
	}

	/** Where fish are closest together: over them, close by, and among them. */
	private void fish(int surface) {
		double[] at = ask(surface, (h, l) -> {
			double[] best = null;
			int most = 0;
			int all = 0;
			int dry = 0;

			for (int cz = -FAR; cz < FAR; cz++) {
				for (int cx = -FAR; cx < FAR; cx++) {
					ChunkData data = h.chunk(surface, cx, cz).data();
					List<ChunkData.Entity> here = Arrays.stream(data.entities).filter(e -> h.protos().entity(e.proto()).name().equals("fish")).toList();
					all += here.size();
					dry += (int) here.stream().filter(e -> !wet(h, surface, e.x() >> 8, e.z() >> 8)).count();

					for (ChunkData.Entity e : here) {
						int near = (int) here.stream().filter(o -> Math.hypot(o.x() - e.x(), o.z() - e.z()) < 5 * 256).count();

						if (near > most) {
							most = near;
							best = new double[] {e.x() / 256.0, e.z() / 256.0};
						}
					}
				}
			}

			Throughput.LOG.info("LAND fish: {}, {} of them not over water; most together {} at {}", all, dry, most, Arrays.toString(best));
			return best;
		});
		check(at != null, "a lake with fish in it");
		double[] north = {0, -1};
		over(surface, at[0], at[1], north, 6, 0, 7, 28, "nauvis-fish");
		over(surface, at[0], at[1], north, 1.5, 0, 0.6, 40, "nauvis-fish-close");
		over(surface, at[0], at[1], north, 2.5, 0, -4, -5, "nauvis-fish-under");
	}

	/** Looks past a place, in tiles, at the water beyond it. */
	private void over(int surface, double x, double z, double[] way, double back, double side, double up, float pitch, String name) {
		String in = "execute in " + Surfaces.dimension(surface).identifier() + " run ";
		double ex = x - way[0] * back + way[1] * side;
		double ez = z - way[1] * back - way[0] * side;
		go(in, surface, Scale.blocks(ex), Surfaces.PART_Y + up, Scale.blocks(ez), (float) Math.toDegrees(Math.atan2(-(x - ex), z - ez)), pitch, 160);
		hour(surface, 4500);
		shot(name);
	}

	/** The factory's own shores: its busiest pump, and a train standing at the water. */
	private void base(int surface) {
		double[] pump = ask(surface, (h, l) -> {
			double[] best = null;
			int most = -1;

			for (int cz = -FAR; cz < FAR; cz++) {
				for (int cx = -FAR; cx < FAR; cx++) {
					ChunkData data = h.chunk(surface, cx, cz).data();

					for (ChunkData.Entity e : data.entities) {
						if (data.entities.length > most && h.protos().entity(e.proto()).name().equals("offshore-pump") && flow(h, e.id()) > 0
								&& water(h, surface, e.x() / 256.0, e.z() / 256.0, 16) != null) {
							best = new double[] {e.x() / 256.0, e.z() / 256.0};
							most = data.entities.length;
						}
					}
				}
			}

			return best;
		});

		if (pump != null) {
			double[] way = ask(surface, (h, l) -> water(h, surface, pump[0], pump[1], 16));
			over(surface, pump[0], pump[1], way, 22, 6, 26, 32, "nauvis-base-lake");
			over(surface, pump[0], pump[1], way, 3.5, 3, 2, 18, "nauvis-base-pump");
			over(surface, pump[0], pump[1], new double[] {-way[0], -way[1]}, 12, 4, 3, 10, "nauvis-base-from-the-water");
		}

		double[] train = null;

		for (int cz = -48; cz <= 48; cz += 32) {
			for (int cx = -48; cx <= 48; cx += 32) {
				int x = cx;
				int z = cz;
				this.game.getServer().runOnServer(s -> SimHost.active().setView(VIEW, surface, x, z, 16, 16));
				this.context.waitTicks(3);
				double best = train == null ? 99 : train[2];
				double[] here = ask(surface, (h, l) -> {
					SectionFrame f = new SectionFrame();
					h.copySections(VIEW, f);
					double[] found = null;

					for (SectionFrame.Section s : f.sections) {
						for (int i = 0; i < s.count(Layout.KIND_CARRIAGES); i++) {
							SectionFrame.Carriage c = s.carriage(i);
							double[] way = c.speed() == 0 && c.height() == 0 ? water(h, surface, c.x() / 256.0, c.z() / 256.0, 12) : null;

							if (way != null && way[2] < (found == null ? best : found[2])) {
								found = new double[] {c.x() / 256.0, c.z() / 256.0, way[2], way[0], way[1]};
							}
						}
					}

					return found;
				});

				if (here != null) {
					train = here;
				}
			}
		}

		Throughput.LOG.info("LAND base: pump {}, train {}", Arrays.toString(pump), Arrays.toString(train));

		if (train != null) {
			over(surface, train[0], train[1], new double[] {train[3], train[4]}, 9, 6, 5, 16, "nauvis-train");
			over(surface, train[0], train[1], new double[] {-train[3], -train[4]}, train[2] + 8, 5, 2, 8, "nauvis-train-from-the-water");
		}
	}

	/** What a pump moved in the last tick, by the second. */
	private static long flow(SimHost host, int pump) {
		return host.entity(pump).facts().stream().filter(f -> f.key() == Layout.FACT_PUMP_FLOW).mapToLong(f -> f.value()).sum();
	}

	/** Water that runs, within some blocks of a place. */
	private static int running(ServerLevel level, BlockPos at) {
		int n = 0;

		for (BlockPos p : BlockPos.betweenClosed(at.offset(-12, -14, -12), at.offset(12, 3, 12))) {
			FluidState f = level.getFluidState(p);
			n += f.isEmpty() || f.isSource() ? 0 : 1;
		}

		return n;
	}

	/** What the core calls water stays water, whatever is done to it, and what it calls land is land. */
	private BlockPos lake(int surface) {
		int[] at = ask(surface, (h, l) -> shore(h, surface));
		String in = "execute in " + Surfaces.dimension(surface).identifier() + " run ";
		int tx = at[0] + at[2] * 6;
		int tz = at[1] + at[3] * 6;
		BlockPos top = new BlockPos(Scale.block(tx), Surfaces.GROUND_Y, Scale.block(tz));
		go(in, surface, Scale.blocks(at[0] + 0.5), Surfaces.PART_Y, Scale.blocks(at[1] + 0.5), 0, 20, 60);
		check(ask(surface, (h, l) -> running(l, top)) == 0, "a lake lies still");

		// A bucket's worth, from the top and from below.
		for (int down = 0; down < 3; down++) {
			BlockPos p = top.below(down);
			ask(surface, (h, l) -> l.setBlock(p, Blocks.AIR.defaultBlockState(), Block.UPDATE_ALL));
			this.context.waitTicks(20);
			check(ask(surface, (h, l) -> l.getFluidState(p).isSource()), "the lake closes over what a bucket took");
		}

		check(ask(surface, (h, l) -> running(l, top)) == 0, "a lake lies still after a bucket");

		// What a player builds in the water stays, and gives way to water when it goes.
		ask(surface, (h, l) -> l.setBlock(top, Blocks.OAK_PLANKS.defaultBlockState(), Block.UPDATE_ALL));
		this.context.waitTicks(20);
		check(ask(surface, (h, l) -> l.getBlockState(top).is(Blocks.OAK_PLANKS)), "planks in a lake stay");
		ask(surface, (h, l) -> l.destroyBlock(top, false));
		this.context.waitTicks(20);
		check(ask(surface, (h, l) -> l.getFluidState(top).isSource()), "water where the planks were");

		// Land made in the lake, as the core does it, and taken away again.
		int[] was = ask(surface, (h, l) -> {
			int[] of = new int[1024];

			for (int i = 0; i < of.length; i++) {
				of[i] = h.chunk(surface, tx >> 5, tz >> 5).data().tile((tx & ~31) + i % 32, (tz & ~31) + i / 32);
			}

			return of;
		});
		int[] filled = was.clone();
		int land = this.game.getServer().computeOnServer(s -> SimHost.active().protos().tiles.stream().map(Protos.TileProto::name).toList().indexOf("landfill"));
		filled[(tz & 31) * 32 + (tx & 31)] = land;
		ask(surface, (h, l) -> {
			act(h, Action.setTiles(surface, tx >> 5, tz >> 5, filled));
			return null;
		});
		this.context.waitTicks(30);
		check(ask(surface, (h, l) -> l.getBlockState(top).isSolidRender() && l.getBlockState(top.offset(1, -3, 1)).isSolidRender()), "landfill is solid to the bottom");
		check(ask(surface, (h, l) -> running(l, top)) == 0, "no water runs around landfill");
		ask(surface, (h, l) -> {
			act(h, Action.setTiles(surface, tx >> 5, tz >> 5, was));
			return null;
		});
		this.context.waitTicks(30);
		check(ask(surface, (h, l) -> l.getFluidState(top).isSource()), "water where the landfill was");

		// A pump that is at work, mined and built again: it must draw water as before.
		int[] pump = ask(surface, (h, l) -> {
			for (int cz = -FAR; cz < FAR; cz++) {
				for (int cx = -FAR; cx < FAR; cx++) {
					for (ChunkData.Entity e : h.chunk(surface, cx, cz).data().entities) {
						if (h.protos().entity(e.proto()).name().equals("offshore-pump") && flow(h, e.id()) > 0) {
							return new int[] {e.id(), e.proto(), e.x(), e.z(), e.dir()};
						}
					}
				}
			}

			return null;
		});
		check(pump != null, "a pump at work");
		go(in, surface, Scale.blocks((pump[2] >> 8) + 0.5), Surfaces.PART_Y + 6, Scale.blocks((pump[3] >> 8) + 0.5), 0, 60, 40);
		ask(surface, (h, l) -> {
			act(h, Action.mine(pump[0]));
			return null;
		});
		this.context.waitTicks(20);
		check(ask(surface, (h, l) -> h.at(surface, pump[2] >> 8, pump[3] >> 8)) == null, "the pump is gone");
		ask(surface, (h, l) -> {
			act(h, Action.build(surface, pump[1], pump[2], pump[3], pump[4], h.protos().baseQuality, OWN_FORCE));
			return null;
		});
		this.context.waitTicks(20);
		ChunkData.Entity again = ask(surface, (h, l) -> h.at(surface, pump[2] >> 8, pump[3] >> 8));
		check(again != null, "a pump can be built at the shore");
		long drawn = 0;

		for (int i = 0; i < 40; i++) {
			drawn = Math.max(drawn, ask(surface, (h, l) -> flow(h, again.id())));
			this.context.waitTicks(2);
		}

		Throughput.LOG.info("LAKE pump at {}, {}: {} a second", pump[2] >> 8, pump[3] >> 8, drawn);
		check(drawn > 0, "a pump built at the shore draws water");
		check(ask(surface, (h, l) -> running(l, new BlockPos(Scale.block(pump[2] >> 8), Surfaces.GROUND_Y, Scale.block(pump[3] >> 8)))) == 0, "no water runs around a pump");

		// Pointing at water with something in hand shows where it would go.
		command("gamemode creative @a");
		command(in + String.format(Locale.ROOT, "teleport @a %.2f %d %.2f %.1f 35", Scale.blocks(at[0] + 0.5), Surfaces.PART_Y, Scale.blocks(at[1] + 0.5),
				(float) Math.toDegrees(Math.atan2(-at[2], at[3]))));
		this.game.getServer().runOnServer(s -> {
			ItemStack stack = new ItemStack(Throughput.ITEM);
			stack.set(Throughput.SIM_ITEM, "offshore-pump");
			s.getPlayerList().getPlayers().getFirst().getInventory().setItem(0, stack);
		});
		this.context.waitTicks(20);
		check(this.context.computeOnClient(mc -> Interaction.ghost(mc) != null), "a pump can be pointed at water");
		shot("nauvis-pump");
		Throughput.LOG.info("LAKE all well");

		// Two tiles inland, where nothing stands.
		int back = Scale.block(-2 - 6);
		TOUCHED.add(BlockPos.ZERO);

		for (int up = 1; up <= 4; up++) {
			TOUCHED.add(new BlockPos(at[2] * back, up, at[3] * back));
			TOUCHED.add(new BlockPos(at[2] * back + at[3], 1 - up, at[3] * back + at[2]));
		}

		return top;
	}

	private void go(String in, int surface, double x, double y, double z, float yaw, float pitch, int ticks) {
		command(in + String.format(Locale.ROOT, "teleport @a %.2f %.2f %.2f %.1f %.1f", x, y, z, yaw, pitch));
		this.context.waitFor(mc -> Surfaces.of(mc.level) == surface && ThroughputClient.view(mc.level) != null, 400);
		this.context.waitTicks(ticks);
	}

	/** Noon or midnight, whatever the hour in the factory is; only until the next look at its clock, once a second. */
	private void hour(int surface, int time) {
		this.context.waitFor(mc -> mc.getSingleplayerServer().getTickCount() % 20 == 1);
		command("time of " + Surfaces.dimension(surface).identifier() + " set " + time);
		this.context.waitTicks(4);
	}

	private void shot(String name) {
		this.context.takeScreenshot(TestScreenshotOptions.of("land-" + name).withSize(1600, 900).disableCounterPrefix()
				.withDestinationDir(Path.of("../../../run/screenshots")));
	}

	private static boolean wet(SimHost host, int surface, int x, int z) {
		int id = host.chunk(surface, x >> 5, z >> 5).data().tile(x, z);
		int ground = id < host.protos().tiles.size() ? host.protos().tiles.get(id).ground() : -1;
		return ground == Layout.GROUND_WATER || ground == Layout.GROUND_LAVA;
	}

	/** Whether a tile nobody has explored touches dry land that somebody has: it lies level with that. */
	private static boolean edge(SimHost host, int surface, int x, int z) {
		for (int i = 0; i < 9; i++) {
			int nx = x + i % 3 - 1;
			int nz = z + i / 3 - 1;

			if (host.chunk(surface, nx >> 5, nz >> 5).data().tile(nx, nz) != Layout.TILE_NONE && !wet(host, surface, nx, nz)) {
				return true;
			}
		}

		return false;
	}

	/** The nearest place with free ground behind it and a good deal of water before it: x, z, and the way to the water. */
	private static int[] shore(SimHost host, int surface) {
		int[][] ways = {{0, 1}, {1, 0}, {0, -1}, {-1, 0}};
		Protos.SurfaceProto s = host.protos().surfaces.size() > surface ? host.protos().surfaces.get(surface) : new Protos.SurfaceProto("", 0, 0, 0, 0);

		for (int r = 0; r < 40; r++) {
			for (int cz = -r; cz <= r; cz++) {
				for (int cx = -r; cx <= r; cx++) {
					if (Math.max(Math.abs(cx), Math.abs(cz)) != r) {
						continue;
					}

					int x = s.spawnX() + cx * 32;
					int z = s.spawnZ() + cz * 32;

					for (int i = 0; i < 1024; i += 3) {
						for (int[] w : ways) {
							int tx = x + i % 32;
							int tz = z + i / 32;

							if (wet(host, surface, tx, tz) || !wet(host, surface, tx + w[0], tz + w[1])) {
								continue;
							}

							boolean good = true;

							for (int j = 1; good && j < 22; j += 3) {
								good = wet(host, surface, tx + w[0] * j, tz + w[1] * j) && wet(host, surface, tx + w[0] * j + w[1] * 5, tz + w[1] * j + w[0] * 5);
							}

							for (int j = 0; good && j < 10; j++) {
								int bx = tx - w[0] * j;
								int bz = tz - w[1] * j;
								ChunkData.Entity e = host.at(surface, bx, bz);
								good = e == null && !wet(host, surface, bx, bz) && host.chunk(surface, bx >> 5, bz >> 5).data().tile(bx, bz) != Layout.TILE_NONE;
							}

							if (good) {
								return new int[] {tx, tz, w[0], w[1]};
							}
						}
					}
				}
			}
		}

		return null;
	}

	/** Where, going east from the start, the known land ends. */
	private static int[] edge(SimHost host, int surface) {
		if (host.rules().planet(surface) == Planet.SPACE) {
			return null;
		}

		for (int x = 0; x < 200 * 32; x += 32) {
			if (host.chunk(surface, x >> 5, 0).data().tile(x, 0) == Layout.TILE_NONE) {
				return new int[] {x - 20, 0, 1, 0};
			}
		}

		return null;
	}
}
