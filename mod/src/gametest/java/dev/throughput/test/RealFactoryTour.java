package dev.throughput.test;

import com.mojang.blaze3d.platform.InputConstants;
import com.mojang.blaze3d.systems.TimerQuery;
import dev.throughput.Names;
import dev.throughput.Throughput;
import dev.throughput.client.Interaction;
import dev.throughput.client.SimClient;
import dev.throughput.client.SimSection;
import dev.throughput.client.ThroughputClient;
import dev.throughput.client.render.BakedTpModel;
import dev.throughput.client.render.DynamicRenderer;
import dev.throughput.client.render.ItemIcons;
import dev.throughput.client.render.Models;
import dev.throughput.client.screen.Facts;
import dev.throughput.client.screen.SimScreen;
import dev.throughput.nat.ChunkData;
import dev.throughput.nat.EntityDetail;
import dev.throughput.nat.Layout;
import dev.throughput.nat.NativeWorld;
import dev.throughput.nat.Protos;
import dev.throughput.sim.SimHost;
import dev.throughput.world.LayerGenerator;
import dev.throughput.world.Scale;
import dev.throughput.world.Surfaces;
import dev.throughput.world.TrackPath;
import dev.throughput.world.Volume;
import java.io.IOException;
import java.lang.reflect.Field;
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;
import java.util.Arrays;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.TreeSet;
import net.fabricmc.fabric.api.client.gametest.v1.FabricClientGameTest;
import net.fabricmc.fabric.api.client.gametest.v1.context.ClientGameTestContext;
import net.fabricmc.fabric.api.client.gametest.v1.context.TestSingleplayerContext;
import net.fabricmc.fabric.api.client.gametest.v1.screenshot.TestScreenshotOptions;
import net.fabricmc.fabric.api.client.rendering.v1.level.LevelRenderEvents;
import net.minecraft.client.InactivityFpsLimit;
import net.minecraft.client.Minecraft;
import net.minecraft.core.BlockPos;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.chunk.LevelChunk;
import net.minecraft.world.level.chunk.LevelChunkSection;
import net.minecraft.client.gui.components.debug.DebugScreenEntries;
import net.minecraft.client.gui.components.debug.DebugScreenEntryStatus;
import net.minecraft.client.renderer.chunk.ChunkSectionLayer;
import net.minecraft.client.renderer.chunk.SectionMesh;

/** Flies over a factory given with {@code -Pfactory=} and measures it. Does nothing otherwise. */
public final class RealFactoryTour implements FabricClientGameTest {
	private static final String SUFFIX = System.getProperty("throughput.test.suffix", "");
	/** Over the densest part of the player's base: x, y, z, in tiles like every place here, heights counted from 65. */
	private static final double[][] LOOP = {{-64, 105, -660}, {-190, 100, -600}, {-190, 95, -300}, {-190, 100, 180}, {-60, 100, 60}, {-60, 95, -400}};
	private static final double[][] WALK = {{-190, 66.7, -560}, {-190, 66.7, -480}};

	/** The busiest parts of three other surfaces: x, z. */
	private static final int[] VULCANUS = {120, 24};
	private static final int[] FULGORA = {-840, 150};
	private static final int[] PLATFORM = {-24, 24};

	private ClientGameTestContext context;
	private TestSingleplayerContext game;
	private final long[] frames = new long[1 << 18];
	/**
	 * What a frame costs, whatever the screen makes it wait: the render thread's
	 * work between getting a picture to draw on and handing it over, and the time
	 * from the first to the last of the graphics chip's work on it.
	 */
	private final long[] cpu = new long[1 << 18];
	private final long[] gpu = new long[1 << 18];
	private Field timer;
	/** Of the terrain, in what is in view: vertices, and how often that was counted. */
	private long terrain;
	private int terrainLooks;
	private int count;
	private long last;
	private long resume;
	private double dynamicMillis;
	private long dynamicVertices;
	private int maxVertices;
	private long keptVertices;
	private long itemVertices;
	private long builtBefore;
	/** Where the most robots were seen in the air: how many, x, z. */
	private final int[] swarm = new int[3];
	private double worstTick;
	private Hitches hitches;

