package dev.throughput.client.render;

import com.mojang.blaze3d.systems.RenderSystem;
import com.mojang.blaze3d.vertex.PoseStack;
import com.mojang.blaze3d.vertex.VertexConsumer;
import dev.throughput.client.SimClient;
import dev.throughput.client.SimFrame;
import dev.throughput.client.SimSection;
import dev.throughput.client.ThroughputClient;
import dev.throughput.nat.ChunkData;
import dev.throughput.nat.Layout;
import dev.throughput.nat.Protos;
import dev.throughput.nat.SectionFrame;
import dev.throughput.world.Scale;
import dev.throughput.world.Surfaces;
import it.unimi.dsi.fastutil.ints.Int2ObjectOpenHashMap;
import it.unimi.dsi.fastutil.ints.IntArrayList;
import it.unimi.dsi.fastutil.ints.IntOpenHashSet;
import it.unimi.dsi.fastutil.longs.Long2ObjectOpenHashMap;
import it.unimi.dsi.fastutil.longs.LongOpenHashSet;
import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;
import net.fabricmc.fabric.api.client.rendering.v1.level.LevelRenderPassRenderContext;
import net.fabricmc.fabric.api.client.rendering.v1.level.LevelSubmitContext;
import net.minecraft.client.Minecraft;
import net.minecraft.client.multiplayer.ClientLevel;
import net.minecraft.client.renderer.Sheets;
import net.minecraft.client.renderer.culling.Frustum;
import net.minecraft.client.renderer.rendertype.PreparedRenderType;
import net.minecraft.client.renderer.texture.OverlayTexture;
import net.minecraft.client.renderer.texture.TextureAtlasSprite;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.util.LightCoordsUtil;
import net.minecraft.world.phys.AABB;
import net.minecraft.world.phys.Vec3;
import org.joml.Matrix4f;
import org.joml.Vector3f;
import org.jspecify.annotations.Nullable;

/**
 * Everything that can move, by sim chunk. What has stood still for a while is
 * built once and stays on the GPU ({@link SectionMesh}); only what moves is
 * written each frame, carried on between ticks by its last velocity.
 */
public final class DynamicRenderer {
	public static final DynamicRenderer INSTANCE = new DynamicRenderer();

	/** Blocks, and tiles, to the core's unit. */
	private static final float FX = (float) Scale.FX;
	private static final float TILE = 1f / Layout.FX;
	private static final float ITEM_HALF = 0.19f * Scale.BLOCKS_PER_TILE;
	/** Belt decks of all our models, and a hair, so items do not share their plane. */
	private static final double DECK = Surfaces.PART_Y + Scale.blocks(4 / 16.0) + 0.01;
	/** Ticks between looks at what has come to rest; what stood through two of them is kept. */
	private static final int SETTLE = 30;
	/** Meshes built in one frame at most, nearest first. */
	private static final int BUILDS = 4;
	/** How high robots fly, and the most a machine stands, in blocks. */
	private static final int ROBOT_HEIGHT = 5 * Scale.BLOCKS_PER_TILE;
	private static final int TALLEST = 10 * Scale.BLOCKS_PER_TILE;
	/** What hangs over the edge of a chunk, in blocks. */
	private static final int OVERHANG = 3 * Scale.BLOCKS_PER_TILE;

	private static final float HALF_TILE = Scale.BLOCKS_PER_TILE / 2f;

	/** Shape codes of {@code signal} models, as art/TPMODEL.md has them. */
	private static final int LAMP_CLEAR = 0;
	private static final int LAMP_CAUTION = 1;
	private static final int LAMP_STOP = 2;
	private static final int LAMP_UNLIT = 3;

	private static final long KEY_ENTITY = 1L << 60;
	private static final long KEY_STALL = 2L << 60;
	private static final long KEY_WIRE = 3L << 60;

	/** An entity with moving parts, and its pose. */
	private static final class Live {
		final ChunkData.Entity entity;
		final BakedTpModel model;
		final AABB bounds;
		long tick = -1;
		int value;
		int delta;
		/** Seconds spent working, as far as this client has watched. */
		float work;
		float progress;
		/** Turns clockwise from the model's north. */
		float turn;
		float ext;
		/** The extension at the last tick, and its step per tick. */
		float extValue;
		float extDelta;
		int item = Layout.NO_ITEM;
		float aim;
		float travel;
		/** Replaces the entity's own shape code; -1 for none. */
		int shape = -1;
		/** Its last record, whether that moves it, and since when it has not. */
		int record = -1;
		boolean arm;
		boolean moves;
		long since;
		/** Drawn from the section's mesh. */
		boolean kept;

		Live(ChunkData.Entity entity, BakedTpModel model, @Nullable Live before) {
			this.entity = entity;
			this.model = model;
			this.ext = this.extValue = model.model.restExt();

			if (before != null) {
				this.tick = before.tick;
				this.value = before.value;
				this.delta = before.delta;
				this.extValue = before.extValue;
				this.extDelta = before.extDelta;
				this.ext = before.ext;
				this.turn = before.turn;
				this.work = before.work;
				this.item = before.item;
				this.travel = before.travel;
			}

			// Arms and rods reach past the footprint, by up to their extension.
			double r = Scale.blocks(Math.max(model.model.w(), model.model.h()) / 2.0 + model.model.restExt());
			double x = entity.x() * (double) FX;
			double z = entity.z() * (double) FX;
			this.bounds = new AABB(x - r, Surfaces.PART_Y, z - r, x + r, Surfaces.PART_Y + TALLEST, z + r);
		}

