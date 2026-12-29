package dev.throughput.client;

import dev.throughput.nat.ChunkData;
import dev.throughput.nat.EntityDetail;
import dev.throughput.nat.ForceDetail;
import dev.throughput.nat.Layout;
import dev.throughput.nat.Marks;
import dev.throughput.nat.NativeWorld;
import dev.throughput.nat.Planned;
import dev.throughput.nat.Protos;
import dev.throughput.nat.Seen;
import dev.throughput.nat.SectionFrame;
import dev.throughput.sim.SimEvent;
import dev.throughput.sim.SimHost;
import dev.throughput.world.Tiles;
import java.util.ArrayList;
import java.util.IdentityHashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.function.Consumer;
import java.util.function.Supplier;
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
	private final NativeFrame frame = new NativeFrame();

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

	/** {@code kind} is that of a wire, or {@link #SETTINGS}. */
	private record Pair(int kind, int from, int to) {
	}

	private static final int SETTINGS = -1;

	/** What was asked last of two entities somebody is looking at. */
	private static final class Ends {
		volatile @Nullable Object answer;
		volatile boolean pending;
		volatile long asked;
		volatile long read;
	}

	private final ConcurrentHashMap<Pair, Ends> ends = new ConcurrentHashMap<>();

	@Override
	public @Nullable WireAnswer wiring(int kind, int from, int to) {
		return (WireAnswer) ask(new Pair(kind, from, to), () -> new WireAnswer(this.host.wiring(kind, from, to)));
	}

	@Override
	public @Nullable Copies copying(int from, int to) {
		return (Copies) ask(new Pair(SETTINGS, from, to), () -> switch (this.host.copying(from, to)) {
		case 1 -> Copies.SOMETHING;
		case 0 -> Copies.NOTHING;
		default -> Copies.GONE;
		});
	}

	private @Nullable Object ask(Pair pair, Supplier<Object> read) {
		long now = System.nanoTime();
		Ends e = this.ends.computeIfAbsent(pair, k -> new Ends());
		e.asked = now;

		if (!e.pending && (e.answer == null || now - e.read > REFRESH) && !this.reader.isShutdown()) {
			e.pending = true;
			this.reader.execute(() -> {
				e.answer = read.get();
				e.read = System.nanoTime();
				e.pending = false;
				this.ends.values().removeIf(o -> System.nanoTime() - o.asked > FORGET);
			});
		}

		return e.answer;
	}

	/** Longer than for a machine: it changes with what is researched. */
	private static final long REFRESH_FORCE = 500_000_000L;
	private volatile @Nullable ForceDetail force;
	private volatile boolean forcePending;
	private long forceRead = Long.MIN_VALUE / 2;

	@Override
	public @Nullable ForceDetail force(int id) {
		long now = System.nanoTime();
		ForceDetail f = this.force;
		boolean other = f == null || f.force() != id;

		if (!this.forcePending && (other || now - this.forceRead > REFRESH_FORCE) && !this.reader.isShutdown()) {
			this.forcePending = true;
			this.forceRead = now;
			this.reader.execute(() -> {
				this.force = this.host.force(id);
				this.forcePending = false;
			});
		}

		return other ? null : f;
	}

	@Override
	public double simTime() {
		return this.host.simTime();
	}

	@Override
	public void setView(int surface, int cx, int cz, int near, int items) {
		long view = (long) surface << 48 ^ (long) (cx & 0xFFFFF) << 28 ^ (long) (cz & 0xFFFFF) << 8 ^ near << 4 ^ items;

		if (view != this.lastView) {
			this.lastView = view;
			this.host.setView(VIEW, surface, cx, cz, near, items);
		}
	}

	@Override
	public SimFrame frame() {
		this.host.copySections(VIEW, this.frame.data);
		this.frame.wrap();
		return this.frame;
	}

	@Override
	public Statics chunk(int surface, int cx, int cz) {
		return statics(this.host.chunk(surface, cx, cz));
	}

	@Override
	public Statics fresh(int surface, int cx, int cz) {
		return statics(this.host.read(surface, cx, cz));
	}

	@Override
	public Statics bare(int surface, int cx, int cz) {
		return statics(this.host.bare(surface, cx, cz));
	}

	@Override
	public Planned planned(int surface, int cx, int cz) {
		return this.host.planned(surface, cx, cz);
	}

	@Override
	public @Nullable Marks marks(int surface, int cx, int cz, long known) {
		return this.host.marks(surface, cx, cz, known);
	}

	@Override
	public @Nullable Marks marks(int[] ids, long known) {
		return this.host.marks(ids, known);
	}

	private static Statics statics(Tiles tiles) {
		return new Statics(tiles.entities(), tiles.coverage(), tiles.ore(), left(tiles.data()), tiles.data().wires, tiles.data().rails, tiles.data());
	}

	private static int @Nullable [] left(ChunkData data) {
		if (data.ore.length == 0) {
			return null;
		}

		int[] out = new int[Layout.CHUNK * Layout.CHUNK];

		for (ChunkData.Ore o : data.ore) {
			out[o.tile()] = o.amount();
		}

		return out;
	}

	@Override
	public @Nullable Seen seen(int surface) {
		return this.host.seen(Minecraft.getInstance().getUser().getProfileId(), surface);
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

	/** Wraps each section once, so that its identity tells whether it is still the same. */
	private static final class NativeFrame implements SimFrame {
		final SectionFrame data = new SectionFrame();
		private Map<SectionFrame.Section, SimSection> wrapped = new IdentityHashMap<>();
		private List<SimSection> sections = List.of();

		void wrap() {
			Map<SectionFrame.Section, SimSection> now = new IdentityHashMap<>();
			List<SimSection> list = new ArrayList<>(this.data.sections.length);

			for (SectionFrame.Section s : this.data.sections) {
				SimSection old = this.wrapped.get(s);
				SimSection w = old != null ? old : new SimSection.Native(s);
				now.put(s, w);
				list.add(w);
			}

			this.wrapped = now;
			this.sections = list;
		}

		@Override
		public long tick() {
			return this.data.tick;
		}

		@Override
		public List<SimSection> sections() {
			return this.sections;
		}
	}
}
