package dev.throughput.client;

import dev.throughput.nat.EntityDetail;
import dev.throughput.nat.Frame;
import dev.throughput.nat.NativeWorld;
import dev.throughput.nat.Protos;
import dev.throughput.sim.SimEvent;
import dev.throughput.sim.SimHost;
import dev.throughput.world.Tiles;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.function.Consumer;
import net.minecraft.client.Minecraft;
import org.jspecify.annotations.Nullable;

/** Single-player: a read-only window onto the integrated server's sim. */
final class LocalSimClient implements SimClient {
	private static final int VIEW = 0;
	private long lastView = Long.MIN_VALUE;
	final SimHost host;
	private final ConcurrentHashMap<Integer, Watched> watched = new ConcurrentHashMap<>();
	/** Reads from the core may wait for a tick; this thread does the waiting. */
	private final ExecutorService reader = Executors.newSingleThreadExecutor(r -> {
		Thread t = new Thread(r, "Throughput reader");
		t.setDaemon(true);
		return t;
	});
	private final List<Consumer<SimEvent>> relays = new ArrayList<>();
	private final NativeFrame frame = new NativeFrame(new Frame());

	LocalSimClient(SimHost host) {
		this.host = host;
	}

	@Override
	public List<Protos.EntityProto> entities() {
		return this.host.protos().entities;
	}

	@Override
	public List<Protos.ItemProto> items() {
		return this.host.protos().items;
	}

	@Override
	public Protos protos() {
		return this.host.protos();
	}

	/** One entity somebody is looking at. */
	private static final class Watched {
		volatile @Nullable EntityDetail detail;
		volatile boolean known;
		volatile boolean pending;
		volatile long asked;
		volatile long read;
	}

	private static final long REFRESH = 30_000_000L;
	private static final long FORGET = 5_000_000_000L;

	@Override
	public @Nullable EntityDetail detail(int entity) {
		long now = System.nanoTime();
		Watched w = this.watched.computeIfAbsent(entity, k -> new Watched());
		w.asked = now;

		if (!w.pending && now - w.read > REFRESH && !this.reader.isShutdown()) {
			w.pending = true;
			this.reader.execute(() -> {
				w.detail = this.host.entity(entity);
				w.known = true;
				w.read = System.nanoTime();
				w.pending = false;
				this.watched.values().removeIf(o -> System.nanoTime() - o.asked > FORGET);
			});
		}

		return w.detail;
	}

	@Override
	public boolean gone(int entity) {
		Watched w = this.watched.get(entity);
		return w != null && w.known && w.detail == null;
	}

	@Override
	public double simTime() {
		return this.host.simTime();
	}

	@Override
	public void setView(int surface, int cx, int cz, int near, int far) {
		long view = (long) surface << 48 ^ (long) (cx & 0xFFFFF) << 28 ^ (long) (cz & 0xFFFFF) << 8 ^ near;

		if (view != this.lastView) {
			this.lastView = view;
			this.host.setView(VIEW, surface, cx, cz, near, far);
		}
	}

	@Override
	public SimFrame frame() {
		this.host.copyFrame(VIEW, this.frame.data);
		return this.frame;
	}

	@Override
	public Statics chunk(int surface, int cx, int cz) {
		Tiles tiles = this.host.chunk(surface, cx, cz);
		return new Statics(tiles.entities(), tiles.coverage(), tiles.ore());
	}

	@Override
	public NativeWorld.Stats stats() {
		return this.host.stats();
	}

	@Override
	public void onEvent(Consumer<SimEvent> listener) {
		Consumer<SimEvent> relay = e -> Minecraft.getInstance().execute(() -> listener.accept(e));
		this.relays.add(relay);
		this.host.addListener(relay);
	}

	/** Lets go of the host. */
	void close() {
		this.relays.forEach(this.host::removeListener);
		this.relays.clear();
		this.reader.shutdownNow();
	}

	private record NativeFrame(Frame data) implements SimFrame {
		@Override
		public long tick() {
			return this.data.tick;
		}

		@Override
		public int items() {
			return this.data.items;
		}

		@Override
		public int arms() {
			return this.data.arms;
		}

		@Override
		public int anims() {
			return this.data.anims;
		}

		@Override
		public int itemX(int i) {
			return this.data.itemX(i);
		}

		@Override
		public int itemZ(int i) {
			return this.data.itemZ(i);
		}

		@Override
		public int itemY(int i) {
			return this.data.itemY(i);
		}

		@Override
		public int itemId(int i) {
			return this.data.itemId(i);
		}

		@Override
		public int itemVx(int i) {
			return this.data.itemVx(i);
		}

		@Override
		public int itemVz(int i) {
			return this.data.itemVz(i);
		}

		@Override
		public int armEntity(int i) {
			return this.data.armEntity(i);
		}

		@Override
		public int armRot(int i) {
			return this.data.armRot(i);
		}

		@Override
		public int armExt(int i) {
			return this.data.armExt(i);
		}

		@Override
		public int armItem(int i) {
			return this.data.armItem(i);
		}

		@Override
		public int animEntity(int i) {
			return this.data.animEntity(i);
		}

		@Override
		public int animState(int i) {
			return this.data.animState(i);
		}

		@Override
		public int animProgress(int i) {
			return this.data.animProgress(i);
		}

		@Override
		public int animPower(int i) {
			return this.data.animPower(i);
		}

		@Override
		public int armState(int i) {
			return this.data.armState(i);
		}
	}
}