		/** Like {@link #feed}, for the arm's length. Call it first: that one moves the tick on. */
		void reach(long now, float next) {
			if (now != this.tick) {
				long ticks = now - this.tick;
				this.extDelta = this.tick >= 0 && ticks > 0 && ticks < 8 ? (next - this.extValue) / ticks : 0;
				this.extValue = next;
			}
		}

		/** Follows a wrapping counter and remembers its last step per tick. */
		void feed(long now, int next, int mask) {
			if (now != this.tick) {
				int step = (next - this.value) & mask;
				step = step > mask / 2 ? step - mask - 1 : step;
				long ticks = now - this.tick;
				// A gap means it was out of view: start again without a jump.
				this.delta = this.tick >= 0 && ticks > 0 && ticks < 8 ? (int) (step / ticks) : 0;
				this.value = next;
				this.tick = now;
			}
		}
	}

	/** One sim chunk in view. */
	private static final class Chunk {
		final int cx;
		final int cz;
		SimSection section;
		SimClient.@Nullable Statics statics;
		@Nullable Models models;
		final Int2ObjectOpenHashMap<Live> live = new Int2ObjectOpenHashMap<>();
		final SectionMesh blocks = new SectionMesh();
		final SectionMesh items = new SectionMesh();
		/** Items to write each frame: all but those in the mesh. */
		final IntArrayList loose = new IntArrayList();
		final List<SectionFrame.Carriage> carriages = new ArrayList<>();
		final IntOpenHashSet stalls = new IntOpenHashSet();
		final int[] seen = new int[Layout.KINDS];
		LongOpenHashSet stood = new LongOpenHashSet();
		LongOpenHashSet standing = new LongOpenHashSet();
		long looked;
		boolean wires;
		/** Of the light its meshes were built in, which can arrive after the chunk. */
		long lit;
		boolean visible;
		double distance;
		long frame;

		Chunk(int cx, int cz) {
			this.cx = cx;
			this.cz = cz;
			java.util.Arrays.fill(this.seen, -1);
		}

		void close() {
			this.blocks.close();
			this.items.close();
		}
	}

	private final Long2ObjectOpenHashMap<Chunk> chunks = new Long2ObjectOpenHashMap<>();
	private final Int2ObjectOpenHashMap<float[]> rolled = new Int2ObjectOpenHashMap<>();
	private final List<Chunk> drawn = new ArrayList<>();
	private ThroughputClient.@Nullable View shown;
	private long frameCount;

	private final BlockPos.MutableBlockPos lightPos = new BlockPos.MutableBlockPos();
	private final Vector3f corner = new Vector3f();
	private final Vector3f normal = new Vector3f();
	private final Vector3f hand = new Vector3f();
	private final PoseStack.Pose still = new PoseStack().last();
	private Matrix4f[] world = new Matrix4f[0];

	private int lightX = Integer.MIN_VALUE;
	private int lightZ;
	private int light;
	private double lastTime;
	private long lastTick;
	private Vec3 camera = Vec3.ZERO;
	private @Nullable Frustum frustum;
	private List<PreparedRenderType.Texture> blockTextures = List.of();
	private List<PreparedRenderType.Texture> itemTextures = List.of();

	/** Longest spent since last asked: preparing, building meshes, writing what moves. For measurements. */
	private final long[] worst = new long[3];
	private long frameNanos;
	private int written;
	/** Of the vertices written, those of items on belts. */
	private int writtenItems;
	private int itemVertices;
	private double avgNanos;
	private int vertices;
	private int kept;
	private int built;
	private long builtTotal;

	private DynamicRenderer() {
	}

	/** Vertices written last frame. */
	public int vertices() {
		return this.vertices;
	}

	/** How many of {@link #vertices} were items on belts. */
	public int itemVertices() {
		return this.itemVertices;
	}

	/** Vertices drawn last frame from meshes built earlier. */
	public int kept() {
		return this.kept;
	}

	/** Vertices ever put into meshes. */
	public long builtTotal() {
		return this.builtTotal;
	}

	/** Milliseconds, and starts over. */
	public double[] takeWorst() {
		double[] out = {this.worst[0] / 1e6, this.worst[1] / 1e6, this.worst[2] / 1e6};
		java.util.Arrays.fill(this.worst, 0);
		return out;
	}

	/** Render-thread time per frame, smoothed. */
	public double millis() {
		return this.avgNanos / 1e6;
	}

	private void clear() {
		this.chunks.values().forEach(Chunk::close);
		this.chunks.clear();
		this.drawn.clear();
		this.rolled.clear();
		this.shown = null;
		this.vertices = 0;
		this.kept = 0;
	}

