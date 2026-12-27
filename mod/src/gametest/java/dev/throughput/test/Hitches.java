package dev.throughput.test;

import dev.throughput.Throughput;
import dev.throughput.client.render.DynamicRenderer;
import dev.throughput.sim.SimHost;
import dev.throughput.world.LayerGenerator;
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;
import java.util.Comparator;
import java.util.HashMap;
import java.util.Locale;
import java.util.Map;
import java.util.stream.Collectors;
import net.minecraft.client.Minecraft;

/** Explains slow frames: what the render thread was in the middle of, and what else went on. */
final class Hitches {
	private static final long SLOW = 25_000_000L;
	private final Thread render;
	private final Map<String, Integer> samples = new HashMap<>();
	private final Map<String, Integer> all = new HashMap<>();
	private volatile long frameStart;
	private volatile boolean stop;
	private long gc;
	private long chunks;
	private int loaded;
	int slow;

	Hitches(Thread render) {
		this.render = render;
		Thread t = new Thread(this::watch, "Hitch watch");
		t.setDaemon(true);
		t.start();
	}

	private static long gcMillis() {
		return ManagementFactory.getGarbageCollectorMXBeans().stream().mapToLong(GarbageCollectorMXBean::getCollectionTime).sum();
	}

	private void watch() {
		while (!this.stop) {
			try {
				Thread.sleep(3);
			} catch (InterruptedException e) {
				return;
			}

			long start = this.frameStart;

			if (start != 0 && System.nanoTime() - start > SLOW) {
				String where = describe(this.render.getStackTrace());

				synchronized (this.samples) {
					this.samples.merge(where, 1, Integer::sum);
				}
			}
		}
	}

	/** The innermost call, and the few above it that say whose it is. */
	private static String describe(StackTraceElement[] stack) {
		StringBuilder out = new StringBuilder();
		int kept = 0;

		for (int i = 0; i < stack.length && kept < 7; i++) {
			String c = stack[i].getClassName();
			boolean telling = i == 0 || c.startsWith("dev.throughput") || c.startsWith("net.minecraft") || c.startsWith("com.mojang")
					|| c.contains("gametest") || c.contains("sodium") || c.contains("distanthorizons") || c.contains("iris");

			if (telling) {
				out.append(kept++ == 0 ? "" : " < ").append(c.substring(c.lastIndexOf('.') + 1)).append('.').append(stack[i].getMethodName());
			}
		}

		return out.toString();
	}

	/** Once a frame, on the render thread; {@code nanos} is how long the last one took, or 0 if it does not count. */
	void frame(long nanos) {
		long gcNow = gcMillis();
		long chunksNow = LayerGenerator.CHUNKS.sum();
		int loadedNow = Minecraft.getInstance().level == null ? 0 : Minecraft.getInstance().level.getChunkSource().getLoadedChunksCount();
		double[] w = DynamicRenderer.INSTANCE.takeWorst();

		if (nanos > SLOW) {
			Map<String, Integer> now;

			synchronized (this.samples) {
				now = new HashMap<>(this.samples);
			}

			now.forEach((k, v) -> this.all.merge(k, v, Integer::sum));

			if (this.slow++ < 40) {
				String top = now.entrySet().stream().sorted(Map.Entry.<String, Integer>comparingByValue().reversed()).limit(1)
						.map(e -> e.getKey()).collect(Collectors.joining());
				Throughput.LOG.info("HITCH {}", String.format(Locale.ROOT,
						"%.0f ms: gc %d ms, %d chunks generated, %+d client chunks, index %.1f read %.1f draw %.1f, last sim tick %.1f | %s", nanos / 1e6,
						gcNow - this.gc, chunksNow - this.chunks, loadedNow - this.loaded, w[0], w[1], w[2],
						SimHost.active() == null ? 0 : SimHost.active().stats().lastTickNanos() / 1e6, top));
			}
		}

		synchronized (this.samples) {
			this.samples.clear();
		}

		this.gc = gcNow;
		this.chunks = chunksNow;
		this.loaded = loadedNow;
		this.frameStart = System.nanoTime();
	}

	/** Where slow frames spent their time, over the whole stretch. */
	void report(String what) {
		int n = this.all.values().stream().mapToInt(Integer::intValue).sum();
		Throughput.LOG.info("HITCHES {}: {} slow frames, {} samples", what, this.slow, n);
		this.all.entrySet().stream().sorted(Comparator.comparing(e -> -e.getValue())).limit(12)
				.forEach(e -> Throughput.LOG.info("HITCHES   {}% {}", e.getValue() * 100 / Math.max(1, n), e.getKey()));
		this.all.clear();
		this.slow = 0;
	}
}