	@Override
	public void runTest(ClientGameTestContext context) {
		String factory = System.getProperty("throughput.test.factory");

		if (factory == null) {
			return;
		}

		this.context = context;
		LevelRenderEvents.COLLECT_SUBMITS.register(c -> frame());
		context.runOnClient(mc -> {
			mc.debugEntries.setStatus(ThroughputClient.DEBUG_LINE, DebugScreenEntryStatus.ALWAYS_ON);
			// Without it the game does not time the graphics chip.
			mc.debugEntries.setStatus(DebugScreenEntries.GPU_UTILIZATION, DebugScreenEntryStatus.ALWAYS_ON);
			mc.options.enableVsync().set(false);
			mc.options.framerateLimit().set(260);
			// By default the game drops to 30 fps after a minute without input.
			mc.options.inactivityFpsLimit().set(InactivityFpsLimit.MINIMIZED);
		});

		try (TestSingleplayerContext g = context.worldBuilder().create()) {
			this.game = g;
			g.getServer().runCommand("gamemode spectator @a");
			long start = System.nanoTime();
			g.getServer().runCommand("throughput open " + factory);
			String opened = g.getServer().computeOnServer(s -> {
				NativeWorld.Stats t = SimHost.active() == null ? null : SimHost.active().stats();
				return t == null ? "FAILED" : t.entities() + " entities, " + t.beltItems() + " belt items, surfaces "
						+ SimHost.active().protos().surfaces.stream().map(p -> p.name()).toList();
			});
			log("opened in %.2f s: %s", (System.nanoTime() - start) / 1e9, opened);
			memory("after opening");
			g.getServer().runCommand("execute as @a run throughput goto nauvis");
			context.waitFor(mc -> Surfaces.of(mc.level) >= 0 && ThroughputClient.sim() != null, 400);
			context.waitTicks(40);
			shot("spawn");

			// TP_TOUR=short looks at trains and other surfaces only.
			if ("short".equals(System.getenv("TP_TOUR"))) {
				station();
				elsewhere("vulcanus", VULCANUS);
				elsewhere("platform-1", PLATFORM);
				return;
			}

			for (int radius : new int[] {8, 16}) {
				// As many tiles in view whatever their size; the names keep to the old measure.
				int distance = radius * Scale.BLOCKS_PER_TILE;
				context.runOnClient(mc -> {
					mc.options.renderDistance().set(distance);
					// Otherwise the server goes on sending the old distance.
					mc.options.broadcastOptions();
				});
				arrive(distance);
				blocks("at distance " + distance);
				memory("at distance " + distance);
				weigh("at distance " + distance, radius);
				still(radius);
				fly(radius);
			}

			// TP_TOUR=view measures the base from above, and nothing else.
			if ("view".equals(System.getenv("TP_TOUR"))) {
				return;
			}

			walk();
			memory("at the end");
			station();
			swarm();
			audit();
			elsewhere("vulcanus", VULCANUS);
			elsewhere("fulgora", FULGORA);
			elsewhere("platform-1", PLATFORM);
		}
	}

	private static double up(double y) {
		return Surfaces.PART_Y + Scale.blocks(y - Surfaces.PART_Y);
	}

	private static void log(String format, Object... args) {
		String line = String.format(Locale.ROOT, format, args);
		Throughput.LOG.info("TOUR{} {}", SUFFIX, line);
	}

	private void shot(String name) {
		// Players do not write pictures; the stall it makes is not ours.
		this.resume = Long.MAX_VALUE;
		this.context.takeScreenshot(TestScreenshotOptions.of("real-" + name + SUFFIX).withSize(1600, 900).disableCounterPrefix()
				.withDestinationDir(Path.of("../../../run/screenshots")));
		this.resume = System.nanoTime() + 400_000_000L;
	}