	public void submit(LevelSubmitContext context) {
		ClientLevel level = Minecraft.getInstance().level;
		ThroughputClient.View view = ThroughputClient.view(level);

		if (view != this.shown) {
			clear();
			this.shown = view;
		}

		if (view == null) {
			return;
		}

		// Close out the previous frame's measurement.
		this.vertices = this.written;
		this.itemVertices = this.writtenItems;
		this.writtenItems = 0;
		this.avgNanos += (this.frameNanos - this.avgNanos) * 0.05;
		this.written = 0;

		long start = System.nanoTime();
		Vec3 cam = context.levelState().cameraRenderState.pos;
		this.camera = cam;
		this.frustum = context.levelState().cameraRenderState.cullFrustum;
		int cx = Scale.chunk((int) Math.floor(cam.x));
		int cz = Scale.chunk((int) Math.floor(cam.z));
		view.sim().setView(view.surface(), cx, cz, RenderConfig.NEAR_CHUNKS, RenderConfig.ITEM_CHUNKS);
		SimFrame frame = view.sim().frame();
		// Never run ahead by more than two ticks: a stalled sim should look stalled.
		float ahead = (float) Math.clamp(view.sim().simTime() - frame.tick(), 0, 2);
		double now = frame.tick() + ahead;
		float seconds = (float) Math.clamp((now - this.lastTime) / 60, 0, 0.25);
		this.lastTime = now;
		this.lightX = Integer.MIN_VALUE;
		prepare(view, level, frame, context.levelState().cameraRenderState.cullFrustum, cam, ahead, seconds);
		long prepared = System.nanoTime();
		this.worst[0] = Math.max(this.worst[0], prepared - start);
		build(view, level, frame.tick());
		this.worst[1] = Math.max(this.worst[1], System.nanoTime() - prepared);
		this.lastTick = frame.tick();
		this.blockTextures = Sheets.cutoutBlockItemSheet().prepare().textures();
		this.itemTextures = Sheets.cutoutItemSheet().prepare().textures();
		this.frameNanos = System.nanoTime() - start;

		TextureAtlasSprite[] icons = ItemIcons.of(view.sim().items());
		context.submitNodeCollector().submitCustomGeometry(context.poseStack(), Sheets.cutoutItemSheet(),
				(pose, out) -> timed(() -> movingItems(pose, out, level, view, icons, cam, ahead)));
		context.submitNodeCollector().submitCustomGeometry(context.poseStack(), Sheets.cutoutBlockItemSheet(),
				(pose, out) -> timed(() -> movingParts(pose, out, level, view, frame, cam, ahead, false)));
		context.submitNodeCollector().submitCustomGeometry(context.poseStack(), Sheets.translucentBlockItemSheet(),
				(pose, out) -> timed(() -> movingParts(pose, out, level, view, frame, cam, ahead, true)));
	}

	private void timed(Runnable r) {
		long start = System.nanoTime();
		r.run();
		long spent = System.nanoTime() - start;
		this.frameNanos += spent;
		this.worst[2] = Math.max(this.worst[2], spent);
	}

	/** Draws the kept meshes, inside the game's own pass. */
	public void drawKept(LevelRenderPassRenderContext context) {
		if (this.shown == null || this.drawn.isEmpty()) {
			return;
		}

		long start = System.nanoTime();
		Matrix4f modelView = RenderSystem.getModelViewMatrixCopy();
		int n = 0;

		for (int layer = 0; layer < 2; layer++) {
			SectionMesh.begin(context.renderPass(), layer == 0 ? this.blockTextures : this.itemTextures);

			for (Chunk c : this.drawn) {
				SectionMesh mesh = layer == 0 ? c.blocks : c.items;

				if (mesh.vertices() > 0) {
					mesh.draw(context.renderPass(), modelView, (float) ((double) c.cx * Scale.CHUNK - this.camera.x), (float) (Surfaces.PART_Y - this.camera.y),
							(float) ((double) c.cz * Scale.CHUNK - this.camera.z));
					n += mesh.vertices();
				}
			}
		}

		this.kept = n;
		this.frameNanos += System.nanoTime() - start;
	}

	// ---- keeping up with the sim ----

	private void prepare(ThroughputClient.View view, ClientLevel level, SimFrame frame, Frustum frustum, Vec3 cam, float ahead, float seconds) {
		Models models = Models.current();
		this.frameCount++;
		this.drawn.clear();

		for (SimSection s : frame.sections()) {
			Chunk c = this.chunks.computeIfAbsent(BlockPos.asLong(s.cx(), 0, s.cz()), k -> new Chunk(s.cx(), s.cz()));
			c.frame = this.frameCount;

			if (c.section != s) {
				c.section = s;
				java.util.Arrays.fill(c.seen, -1);
			}

			SimClient.Statics statics = view.statics().peek(view.surface(), c.cx, c.cz);

			// While a chunk is read again, what was there stays on screen.
			if (statics != null && statics != c.statics || c.models != models && statics != null) {
				entities(c, statics, models, view);
			}

			records(c, frame.tick(), view.sim());

			for (Live l : c.live.values()) {
				if (l.moves) {
					advance(l, c.section, frame, ahead, seconds);
				}
			}

			int x0 = c.cx * Scale.CHUNK;
			int z0 = c.cz * Scale.CHUNK;
			double half = Scale.CHUNK / 2.0;
			double dx = Math.max(0, Math.abs(cam.x - x0 - half) - half);
			double dz = Math.max(0, Math.abs(cam.z - z0 - half) - half);
			c.distance = Math.sqrt(dx * dx + dz * dz);
			c.visible = here(level, c) && frustum.isVisible(new AABB(x0 - OVERHANG, Surfaces.PART_Y - 1, z0 - OVERHANG, x0 + Scale.CHUNK + OVERHANG,
					Surfaces.PART_Y + TALLEST, z0 + Scale.CHUNK + OVERHANG));

			if (c.visible) {
				this.drawn.add(c);
			}
		}

		for (Iterator<Chunk> it = this.chunks.values().iterator(); it.hasNext();) {
			Chunk c = it.next();

			if (c.frame != this.frameCount) {
				c.close();
				it.remove();
			}
		}
	}

	/** Whether all the game's chunks under it have arrived; nothing may hang in the air before. */
	private static boolean here(ClientLevel level, Chunk c) {
		for (int i = 0; i < Scale.GAME_CHUNKS * Scale.GAME_CHUNKS; i++) {
			if (!level.hasChunk(c.cx * Scale.GAME_CHUNKS + i % Scale.GAME_CHUNKS, c.cz * Scale.GAME_CHUNKS + i / Scale.GAME_CHUNKS)) {
				return false;
			}
		}

		return true;
	}

