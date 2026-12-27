package dev.throughput.test;

import dev.throughput.Throughput;
import dev.throughput.client.ThroughputClient;
import dev.throughput.client.render.DynamicRenderer;
import dev.throughput.nat.NativeWorld;
import dev.throughput.sim.SimHost;
import dev.throughput.world.LayerGenerator;
import dev.throughput.world.Surfaces;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;
import java.util.Arrays;
import java.util.Locale;
import net.fabricmc.fabric.api.client.gametest.v1.FabricClientGameTest;
import net.fabricmc.fabric.api.client.gametest.v1.context.ClientGameTestContext;
import net.fabricmc.fabric.api.client.gametest.v1.context.TestSingleplayerContext;
import net.fabricmc.fabric.api.client.gametest.v1.screenshot.TestScreenshotOptions;
import net.fabricmc.fabric.api.client.rendering.v1.level.LevelRenderEvents;
import net.minecraft.client.InactivityFpsLimit;
import net.minecraft.client.gui.components.debug.DebugScreenEntryStatus;

/** Flies over a factory given with {@code -Pfactory=} and measures it. Does nothing otherwise. */
public final class RealFactoryTour implements FabricClientGameTest {
	private static final String SUFFIX = System.getProperty("throughput.test.suffix", "");
	/** Over the densest part of the player's base: x, y, z. */
	private static final double[][] LOOP = {{-64, 105, -660}, {-190, 100, -600}, {-190, 95, -300}, {-190, 100, 180}, {-60, 100, 60}, {-60, 95, -400}};
	private static final double[][] WALK = {{-190, 66.7, -560}, {-190, 66.7, -480}};

	private ClientGameTestContext context;
	private TestSingleplayerContext game;
	private final long[] frames = new long[1 << 18];
	private int count;
	private long last;
	private long resume;
	private double dynamicMillis;
	private long dynamicVertices;
	private int maxVertices;
	private double worstTick;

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

			for (int distance : new int[] {8, 16}) {
				context.runOnClient(mc -> {
					mc.options.renderDistance().set(distance);
					// Otherwise the server goes on sending the old distance.
					mc.options.broadcastOptions();
				});
				arrive(distance);
				memory("at distance " + distance);
				still(distance);
				fly(distance);
			}

			walk();
			memory("at the end");
		}
	}

	private static void log(String format, Object... args) {
		String line = String.format(Locale.ROOT, format, args);
		Throughput.LOG.info("TOUR{} {}", SUFFIX, line);
	}

	private void shot(String name) {
		this.context.takeScreenshot(TestScreenshotOptions.of("real-" + name + SUFFIX).withSize(1600, 900).disableCounterPrefix()
				.withDestinationDir(Path.of("../../../run/screenshots")));
		// Writing the picture stalls the frames right after it.
		this.resume = System.nanoTime() + 400_000_000L;
	}

	/** Time between frames; the pause of a screenshot does not count. */
	private void frame() {
		long now = System.nanoTime();

		if (now >= this.resume && this.last != 0 && this.count < this.frames.length) {
			this.frames[this.count++] = now - this.last;
			this.dynamicMillis += DynamicRenderer.INSTANCE.millis();
			this.dynamicVertices += DynamicRenderer.INSTANCE.vertices();
			this.maxVertices = Math.max(this.maxVertices, DynamicRenderer.INSTANCE.vertices());
			this.worstTick = Math.max(this.worstTick, SimHost.active() == null ? 0 : SimHost.active().stats().lastTickNanos() / 1e6);
		}

		this.last = now;
	}

	private void begin() {
		this.context.runOnClient(mc -> {
			this.count = 0;
			this.last = 0;
			this.dynamicMillis = 0;
			this.dynamicVertices = 0;
			this.maxVertices = 0;
			this.worstTick = 0;
			DynamicRenderer.INSTANCE.takeWorst();
		});
	}

	private void end(String what) {
		this.context.runOnClient(mc -> {
			long[] sorted = Arrays.copyOf(this.frames, this.count);
			Arrays.sort(sorted);
			int n = Math.max(1, this.count);
			double[] w = DynamicRenderer.INSTANCE.takeWorst();
			log("%s: worst index %.2f ms, frame read %.2f, draw %.2f", what, w[0], w[1], w[2]);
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
			mc.player.snapTo(x, y, z, yaw, pitch);
			mc.player.setDeltaMovement(0, 0, 0);
		});
	}

	/** To the dense part, timed until everything in range is drawn. */
	private void arrive(int distance) {
		long chunks = LayerGenerator.CHUNKS.sum();
		long nanos = LayerGenerator.NANOS.sum();
		long start = System.nanoTime();
		double[] a = LOOP[2];
		this.game.getServer().runCommand(String.format(Locale.ROOT, "execute in throughput:surface_0 run teleport @a %.1f %.1f %.1f 180 35", a[0], a[1], a[2]));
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