	/** Time between frames; the pause of a screenshot does not count. */
	private void frame() {
		long now = System.nanoTime();

		if (this.hitches == null) {
			this.hitches = new Hitches(Thread.currentThread());
		}

		this.hitches.frame(now >= this.resume && this.last != 0 ? now - this.last : 0);

		if (now >= this.resume && this.last != 0 && this.count < this.frames.length) {
			this.cpu[this.count] = Minecraft.getInstance().getFrameTimeNs();
			this.gpu[this.count] = chip();
			this.frames[this.count++] = now - this.last;

			if (this.count % 16 == 0) {
				this.terrain += terrain();
				this.terrainLooks++;
			}

			this.dynamicMillis += DynamicRenderer.INSTANCE.millis();
			this.dynamicVertices += DynamicRenderer.INSTANCE.vertices();
			this.keptVertices += DynamicRenderer.INSTANCE.kept();
			this.itemVertices += DynamicRenderer.INSTANCE.itemVertices();
			robots();
			this.maxVertices = Math.max(this.maxVertices, DynamicRenderer.INSTANCE.vertices());
			this.worstTick = Math.max(this.worstTick, SimHost.active() == null ? 0 : SimHost.active().stats().lastTickNanos() / 1e6);
		}

		this.last = now;
	}

	/** Time the last pictures took on the graphics chip, from the game's own timer. */
	private long chip() {
		try {
			if (this.timer == null) {
				this.timer = Minecraft.class.getDeclaredField("timerQuery");
				this.timer.setAccessible(true);
			}

			return ((TimerQuery) this.timer.get(Minecraft.getInstance())).get();
		} catch (ReflectiveOperationException e) {
			return 0;
		}
	}

	private static long terrain() {
		long n = 0;

		for (var s : Minecraft.getInstance().levelRenderer.visibleSections()) {
			for (ChunkSectionLayer layer : ChunkSectionLayer.values()) {
				SectionMesh.SectionDraw d = s.getSectionMesh().getSectionDraw(layer);
				n += d == null ? 0 : d.indexCount() / 6 * 4;
			}
		}

		return n;
	}

	private void begin() {
		this.context.runOnClient(mc -> {
			this.count = 0;
			this.last = 0;
			this.dynamicMillis = 0;
			this.dynamicVertices = 0;
			this.maxVertices = 0;
			this.keptVertices = 0;
			this.itemVertices = 0;
			this.builtBefore = DynamicRenderer.INSTANCE.builtTotal();
			this.worstTick = 0;
			this.terrain = 0;
			this.terrainLooks = 0;
			DynamicRenderer.INSTANCE.takeWorst();
		});
	}

	private void end(String what) {
		this.context.runOnClient(mc -> {
			long[] sorted = Arrays.copyOf(this.frames, this.count);
			Arrays.sort(sorted);
			int n = Math.max(1, this.count);
			NativeWorld.Stats t = SimHost.active().stats();
			log("%s: core %.2f ms a tick, of which filling the frame %.2f; frame %d KB", what, t.avgTickNanos() / 1e6, t.avgFrameNanos() / 1e6,
					t.frameBytes() / 1024);
			log("%s: kept %d vertices mean, %d built a frame; of those written %d are belt items", what, this.keptVertices / n,
					(DynamicRenderer.INSTANCE.builtTotal() - this.builtBefore) / n, this.itemVertices / n);
			long[] cpu = Arrays.copyOf(this.cpu, this.count);
			long[] gpu = Arrays.copyOf(this.gpu, this.count);
			Arrays.sort(cpu);
			Arrays.sort(gpu);
			log("%s: a frame's work, median and p99: render thread %.2f %.2f ms, graphics %.2f %.2f ms; %d vertices of terrain in view", what,
					at(cpu, 0.5), at(cpu, 0.99), at(gpu, 0.5), at(gpu, 0.99), this.terrain / Math.max(1, this.terrainLooks));
			this.hitches.report(what);
			log("%s: %d frames, median %.2f ms, p99 %.2f, worst %.2f; dynamic %d vertices mean, %d most, %.3f ms; sim %.2f ms/tick, worst seen %.2f", what,
					this.count, at(sorted, 0.5), at(sorted, 0.99), at(sorted, 1), this.dynamicVertices / n, this.maxVertices, this.dynamicMillis / n,
					ThroughputClient.sim().stats().avgTickNanos() / 1e6, this.worstTick);
		});
	}

	private static double at(long[] sorted, double part) {
		return sorted.length == 0 ? 0 : sorted[(int) Math.min(sorted.length - 1, part * sorted.length)] / 1e6;
	}

	private void stand(double x, double y, double z, float yaw, float pitch) {
		this.context.runOnClient(mc -> {
			mc.player.snapTo(Scale.blocks(x), up(y), Scale.blocks(z), yaw, pitch);
			mc.player.setDeltaMovement(0, 0, 0);
		});
	}