	private static void entities(Chunk c, SimClient.Statics statics, Models models, ThroughputClient.View view) {
		Int2ObjectOpenHashMap<Live> before = c.live.clone();
		c.live.clear();
		c.statics = statics;
		c.models = models;

		for (ChunkData.Entity e : statics.entities()) {
			Protos.EntityProto p = view.sim().entity(e.proto());

			// Each belongs to the chunk of its north-west tile, as in the core's frames.
			if (p != null && p.entityClass() != Layout.CLASS_STOCK && e.minX(p) >> 5 == c.cx && e.minZ(p) >> 5 == c.cz
					&& models.get(p).hasDynamic) {
				c.live.put(e.id(), new Live(e, models.get(p), before.get(e.id())));
			}
		}

		// Entities may have come, gone or turned: start over.
		c.blocks.close();
		c.wires = false;
		c.seen[Layout.KIND_ARMS] = c.seen[Layout.KIND_ANIMS] = c.seen[Layout.KIND_SIGNALS] = -1;
		c.looked = 0;
	}

	private boolean changed(Chunk c, int kind) {
		int v = c.section.version(kind);

		if (c.seen[kind] == v) {
			return false;
		}

		c.seen[kind] = v;
		return true;
	}

	private void wake(Chunk c, Live l, boolean moves, long tick) {
		if (moves && l.kept) {
			c.blocks.remove(KEY_ENTITY | l.entity.id() & 0xFFFFFFFFL);
			c.items.remove(KEY_ENTITY | l.entity.id() & 0xFFFFFFFFL);
			l.kept = false;
		}

		if (moves || l.moves) {
			l.since = tick;
		}

		l.moves = moves;
	}

	private void records(Chunk c, long tick, SimClient sim) {
		SimSection s = c.section;

		if (changed(c, Layout.KIND_ARMS)) {
			for (int i = 0, n = s.count(Layout.KIND_ARMS); i < n; i++) {
				Live l = c.live.get(s.armEntity(i));

				if (l != null) {
					int item = s.armItem(i);
					boolean rests = s.armState(i) == Layout.ARM_AT_PICKUP || s.armState(i) == Layout.ARM_AT_DROP;
					boolean same = l.arm && l.item == item && l.value == s.armRot(i) && l.extValue == s.armExt(i) * TILE;
					l.arm = true;
					l.record = i;
					l.item = item;
					l.reach(tick, s.armExt(i) * TILE);
					l.feed(tick, s.armRot(i), 0xFFFF);
					wake(c, l, !rests || !same, tick);
				}
			}
		}

		if (changed(c, Layout.KIND_ANIMS)) {
			for (int i = 0, n = s.count(Layout.KIND_ANIMS); i < n; i++) {
				Live l = c.live.get(s.animEntity(i));

				if (l != null) {
					boolean same = l.value == s.animProgress(i);
					l.record = i;
					l.feed(tick, s.animProgress(i), 0xFF);
					wake(c, l, s.animState(i) != 0 || !same, tick);
				}
			}
		}

		if (changed(c, Layout.KIND_SIGNALS)) {
			for (int i = 0, n = s.count(Layout.KIND_SIGNALS); i < n; i++) {
				Live l = c.live.get(s.signalEntity(i));

				if (l != null) {
					int shape = lamp(s.signalState(i));

					if (shape != l.shape) {
						wake(c, l, true, tick);
						l.shape = shape;
						l.moves = false;
					}
				}
			}
		}

		if (changed(c, Layout.KIND_STALLS)) {
			IntOpenHashSet now = new IntOpenHashSet();

			for (int i = 0, n = s.count(Layout.KIND_STALLS); i < n; i++) {
				now.add(s.stallEntity(i));
			}

			for (int id : c.stalls) {
				if (!now.contains(id)) {
					c.blocks.remove(KEY_STALL | id & 0xFFFFFFFFL);
				}
			}

			c.stalls.clear();
			c.stalls.addAll(now);
		}

		if (changed(c, Layout.KIND_CARRIAGES) || c.section.count(Layout.KIND_CARRIAGES) != c.carriages.size()) {
			c.carriages.clear();

			for (int i = 0, n = s.count(Layout.KIND_CARRIAGES); i < n; i++) {
				SectionFrame.Carriage r = s.carriage(i);
				c.carriages.add(r);

				if (tick != this.lastTick && r.speed() != 0) {
					this.rolled.computeIfAbsent(r.entity(), k -> new float[1])[0] += r.speed() * TILE * Math.clamp(tick - this.lastTick, 0, 8);
				}
			}
		}

		if (changed(c, Layout.KIND_ITEMS)) {
			items(c);
		}
	}

	/**
	 * The lamp a signal shows. The core counts from closed up to open, the art's
	 * {@code signal} shapes from clear down to stop: this is the only place that
	 * turns one into the other.
	 */
	private static int lamp(int state) {
		return switch (state) {
		case Layout.SIGNAL_OPEN -> LAMP_CLEAR;
		case Layout.SIGNAL_PARTIAL, Layout.SIGNAL_RESERVED -> LAMP_CAUTION;
		case Layout.SIGNAL_CLOSED, Layout.SIGNAL_SHUT -> LAMP_STOP;
		default -> LAMP_UNLIT;
		};
	}

	private static long itemKey(SimSection s, int i) {
		return (long) (s.itemX(i) & 0x3FFFFF) << 38 | (long) (s.itemZ(i) & 0x3FFFFF) << 16 | s.itemId(i);
	}

