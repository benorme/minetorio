package dev.throughput.test;

import dev.throughput.Throughput;
import dev.throughput.client.ThroughputClient;
import dev.throughput.nat.ChunkData;
import dev.throughput.nat.Layout;
import dev.throughput.nat.NativeWorld;
import dev.throughput.nat.Protos;
import dev.throughput.sim.Action;
import dev.throughput.sim.SimHost;
import dev.throughput.world.LayerGenerator;
import dev.throughput.world.Planet;
import dev.throughput.world.Scale;
import dev.throughput.world.Surfaces;
import dev.throughput.world.Terrain;
import java.lang.reflect.Field;
import java.nio.file.Path;
import java.util.List;
import java.util.Locale;
import net.fabricmc.fabric.api.client.gametest.v1.FabricClientGameTest;
import net.fabricmc.fabric.api.client.gametest.v1.context.ClientGameTestContext;
import net.fabricmc.fabric.api.client.gametest.v1.context.TestSingleplayerContext;
import net.fabricmc.fabric.api.client.gametest.v1.screenshot.TestScreenshotOptions;

/** Photographs the natural world of every planet of a factory given with {@code -Pland=}. Does nothing otherwise. */
public final class LandscapeTest implements FabricClientGameTest {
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
			mc.options.broadcastOptions();
		});

		try (TestSingleplayerContext g = context.worldBuilder().create()) {
			this.game = g;
			command("gamemode spectator @a");
			command("weather clear");
			command("throughput open " + factory);
			g.getServer().runOnServer(s -> {
				foreign(SimHost.active(), "gleba", new String[] {"gleba-deep-lake", "wetland-green-slime", "lowland-olive-blubber", "lowland-pale-green",
						"midland-turquoise-bark", "midland-yellow-crust", "highland-dark-rock"});
				foreign(SimHost.active(), "aquilo", new String[] {"ammoniacal-ocean", "brash-ice", "ice-smooth", "snow-flat", "snow-patchy", "dust-flat",
						"snow-crests"});
			});
			context.waitTicks(20);

			for (String name : only.split(",")) {
				planet(name);
			}
		}
	}

	private void command(String line) {
		this.game.getServer().runCommand(line);
	}

	/** A planet the factory has never been to: an island of each kind of ground, from the water up. */
	private static void foreign(SimHost host, String name, String[] kinds) {
		try {
			Field w = SimHost.class.getDeclaredField("world");
			w.setAccessible(true);
			NativeWorld world = (NativeWorld) w.get(host);
			int surface = host.protos().surfaces.size();
			world.pushAction(Action.createSurface().encode(0, 0, 0));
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

					world.pushAction(Action.setTiles(surface, cx, cz, of).encode(0, 0, 0));
				}
			}

			NAMES[surface] = name;
		} catch (ReflectiveOperationException e) {
			throw new AssertionError(e);
		}
	}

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
		shot(name + "-above");
		go(in, surface, x, 190, z, 180, 90, 60);
		shot(name + "-map");
		command(in + "effect give @a minecraft:night_vision 1");

		if (shore != null) {
			go(in, surface, x - at[2] * 3, Surfaces.PART_Y, z - at[3] * 3, yaw, 14, 60);
			shot(name + "-shore");
			go(in, surface, x + at[2] * 2.5, Surfaces.PART_Y, z + at[3] * 2.5, yaw + 75, 22, 40);
			shot(name + "-along");
			go(in, surface, x + at[2] * 9, Surfaces.GROUND_Y - 3.6, z + at[3] * 9, yaw + 180, 5, 40);
			shot(name + "-under");
			command("time of " + Surfaces.dimension(surface).identifier() + " set 18000");
			go(in, surface, x - at[2] * 3, Surfaces.PART_Y, z - at[3] * 3, yaw, 4, 8);
			shot(name + "-night");
			this.context.waitTicks(30);
		}

		if (edge != null) {
			go(in, surface, Scale.blocks(edge[0]), 100, Scale.blocks(edge[1]), (float) Math.toDegrees(Math.atan2(-edge[2], edge[3])), 22, 160);
			shot(name + "-edge");
		}

		int made = (int) (LayerGenerator.CHUNKS.sum() - chunks);
		Throughput.LOG.info("LAND {}: {} chunks, {} ms each", name, made,
				String.format(Locale.ROOT, "%.3f", made == 0 ? 0 : (LayerGenerator.NANOS.sum() - nanos) / 1e6 / made));
	}

	private void go(String in, int surface, double x, double y, double z, float yaw, float pitch, int ticks) {
		command(in + String.format(Locale.ROOT, "teleport @a %.2f %.2f %.2f %.1f %.1f", x, y, z, yaw, pitch));
		this.context.waitFor(mc -> Surfaces.of(mc.level) == surface && ThroughputClient.view(mc.level) != null, 400);
		this.context.waitTicks(ticks);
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