	/** To the dense part, timed until everything in range is drawn. */
	private void arrive(int distance) {
		long chunks = LayerGenerator.CHUNKS.sum();
		long nanos = LayerGenerator.NANOS.sum();
		long start = System.nanoTime();
		double[] a = LOOP[2];
		this.game.getServer().runCommand(String.format(Locale.ROOT, "execute in throughput:surface_0 run teleport @a %.1f %.1f %.1f 180 35", Scale.blocks(a[0]), up(a[1]),
				Scale.blocks(a[2])));
		this.context.waitTicks(5);
		String done = "all drawn";

		try {
			this.context.waitFor(mc -> mc.level.getChunkSource().getLoadedChunksCount() >= 3 * distance * distance
					&& mc.levelRenderer.hasRenderedAllSections(), 1200);
		} catch (AssertionError e) {
			done = "gave up waiting";
		}

		int made = (int) (LayerGenerator.CHUNKS.sum() - chunks);
		int have = this.context.computeOnClient(mc -> mc.level.getChunkSource().getLoadedChunksCount());
		log("distance %d: %s after %.2f s with %d chunks; %d generated, %.3f ms each", distance, done, (System.nanoTime() - start) / 1e9, have, made,
				made == 0 ? 0 : (LayerGenerator.NANOS.sum() - nanos) / 1e6 / made);
	}

	private void still(int distance) {
		begin();
		this.context.waitTicks(100);
		end("still at " + distance);
		shot("still-" + distance);
	}

	private void fly(int distance) {
		begin();
		int shots = 0;

		for (int leg = 0; leg < LOOP.length; leg++) {
			double[] a = LOOP[leg];
			double[] b = LOOP[(leg + 1) % LOOP.length];
			float yaw = (float) Math.toDegrees(Math.atan2(-(b[0] - a[0]), b[2] - a[2]));
			int steps = (int) (Math.hypot(b[0] - a[0], b[2] - a[2]) / 2);

			for (int i = 0; i < steps; i++) {
				double t = i / (double) steps;
				stand(a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t, yaw, 32);
				this.context.waitTick();

				if (i == steps / 2) {
					shot("fly-" + distance + "-" + shots++);
				}
			}
		}

		end("flying at " + distance);
	}

	private void walk() {
		double[] a = WALK[0];
		double[] b = WALK[1];
		begin();

		for (int i = 0; i < 300; i++) {
			double t = i / 300.0;
			stand(a[0] + (b[0] - a[0]) * t, a[1], a[2] + (b[2] - a[2]) * t, 0, 12);
			this.context.waitTick();

			if (i % 75 == 40) {
				shot("walk-" + i / 75);
			}
		}

		end("walking at 16");
	}

	private void robots() {
		if (ThroughputClient.sim() == null || Surfaces.of(Minecraft.getInstance().level) != 0) {
			return;
		}

		for (SimSection s : ThroughputClient.sim().frame().sections()) {
			if (s.count(Layout.KIND_ROBOTS) > this.swarm[0]) {
				this.swarm[0] = s.count(Layout.KIND_ROBOTS);
				this.swarm[1] = s.cx() * 32 + 16;
				this.swarm[2] = s.cz() * 32 + 16;
			}
		}
	}

	private void go(double x, double y, double z, double lookX, double lookY, double lookZ) {
		this.game.getServer().runCommand(String.format(Locale.ROOT,
				"execute in throughput:surface_0 run teleport @a %.2f %.2f %.2f facing %.2f %.2f %.2f", Scale.blocks(x), up(y), Scale.blocks(z), Scale.blocks(lookX), up(lookY),
				Scale.blocks(lookZ)));
		this.context.waitTicks(80);
	}

	private void swarm() {
		log("robots: %d at %d %d", this.swarm[0], this.swarm[1], this.swarm[2]);

		if (this.swarm[0] > 0) {
			go(this.swarm[1], 82, this.swarm[2] + 24, this.swarm[1], 68, this.swarm[2]);
			shot("robots");
		}
	}