	/** Sorts items into those the mesh shows and the rest, and blots out what has left. */
	private static void items(Chunk c) {
		SimSection s = c.section;
		c.loose.clear();
		c.standing.clear();
		int found = 0;

		for (int i = 0, n = s.count(Layout.KIND_ITEMS); i < n; i++) {
			if (s.itemVx(i) == 0 && s.itemVz(i) == 0) {
				long key = itemKey(s, i);
				c.standing.add(key);

				if (c.items.has(key)) {
					found++;
					continue;
				}
			}

			c.loose.add(i);
		}

		if (found < c.items.size()) {
			List<Long> gone = new ArrayList<>();

			for (long key : c.items.keys()) {
				if (key >>> 60 == 0 && !c.standing.contains(key)) {
					gone.add(key);
				}
			}

			// Where a whole jam sets off, a fresh mesh is cheaper than many holes.
			if (gone.size() > 200) {
				for (Live l : c.live.values()) {
					l.kept = false;
				}

				c.items.close();
				c.blocks.close();
				c.wires = false;
				c.loose.clear();

				for (int i = 0, n = s.count(Layout.KIND_ITEMS); i < n; i++) {
					c.loose.add(i);
				}
			} else {
				gone.forEach(c.items::remove);
			}
		}
	}

	private static void advance(Live l, SimSection s, SimFrame f, float ahead, float seconds) {
		if (l.arm) {
			// One that rests must not creep on with the speed it came in at.
			boolean rests = l.record >= 0 && l.record < s.count(Layout.KIND_ARMS)
					&& (s.armState(l.record) == Layout.ARM_AT_PICKUP || s.armState(l.record) == Layout.ARM_AT_DROP);
			float on = rests ? 0 : ahead;
			l.ext = l.extValue + l.extDelta * on;
			l.turn = (l.value + l.delta * on - l.entity.dir() * 4096) / 65536f;
		} else {
			l.progress = Math.clamp((l.value + l.delta * ahead) / 255f, 0, 1);

			if (l.record >= 0 && l.record < s.count(Layout.KIND_ANIMS) && s.animState(l.record) != 0) {
				l.work += seconds * s.animPower(l.record) / 255;
			}
		}

		l.aim = f.aim(l.entity.id()) - l.entity.dir() / 16f;
		l.travel = f.travel(l.entity.id());
	}

	// ---- building meshes ----

	private void build(ThroughputClient.View view, ClientLevel level, long tick) {
		int left = BUILDS;
		this.built = 0;
		List<Chunk> order = new ArrayList<>(this.drawn);
		order.sort((a, b) -> Double.compare(a.distance, b.distance));

		for (Chunk c : order) {
			if (left == 0) {
				break;
			}

			if (tick - c.looked < SETTLE && c.looked != 0 || c.statics == null) {
				continue;
			}

			boolean first = c.looked == 0;
			c.looked = tick;
			// Standing now and at the last look: worth keeping.
			LongOpenHashSet keep = new LongOpenHashSet(c.standing);

			if (!first) {
				keep.retainAll(c.stood);
			}

			c.stood = new LongOpenHashSet(c.standing);
			int resting = 0;
			int fresh = 0;

			for (Live l : c.live.values()) {
				if (!l.moves && (first || tick - l.since >= SETTLE)) {
					resting++;
					fresh += l.kept ? 0 : 1;
				}
			}

			int stalled = 0;

			for (int id : c.stalls) {
				stalled += c.blocks.has(KEY_STALL | id & 0xFFFFFFFFL) ? 0 : 1;
			}

			int more = 0;

			for (long key : keep) {
				more += c.items.has(key) ? 0 : 1;
			}

			// A few more are not worth building everything again.
			boolean again = !c.wires || c.lit != lightSum(level, c) || fresh * 8 > resting || more * 8 > keep.size() || stalled * 8 > c.stalls.size();

			if (again) {
				rebuild(c, view, level, keep, first, tick);
				left--;
			}
		}
	}

	/** Tells one state of a chunk's light from another, by a sample every four tiles. */
	private long lightSum(ClientLevel level, Chunk c) {
		long sum = 0;

		for (int z = 2; z < 32; z += 4) {
			for (int x = 2; x < 32; x += 4) {
				sum = sum * 31 + LightCoordsUtil.getLightCoords(level, this.lightPos.set(c.cx * Scale.CHUNK + Scale.block(x), Surfaces.PART_Y, c.cz * Scale.CHUNK + Scale.block(z)));
			}
		}

		return sum;
	}

	private void rebuild(Chunk c, ThroughputClient.View view, ClientLevel level, LongOpenHashSet keep, boolean first, long tick) {
		Vec3 origin = new Vec3(c.cx * Scale.CHUNK, Surfaces.PART_Y, c.cz * Scale.CHUNK);
		c.lit = lightSum(level, c);
		SectionMesh.Builder b = new SectionMesh.Builder();

		for (Live l : c.live.values()) {
			l.kept = !l.moves && (first || tick - l.since >= SETTLE);

			if (l.kept) {
				if (l.arm) {
					l.ext = l.extValue;
					l.turn = (l.value - l.entity.dir() * 4096) / 65536f;
				}

				b.mark(KEY_ENTITY | l.entity.id() & 0xFFFFFFFFL, draw(this.still, b.out, level, l, origin, true, false));
			}
		}

		for (ChunkData.Entity e : c.statics.entities()) {
			if (c.stalls.contains(e.id())) {
				Protos.EntityProto p = view.sim().entity(e.proto());
				b.mark(KEY_STALL | e.id() & 0xFFFFFFFFL, stopped(b.out, level, e, p, c.models.get(p), origin));
			}
		}

		c.wires = true;

		for (ChunkData.Wire w : c.statics.wires()) {
			if (w.own()) {
				int n = Wires.draw(b.out, w, view, c.models, origin, light(level, w.ax() * (double) FX, w.az() * (double) FX));

				if (n < 0) {
					// The far end's chunk is still being read: look again next time.
					c.wires = false;
				} else {
					b.mark(KEY_WIRE | (w.a() * 0x9E3779B97F4A7C15L ^ w.b() * 31L + w.colour() * 7L + w.aSide()) & 0x0FFFFFFFFFFFFFFFL, n);
				}
			}
		}

		c.blocks.set(b);
		TextureAtlasSprite[] icons = ItemIcons.of(view.sim().items());
		SectionMesh.Builder d = new SectionMesh.Builder();
		SimSection s = c.section;
		c.loose.clear();

		for (int i = 0, n = s.count(Layout.KIND_ITEMS); i < n; i++) {
			long key = itemKey(s, i);

			if (s.itemVx(i) != 0 || s.itemVz(i) != 0 || !keep.contains(key)) {
				c.loose.add(i);
			} else if (s.itemId(i) < icons.length) {
				double x = s.itemX(i) * (double) FX;
				double z = s.itemZ(i) * (double) FX;
				sprite(this.still, d.out, icons[s.itemId(i)], (float) (x - origin.x), (float) (DECK - origin.y), (float) (z - origin.z), ITEM_HALF,
						light(level, x, z));
				d.mark(key, 4);
			}
		}

		for (Live l : c.live.values()) {
			if (l.kept && l.item < icons.length && held(l, origin)) {
				sprite(this.still, d.out, icons[l.item], this.hand.x, this.hand.y, this.hand.z, ITEM_HALF,
						light(level, l.entity.x() * (double) FX, l.entity.z() * (double) FX));
				d.mark(KEY_ENTITY | l.entity.id() & 0xFFFFFFFFL, 4);
			}
		}

		c.items.set(d);
		this.built = c.blocks.vertices() + c.items.vertices();
		this.builtTotal += this.built;
	}

	/** A belt's surface once more, holding still, a hair above the scrolling one. */
	private int stopped(VertexConsumer out, ClientLevel level, ChunkData.Entity e, Protos.EntityProto p, BakedTpModel m, Vec3 origin) {
		int n = 0;

		for (int z = 0; z < e.depth(p); z++) {
			for (int x = 0; x < e.width(p); x++) {
				double wx = Scale.block(e.minX(p) + x);
				double wz = Scale.block(e.minZ(p) + z);
				int light = light(level, wx, wz);

				for (BakedTpModel.BakedQuad q : m.cell(m.shape(e) | Layout.SHAPE_STOPPED, e.dir(), x, z)) {
					if (q.strip() && q.face() == Direction.UP) {
						for (int k = 0; k < 4; k++) {
							out.addVertex((float) (wx - origin.x) + q.pos()[k * 3], q.pos()[k * 3 + 1] + 0.004f,
									(float) (wz - origin.z) + q.pos()[k * 3 + 2], q.color(), q.uv()[k * 2], q.uv()[k * 2 + 1], OverlayTexture.NO_OVERLAY,
									light, 0, 1, 0);
						}

						n += 4;
					}
				}
			}
		}

		return n;
	}

	// ---- writing what moves ----

	/** Negative where no chunk is loaded. Items come in belt order, so remembering one tile saves most lookups. */
	private int light(ClientLevel level, double x, double z) {
		int bx = Scale.block(Scale.tile((int) Math.floor(x)));
		int bz = Scale.block(Scale.tile((int) Math.floor(z)));

		if (bx != this.lightX || bz != this.lightZ) {
			this.lightX = bx;
			this.lightZ = bz;
			this.light = level.hasChunk(Math.floorDiv(bx, Scale.GAME_CHUNK), Math.floorDiv(bz, Scale.GAME_CHUNK)) ? LightCoordsUtil.getLightCoords(level, this.lightPos.set(bx, Surfaces.PART_Y, bz)) : -1;
		}

		return this.light;
	}

	private void sprite(PoseStack.Pose pose, VertexConsumer out, TextureAtlasSprite s, float x, float y, float z, float half, int light) {
		vertex(pose, out, x - half, y, z - half, s.getU0(), s.getV0(), light);
		vertex(pose, out, x - half, y, z + half, s.getU0(), s.getV1(), light);
		vertex(pose, out, x + half, y, z + half, s.getU1(), s.getV1(), light);
		vertex(pose, out, x + half, y, z - half, s.getU1(), s.getV0(), light);
	}

	private void vertex(PoseStack.Pose pose, VertexConsumer out, float x, float y, float z, float u, float v, int light) {
		if ((pose.pose().properties() & Matrix4f.PROPERTY_IDENTITY) == 0) {
			pose.pose().transformPosition(x, y, z, this.corner);
			x = this.corner.x;
			y = this.corner.y;
			z = this.corner.z;
		}

		out.addVertex(x, y, z, -1, u, v, OverlayTexture.NO_OVERLAY, light, 0, 1, 0);
	}

	/** Items dwindle to nothing over the last stretch instead of vanishing at once. */
	private static float size(double d2) {
		return d2 < RenderConfig.ITEM_FULL * RenderConfig.ITEM_FULL ? ITEM_HALF
				: ITEM_HALF * (float) ((RenderConfig.ITEM_DISTANCE - Math.sqrt(d2)) / (RenderConfig.ITEM_DISTANCE - RenderConfig.ITEM_FULL));
	}