	/** Whether every chunk that track crosses lists it, and where track ends without a neighbour. */
	private void track(int cx, int cz) {
		String found = this.game.getServer().computeOnServer(s -> {
			Map<Integer, ChunkData.Rail> rails = new HashMap<>();
			Map<Long, Set<Integer>> listed = new HashMap<>();

			for (int z = cz - 4; z <= cz + 4; z++) {
				for (int x = cx - 4; x <= cx + 4; x++) {
					for (ChunkData.Rail r : SimHost.active().chunk(0, x, z).data().rails) {
						rails.put(r.entity(), r);
						listed.computeIfAbsent((long) x << 32 | z & 0xFFFFFFFFL, k -> new TreeSet<>()).add(r.entity());
					}
				}
			}

			Map<Long, Integer> ends = new HashMap<>();
			StringBuilder out = new StringBuilder();
			int unlisted = 0;

			for (ChunkData.Rail r : rails.values()) {
				ends.merge((long) r.ax() << 32 | r.az() & 0xFFFFFFFFL, 1, Integer::sum);
				ends.merge((long) r.bx() << 32 | r.bz() & 0xFFFFFFFFL, 1, Integer::sum);
				TrackPath path = new TrackPath(r);

				for (double d = 0.25; d < path.length(); d += 0.5) {
					TrackPath.At p = path.at(d);
					int x = (int) Math.floor(p.x()) >> 5;
					int z = (int) Math.floor(p.z()) >> 5;

					if (Math.abs(x - cx) < 4 && Math.abs(z - cz) < 4 && !listed.getOrDefault((long) x << 32 | z & 0xFFFFFFFFL, Set.of()).contains(r.entity())) {
						unlisted++;
						out.append(' ').append(r);
						break;
					}
				}
			}

			long open = ends.values().stream().filter(n -> n == 1).count();
			return rails.size() + " pieces, " + unlisted + " missing from a chunk they cross, " + open + " open ends;"
					+ out.substring(0, Math.min(out.length(), 700));
		});
		log("track: %s", found);
	}

	/** A stop with a train at it, then the signal nearest to a carriage. */
	private void station() {
		List<ChunkData.Entity> stops = this.game.getServer().computeOnServer(s -> {
			SimHost host = SimHost.active();
			List<ChunkData.Entity> found = new java.util.ArrayList<>();

			for (int cz = -60; cz <= 60; cz++) {
				for (int cx = -60; cx <= 60; cx++) {
					for (ChunkData.Entity e : host.chunk(0, cx, cz).entities()) {
						if (host.protos().entity(e.proto()).entityClass() == Layout.CLASS_TRAIN_STOP) {
							found.add(e);
						}
					}
				}
			}

			return found;
		});
		ChunkData.Entity stop = null;

		// Carriages are only in the frames, so go and see.
		for (int i = 0; i < Math.min(40, stops.size()) && stop == null; i++) {
			ChunkData.Entity e = stops.get(i);
			this.game.getServer().runCommand(String.format(Locale.ROOT, "execute in throughput:surface_0 run teleport @a %.2f %.2f %.2f",
					e.x() * Scale.FX, up(78), e.z() * Scale.FX));
			this.context.waitTicks(10);
			boolean train = this.context.computeOnClient(mc -> {
				for (SimSection s : ThroughputClient.sim().frame().sections()) {
					for (int k = 0; k < s.count(Layout.KIND_CARRIAGES); k++) {
						if (s.carriage(k).speed() == 0 && Math.hypot(s.carriage(k).x() - e.x(), s.carriage(k).z() - e.z()) < 8 * 256) {
							return true;
						}
					}
				}

				return false;
			});
			stop = train ? e : null;
		}

		log("station: %d stops, %s", stops.size(), stop == null ? "none with a train" : "one with a train");

		if (stop == null) {
			return;
		}

		double x = stop.x() / 256.0;
		double z = stop.z() / 256.0;
		go(x + 14, 78, z + 14, x, 66, z);
		shot("station");
		track((int) Math.floor(x) >> 5, (int) Math.floor(z) >> 5);
		double[] at = this.context.computeOnClient(mc -> {
			double[] best = null;
			double least = Double.MAX_VALUE;
			int[] states = new int[5];

			for (SimSection s : ThroughputClient.sim().frame().sections()) {
				for (int i = 0; i < s.count(Layout.KIND_SIGNALS); i++) {
					int id = s.signalEntity(i);
					states[s.signalState(i)]++;
					ChunkData.Entity e = Arrays.stream(ThroughputClient.view(mc.level).statics().chunk(0, s.cx(), s.cz()).entities())
							.filter(k -> k.id() == id).findFirst().orElse(null);

					for (SimSection o : ThroughputClient.sim().frame().sections()) {
						for (int k = 0; e != null && k < o.count(Layout.KIND_CARRIAGES); k++) {
							double d = Math.hypot(o.carriage(k).x() - e.x(), o.carriage(k).z() - e.z()) / 256;

							if (d < least) {
								least = d;
								best = new double[] {e.x() / 256.0, e.z() / 256.0, d, e.dir(), id};
							}
						}
					}
				}
			}

			log("signals in view by core state, closed to open: %s", Arrays.toString(states));
			return best;
		});

		if (at != null) {
			log("signal %d at %.1f %.1f facing %d, a carriage %.1f tiles off", (int) at[4], at[0], at[1], (int) at[3], at[2]);
			go(at[0] + 4, 69, at[1] + 5, at[0], 66, at[1]);
			int now = this.context.computeOnClient(mc -> {
				for (SimSection s : ThroughputClient.sim().frame().sections()) {
					for (int i = 0; i < s.count(Layout.KIND_SIGNALS); i++) {
						if (s.signalEntity(i) == (int) at[4]) {
							return s.signalState(i);
						}
					}
				}

				return -1;
			});
			shot("signal");
			log("signal %d in the picture has core state %d", (int) at[4], now);
		}
	}