	private void movingItems(PoseStack.Pose pose, VertexConsumer out, ClientLevel level, ThroughputClient.View view, TextureAtlasSprite[] icons,
			Vec3 cam, float ahead) {
		double dy = DECK - cam.y;
		double far = RenderConfig.ITEM_DISTANCE * RenderConfig.ITEM_DISTANCE;

		for (Chunk c : this.drawn) {
			SimSection s = c.section;

			for (int k = 0, n = c.distance < RenderConfig.ITEM_DISTANCE ? c.loose.size() : 0; k < n; k++) {
				int i = c.loose.getInt(k);
				int id = s.itemId(i);
				// Subtract in double: far from the origin a float loses sub-pixels.
				double x = (s.itemX(i) + s.itemVx(i) * ahead) * (double) FX;
				double z = (s.itemZ(i) + s.itemVz(i) * ahead) * (double) FX;
				double dx = x - cam.x;
				double dz = z - cam.z;
				double d2 = dx * dx + dy * dy + dz * dz;

				if (d2 < far && id < icons.length) {
					sprite(pose, out, icons[id], (float) dx, (float) dy, (float) dz, size(d2), light(level, x, z));
					this.written += 4;
					this.writtenItems += 4;
				}
			}

			for (Live l : c.live.values()) {
				if (!l.kept && l.item < icons.length && seen(l) && held(l, cam)) {
					sprite(pose, out, icons[l.item], this.hand.x, this.hand.y, this.hand.z, ITEM_HALF,
							light(level, l.entity.x() * (double) FX, l.entity.z() * (double) FX));
					this.written += 4;
				}
			}

			for (int i = 0, n = s.count(Layout.KIND_ROBOTS); i < n; i++) {
				SectionFrame.Robot r = s.robot(i);
				double x = (r.x() + r.vx() * ahead) * (double) FX;
				double z = (r.z() + r.vz() * ahead) * (double) FX;

				if (r.cargo() < icons.length) {
					sprite(pose, out, icons[r.cargo()], (float) (x - cam.x), (float) (Surfaces.PART_Y + ROBOT_HEIGHT - 0.05 - cam.y), (float) (z - cam.z),
							ITEM_HALF, light(level, x, z));
					this.written += 4;
				}
			}
		}
	}

	private boolean seen(Live l) {
		return this.frustum == null || this.frustum.isVisible(l.bounds);
	}

	/** Sets {@link #hand} to where an arm holds its item, from {@code origin}; false if it has no hand. */
	private boolean held(Live l, Vec3 origin) {
		TpModel.Hand h = l.model.model.hand();

		if (h == null || !l.arm) {
			return false;
		}

		transforms(l.model, l, l.entity.x() * (double) FX - origin.x, Surfaces.PART_Y - origin.y, l.entity.z() * (double) FX - origin.z,
				l.entity.dir() / 16f);
		this.world[h.part()].transformPosition(h.pos()[0] * BakedTpModel.BLOCK, h.pos()[1] * BakedTpModel.BLOCK, h.pos()[2] * BakedTpModel.BLOCK, this.hand);
		return true;
	}

	private void movingParts(PoseStack.Pose pose, VertexConsumer out, ClientLevel level, ThroughputClient.View view, SimFrame frame, Vec3 cam,
			float ahead, boolean glass) {
		for (Chunk c : this.drawn) {
			for (Live l : c.live.values()) {
				if (glass ? l.model.hasMovingGlass && seen(l) : !l.kept && seen(l)) {
					this.written += draw(pose, out, level, l, cam, l.bounds.distanceToSqr(cam) < RenderConfig.SPIN_DISTANCE * RenderConfig.SPIN_DISTANCE,
							glass);
				}
			}

			robots(pose, out, level, view, c, frame, cam, ahead, glass);
			carriages(pose, out, level, view, c, cam, ahead, glass);
		}
	}

	private void robots(PoseStack.Pose pose, VertexConsumer out, ClientLevel level, ThroughputClient.View view, Chunk c, SimFrame frame, Vec3 cam,
			float ahead, boolean glass) {
		SimSection s = c.section;

		for (int i = 0, n = s.count(Layout.KIND_ROBOTS); i < n; i++) {
			SectionFrame.Robot r = s.robot(i);
			double x = (r.x() + r.vx() * ahead) * (double) FX;
			double z = (r.z() + r.vz() * ahead) * (double) FX;
			double d2 = cam.distanceToSqr(x, Surfaces.PART_Y + ROBOT_HEIGHT, z);

			// Far off, a swarm is told by every other one of it, then every fourth.
			if (d2 > RenderConfig.ROBOTS_HALF * RenderConfig.ROBOTS_HALF
					&& (r.id() & (d2 > RenderConfig.ROBOTS_QUARTER * RenderConfig.ROBOTS_QUARTER ? 3 : 1)) != 0 || r.item() >= view.sim().items().size()) {
				continue;
			}

			BakedTpModel m = c.models == null ? null : c.models.named(view.sim().items().get(r.item()).name(), 1, 1);

			if (m == null || glass && !m.hasGlass) {
				continue;
			}

			boolean heads = r.toX() != r.x() || r.toZ() != r.z();
			float heading = heads ? (float) (Math.atan2(r.toX() - r.x(), r.z() - r.toZ()) / (2 * Math.PI)) : (r.id() & 7) / 8f;
			Live l = body(m);
			l.work = (frame.tick() + ahead + r.id() * 7) / 60f;
			// A slow bob, each in its own time.
			double y = Surfaces.PART_Y + ROBOT_HEIGHT + Math.sin((frame.tick() + ahead + r.id() * 13) / 20) * Scale.blocks(0.06);
			transforms(m, l, x - cam.x, y - cam.y, z - cam.z, heading);
			this.written += parts(pose, out, m, 0, light(level, x, z), d2 < RenderConfig.SPIN_DISTANCE * RenderConfig.SPIN_DISTANCE, true, glass);
		}
	}

	private void carriages(PoseStack.Pose pose, VertexConsumer out, ClientLevel level, ThroughputClient.View view, Chunk c, Vec3 cam, float ahead,
			boolean glass) {
		for (SectionFrame.Carriage r : c.carriages) {
			Protos.EntityProto p = view.sim().entity(r.proto());

			if (p == null || c.models == null) {
				continue;
			}

			double turn = r.orientation() / 65536.0;
			double step = r.speed() * ahead * TILE;
			double x = r.x() * (double) FX + Math.sin(turn * 2 * Math.PI) * Scale.blocks(step);
			double z = r.z() * (double) FX - Math.cos(turn * 2 * Math.PI) * Scale.blocks(step);
			double y = Surfaces.PART_Y + Scale.blocks(r.height() / 255.0 * 52 / 16);
			BakedTpModel m = c.models.get(p);

			if (glass && !m.hasGlass) {
				continue;
			}

			Live l = body(m);
			float[] rolled = this.rolled.get(r.entity());
			l.travel = (rolled == null ? 0 : rolled[0]) + (float) step;
			transforms(m, l, x - cam.x, y - cam.y, z - cam.z, (float) turn);
			this.written += parts(pose, out, m, 0, light(level, x, z), true, true, glass);
		}
	}

	private static final ChunkData.Entity NOWHERE = new ChunkData.Entity(-1, 0, 0, 0, 0, 0, 0);
	private final java.util.Map<BakedTpModel, Live> bodies = new java.util.IdentityHashMap<>();

	/** A pose to fill in, for things that are not entities of a chunk. */
	private Live body(BakedTpModel m) {
		return this.bodies.computeIfAbsent(m, k -> new Live(NOWHERE, k, null));
	}

	/** Vertices written. {@code origin} is what positions count from. */
	private int draw(PoseStack.Pose pose, VertexConsumer out, ClientLevel level, Live l, Vec3 origin, boolean spins, boolean glass) {
		double x = l.entity.x() * (double) FX;
		double z = l.entity.z() * (double) FX;
		transforms(l.model, l, x - origin.x, Surfaces.PART_Y - origin.y, z - origin.z, l.entity.dir() / 16f);
		return parts(pose, out, l.model, l.shape >= 0 ? l.shape : l.model.shape(l.entity), light(level, x, z), spins, false, glass);
	}

	/** Fills {@link #world} with each part's transform for a model standing at a point, turned clockwise. */
	private void transforms(BakedTpModel model, Live l, double x, double y, double z, float turns) {
		TpModel m = model.model;
		List<TpModel.Part> parts = m.parts();

		if (this.world.length < parts.size()) {
			this.world = new Matrix4f[parts.size()];

			for (int i = 0; i < this.world.length; i++) {
				this.world[i] = new Matrix4f();
			}
		}

		for (int i = 0; i < parts.size(); i++) {
			TpModel.Part p = parts.get(i);
			Matrix4f t = this.world[i];

			if (p.parent() >= 0) {
				t.set(this.world[p.parent()]);
			} else {
				t.translation((float) x, (float) y, (float) z).rotateY((float) (-2 * Math.PI) * turns).translate(-m.w() * HALF_TILE, 0, -m.h() * HALF_TILE);
			}

			TpModel.Anim a = p.anim();

			if (a != null) {
				float v = a.value(switch (a.driver()) {
				case WORK -> l.work;
				case PROGRESS -> l.progress;
				case ARM_ROT -> l.turn;
				case ARM_EXT -> l.ext;
				case AIM -> l.aim;
				case TRAVEL -> l.travel;
				});
				a.apply(t, v, BakedTpModel.BLOCK);
			}
		}
	}

	/** Writes the parts posed by {@link #transforms}: the moving ones, or {@code all} of them; either their glass or the rest. */
	private int parts(PoseStack.Pose pose, VertexConsumer out, BakedTpModel model, int shape, int light, boolean spins, boolean all,
			boolean glass) {
		List<TpModel.Part> parts = model.model.parts();
		int n = 0;

		for (int i = 0; i < parts.size(); i++) {
			TpModel.Part part = parts.get(i);
			BakedTpModel.BakedQuad[] quads = all ? model.allQuads(i) : model.dynamicQuads(i);

			if (quads.length == 0 || part.spins() && !spins || !part.visible(shape)) {
				continue;
			}

			Matrix4f t = this.world[i];

			for (BakedTpModel.BakedQuad q : quads) {
				if (q.glass() != glass) {
					continue;
				}

				Direction d = q.face();
				Vector3f nv = t.transformDirection(d.getStepX(), d.getStepY(), d.getStepZ(), this.normal);
				float shade = 1;

				// Terrain shades faces by direction. Do the same, blended while turning,
				// and give the shader an upright normal so it adds nothing: moving
				// parts then match the still ones they are attached to.
				if (!q.glow()) {
					shade = nv.x * nv.x * 0.6f + nv.z * nv.z * 0.8f + nv.y * nv.y * (nv.y > 0 ? 1 : 0.5f);
				}

				int lit = q.glow() ? RenderConfig.FULL_BRIGHT : light;

				for (int k = 0; k < 4; k++) {
					t.transformPosition(q.pos()[k * 3], q.pos()[k * 3 + 1], q.pos()[k * 3 + 2], this.corner);
					pose.pose().transformPosition(this.corner);
					out.addVertex(this.corner.x, this.corner.y, this.corner.z, q.color(k, shade), q.uv()[k * 2], q.uv()[k * 2 + 1], OverlayTexture.NO_OVERLAY, lit, 0,
							1, 0);
				}

				n += 4;
			}

		}

		return n;
	}

	static int shade(int argb, float by) {
		int k = Math.min(256, Math.round(by * 256));
		return argb & 0xFF000000 | (argb >> 16 & 255) * k >> 8 << 16 | (argb >> 8 & 255) * k >> 8 << 8 | (argb & 255) * k >> 8;
	}
}