	/** Another surface, from above its busiest part and from the ground. */
	private void elsewhere(String name, int[] at) {
		this.game.getServer().runCommand("gamemode spectator @a");
		this.game.getServer().runCommand("execute as @a run throughput goto " + name);
		int surface = this.game.getServer().computeOnServer(s -> SimHost.active().protos().surfaces.stream().map(p -> p.name()).toList().indexOf(name));
		this.context.waitFor(mc -> Surfaces.of(mc.level) == surface && ThroughputClient.view(mc.level) != null, 400);
		String in = "execute in " + Surfaces.dimension(surface).identifier() + " run teleport @a ";
		this.game.getServer().runCommand(in + Scale.blocks(at[0]) + " " + up(100) + " " + Scale.blocks(at[1] + 40) + " 180 50");
		this.context.waitTicks(100);
		begin();
		this.context.waitTicks(60);
		end(name);
		shot(name + "-above");
		this.game.getServer().runCommand(in + Scale.blocks(at[0]) + " " + up(70) + " " + Scale.blocks(at[1] + 14) + " 180 18");
		this.context.waitTicks(40);
		shot(name + "-low");
	}

	/** Opens the screens of many different machines, each by looking down on it and clicking. */
	private void audit() {
		this.game.getServer().runCommand("gamemode creative @a");
		List<ChunkData.Entity> picks = this.game.getServer().computeOnServer(s -> {
			SimHost host = SimHost.active();
			Map<String, ChunkData.Entity> found = new LinkedHashMap<>();
			Map<Integer, Integer> perClass = new HashMap<>();

			for (int r = 0; r < 26; r++) {
				for (int cz = -20 - r; cz <= -20 + r; cz++) {
					for (int cx = -6 - r; cx <= -6 + r; cx++) {
						if (Math.max(Math.abs(cx + 6), Math.abs(cz + 20)) != r) {
							continue;
						}

						for (ChunkData.Entity e : host.chunk(0, cx, cz).entities()) {
							Protos.EntityProto p = host.protos().entity(e.proto());
							String kind = p.name();

							if (p.entityClass() == Layout.CLASS_CRAFTER) {
								// One of each machine per recipe is too many; two of each will do.
								EntityDetail d = host.entity(e.id());
								kind += d.recipe() >= 0 && found.containsKey(kind) ? "+" : "";
							}

							if (p.entityClass() != Layout.CLASS_INERT && !found.containsKey(kind) && perClass.getOrDefault(p.entityClass(), 0) < 6) {
								found.put(kind, e);
								perClass.merge(p.entityClass(), 1, Integer::sum);
							}
						}
					}
				}
			}

			return List.copyOf(found.values());
		});
		log("audit: %d machines", picks.size());
		int n = 0;

		for (ChunkData.Entity e : picks) {
			String name = this.game.getServer().computeOnServer(s -> SimHost.active().protos().entity(e.proto()).name());
			this.context.runOnClient(mc -> {
				mc.player.getAbilities().flying = true;
				mc.player.onUpdateAbilities();
			});
			double top = this.context.computeOnClient(mc -> {
				Protos.EntityProto p = ThroughputClient.sim().entity(e.proto());
				long column = Volume.of(p).column(e, p, Scale.block(e.x() >> 8), Scale.block(e.z() >> 8));
				return Surfaces.PART_Y + Volume.height(column);
			}).doubleValue();
			this.game.getServer().runCommand(String.format(Locale.ROOT, "execute in throughput:surface_0 run teleport @a %.2f %.2f %.2f 180 90",
					Scale.block(e.x() >> 8) + 0.5, top + 0.7, Scale.block(e.z() >> 8) + 0.5));
			this.context.waitTicks(8);
			boolean aimed = false;

			try {
				this.context.waitFor(mc -> Interaction.target() != null && Interaction.target().entity().id() == e.id(), 60);
				aimed = true;
				this.context.getInput().pressKey(o -> o.keyUse);
				this.context.waitFor(mc -> mc.gui.screen() instanceof SimScreen, 40);
				this.context.waitTicks(6);
				String says = this.context.computeOnClient(mc -> {
					EntityDetail d = ThroughputClient.sim().detail(e.id());
					Protos p = ThroughputClient.sim().protos();
					Set<String> items = new TreeSet<>();
					Set<String> bare = new TreeSet<>();
					d.inventories().forEach(i -> i.slots().stream().filter(x -> x.item() >= 0).forEach(x -> {
						items.add(Throughput.stack(p, x.item(), x.quality(), 1).getHoverName().getString());

						if (ItemIcons.missing(p.item(x.item()).name())) {
							bare.add(p.item(x.item()).name());
						}
					}));
					return mc.gui.screen().getTitle().getString() + " | " + mc.gui.screen().getClass().getSimpleName() + " | " + dev.throughput.client.screen.State.of(d).text()
							+ (d.recipe() < 0 ? "" : " | makes " + Names.of(Names.Kind.RECIPE, p.recipes.get(d.recipe()).name()).getString()) + " | "
							+ Facts.lines(d, ThroughputClient.sim(), p).stream().map(l -> l.label() + "=" + l.value()).toList() + " | items " + items
							+ (bare.isEmpty() ? "" : " | NO ICON " + bare);
				});
				log("audit %02d %s: %s", n, name, says);
				shot(String.format(Locale.ROOT, "screen-%02d-%s", n, name));
				this.context.getInput().pressKey(InputConstants.KEY_ESCAPE);
				this.context.waitFor(mc -> mc.gui.screen() == null, 40);
			} catch (AssertionError x) {
				log("audit %02d %s: FAILED, %s", n, name, aimed ? "no screen" : "could not aim at it");
				this.context.runOnClient(mc -> mc.gui.setScreen(null));
			}

			n++;
		}
	}

	/** What the chunks at hand are made of, and their share of the terrain's vertices. */
	private void blocks(String when) {
		log("blocks %s: %s", when, this.context.computeOnClient(mc -> {
			long parts = 0;
			long ground = 0;
			long sections = 0;
			int d = mc.options.getEffectiveRenderDistance() + 1;
			int cx = mc.player.chunkPosition().x();
			int cz = mc.player.chunkPosition().z();
			BlockPos.MutableBlockPos pos = new BlockPos.MutableBlockPos();

			for (int z = cz - d; z <= cz + d; z++) {
				for (int x = cx - d; x <= cx + d; x++) {
					if (!mc.level.hasChunk(x, z)) {
						continue;
					}

					LevelChunk c = mc.level.getChunk(x, z);

					for (LevelChunkSection s : c.getSections()) {
						sections += s.hasOnlyAir() ? 0 : 1;
					}

					for (int i = 0; i < 256; i++) {
						ground += c.getBlockState(pos.set(i & 15, Surfaces.GROUND_Y, i >> 4)).isAir() ? 0 : 1;

						for (int up = 0; up < Volume.LEVELS; up++) {
							BlockState s = c.getBlockState(pos.set(i & 15, Surfaces.PART_Y + up, i >> 4));
							parts += s.is(Throughput.PART) || s.is(Throughput.ORE) ? 1 : 0;
						}
					}
				}
			}

			return parts + " parts, " + ground + " ground, " + sections + " sections with anything in them";
		}));
	}

	/** What the still art of the machines round the player weighs in the chunks' meshes, all of it and by kind. */
	private void weigh(String when, int radius) {
		this.context.runOnClient(mc -> {
			ThroughputClient.View view = ThroughputClient.view(mc.level);
			Map<String, long[]> kinds = new HashMap<>();
			float[] tolerances = {BakedTpModel.TOLERANCE, 0.2f, 0.3f, 9};
			int cx = Scale.chunk(mc.player.getBlockX());
			int cz = Scale.chunk(mc.player.getBlockZ());
			int d = radius / 4 * Scale.BLOCKS_PER_TILE;
			long track = 0;

			for (int z = cz - d; z <= cz + d; z++) {
				for (int x = cx - d; x <= cx + d; x++) {
					SimClient.Statics s = view.statics().chunk(view.surface(), x, z);

					for (int i = 0; s.rails().length > 0 && i < Layout.CHUNK * Layout.CHUNK; i++) {
						track += Models.current().track(s, x * Layout.CHUNK + i % Layout.CHUNK, z * Layout.CHUNK + i / Layout.CHUNK).length;
					}

					for (ChunkData.Entity e : s.entities()) {
						Protos.EntityProto p = view.sim().entity(e.proto());

						// A chunk lists what reaches into it from its neighbours too.
						if (p == null || p.entityClass() == Layout.CLASS_STOCK || e.x() >> 13 != x || e.z() >> 13 != z) {
							continue;
						}

						BakedTpModel m = Models.current().get(p);
						int shape = m.shape(e) & ~Layout.SHAPE_STOPPED;
						long[] sum = kinds.computeIfAbsent(p.name(), n -> new long[8]);
						long[] one = kinds.computeIfAbsent(p.name() + "/" + shape, n -> {
							long[] made = new long[8];
							made[0] = 1;

							for (int t = 0; t < tolerances.length; t++) {
								int[] c = m.cost(shape, tolerances[t]);
								made[1 + t] = (c[2] + c[3]) / 4;
								made[5] = c[0] / 4;
							}

							made[6] = m.cost(shape, tolerances[0])[3] / 4;
							return made;
						});

						for (int i = 0; i < sum.length; i++) {
							sum[i] += one[i];
						}
					}
				}
			}

			kinds.keySet().removeIf(k -> k.indexOf('/') >= 0);
			long[] all = new long[8];
			kinds.values().forEach(v -> Arrays.setAll(all, i -> all[i] + v[i]));
			log("weight %s: %d things, %d quads; cut for light to 0.2 %d, to 0.3 %d, not at all %d; as authored %d; giving light %d; track %d", when, all[0], all[1], all[2], all[3], all[4],
					all[5], all[6], track);
			kinds.entrySet().stream().sorted((a, b) -> Long.compare(b.getValue()[1], a.getValue()[1])).limit(24)
					.forEach(e -> log("weight %s: %-28s %6d of them, %8d quads, %4d each, %4d as authored", when, e.getKey(), e.getValue()[0], e.getValue()[1],
							e.getValue()[1] / e.getValue()[0], e.getValue()[5] / e.getValue()[0]));
		});
	}

	private static void memory(String when) {
		System.gc();
		Runtime r = Runtime.getRuntime();
		String rss = "?";

		try {
			Process p = new ProcessBuilder("ps", "-o", "rss=", "-p", Long.toString(ProcessHandle.current().pid())).start();
			rss = Long.toString(Long.parseLong(new String(p.getInputStream().readAllBytes(), StandardCharsets.US_ASCII).trim()) / 1024);
		} catch (IOException | NumberFormatException e) {
			// The heap figure is still good.
		}

		log("memory %s: Java heap %d MB in use, process %s MB", when, (r.totalMemory() - r.freeMemory()) >> 20, rss);
	}
}
