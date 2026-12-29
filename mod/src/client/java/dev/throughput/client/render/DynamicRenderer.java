package dev.throughput.client.render;

import com.mojang.blaze3d.systems.RenderSystem;
import dev.throughput.client.SimClient;
import dev.throughput.client.SimFrame;
import dev.throughput.client.SimSection;
import dev.throughput.client.ThroughputClient;
import dev.throughput.client.Trains;
import dev.throughput.nat.ChunkData;
import dev.throughput.nat.Layout;
import dev.throughput.nat.Protos;
import dev.throughput.nat.SectionFrame;
import dev.throughput.sim.SimEvent;
import dev.throughput.world.Carriage;
import dev.throughput.world.ModelBox;
import dev.throughput.world.Scale;
import dev.throughput.world.Surfaces;
import dev.throughput.world.TrackPath;
import it.unimi.dsi.fastutil.ints.Int2ObjectOpenHashMap;
import it.unimi.dsi.fastutil.ints.IntOpenHashSet;
import it.unimi.dsi.fastutil.longs.Long2ObjectOpenHashMap;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Comparator;
import java.util.HashMap;
import java.util.IdentityHashMap;
import java.util.Iterator;
import java.util.List;
import java.util.Map;
import net.fabricmc.fabric.api.client.rendering.v1.level.LevelRenderPassRenderContext;
import net.fabricmc.fabric.api.client.rendering.v1.level.LevelSubmitContext;
import net.minecraft.client.Minecraft;
import net.minecraft.client.multiplayer.ClientLevel;
import net.minecraft.client.renderer.Sheets;
import net.minecraft.client.renderer.culling.Frustum;
import net.minecraft.client.renderer.rendertype.PreparedRenderType;
import net.minecraft.client.renderer.texture.TextureAtlasSprite;
import net.minecraft.core.BlockPos;
import net.minecraft.core.SectionPos;
import net.minecraft.util.LightCoordsUtil;
import net.minecraft.world.phys.AABB;
import net.minecraft.world.phys.Vec3;
import org.joml.Matrix4f;
import org.joml.Vector3f;
import org.jspecify.annotations.Nullable;

/**
 * Everything that can move, by sim chunk. The chunk's own mesh holds what never
 * does; the rest is drawn many of a kind at once ({@link Instances}). What has
 * stood still for a while keeps its place in a list that is only copied when
 * something in it changes; what moves is posed again each frame, carried on
 * between ticks by its last velocity. Nothing here looks at a thing that rests.
 */
public final class DynamicRenderer {
	public static final DynamicRenderer INSTANCE = new DynamicRenderer();

	/** Blocks, and tiles, to the core's unit. */
	private static final float FX = (float) Scale.FX;
	private static final float TILE = 1f / Layout.FX;
	private static final float ITEM_HALF = 0.19f * Scale.BLOCKS_PER_TILE;
	/** How high things ride on all our belts, and a hair, so they do not share a plane with them. In blocks, as all heights here from the ground. */
	private static final float DECK = (float) Scale.blocks(5 / 16.0) + 0.01f;
	/** Ticks between looks at what has come to rest, and that a thing must have rested to be let alone. */
	private static final int SETTLE = 30;
	/** Chunks gone through again in one frame at most, nearest first. */
	private static final int BUILDS = 4;
	/** So many movers that rest are not worth going through a chunk again. */
	private static final int FEW = 12;
	/** How high robots fly, and the most a machine stands, in blocks. */
	private static final int ROBOT_HEIGHT = 5 * Scale.BLOCKS_PER_TILE;
	private static final int TALLEST = 10 * Scale.BLOCKS_PER_TILE;
	/** What hangs over the edge of a chunk, in blocks. */
	private static final int OVERHANG = 4 * Scale.BLOCKS_PER_TILE;
	/** How far the camera gets from the point instances count from, so that floats stay fine enough. */
	private static final int STRAY = 512;
	/** The clock the shaders get starts over after so many ticks, a whole number of turns of all that follows it. */
	static final int CLOCK = 9600;
	/** The part of a gate's way it goes in a second. */
	private static final float GATE_SPEED = 3;
	/** How far through its attack a worm holds while it spits, and what it goes of that in a second. */
	private static final float STRUCK = 0.5f;
	private static final float STRIKE_SPEED = 2;
	/** Where what a creature spits leaves it, in blocks: ahead of its middle, and above the ground. */
	private static final float SPIT_AHEAD = 0.5f;
	private static final float SPIT_HEIGHT = 1.5f;

	/** Shape codes of {@code signal} models, as art/TPMODEL.md has them. */
	private static final int LAMP_CLEAR = 0;
	private static final int LAMP_CAUTION = 1;
	private static final int LAMP_STOP = 2;
	private static final int LAMP_UNLIT = 3;
	/** And of {@code robot} ones: flying, and the same from afar. */
	private static final int FLYING = 0;
	private static final int FAR_OFF = 1;

	// Not for the fields: the one instance is made before these are set.
	private static final int P = Instances.STRIDE;
	private static final int T = Instances.THING_STRIDE;

	/** An entity with parts the chunk's mesh leaves out, and its pose. */
	private static final class Live {
		final ChunkData.Entity entity;
		final BakedTpModel model;
		final List<BakedTpModel.Group> groups;
		final AABB bounds;
		final int entityClass;
		/** The game's chunk it stands in, of those under the sim's. */
		final int cell;
		final boolean cycles;
		final boolean aims;
		final boolean strikes;
		int shape;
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
		float attack;
		float travel;
		float bogieFront;
		float bogieBack;
		boolean works;
		int power = 255;
		boolean arm;
		boolean waits;
		/** Under way on its own, or because it works. */
		boolean moves;
		boolean spins;
		/** What leaves it while it works. */
		Plumes.Source @Nullable [] gives;
		int strength;
		/** Since when nothing about it has changed. */
		long since;
		/** In the chunk's list of what rests, and where: slot and place for each record. */
		boolean kept;
		int[] places = {};
		int placed;
		int heldAt = -1;
		int light;
		/** What it looked like last, for as long as it does not change. */
		int[] record = {};
		PartMesh[] meshes = {};
		int recorded = -1;

		Live(ChunkData.Entity entity, BakedTpModel model, int entityClass, int cell, @Nullable Live before) {
			this.entity = entity;
			this.model = model;
			this.groups = model.groups();
			this.entityClass = entityClass;
			this.cell = cell;
			this.shape = model.shape(entity);
			this.cycles = model.follows(TpModel.Driver.WORK) || model.follows(TpModel.Driver.PROGRESS);
			this.aims = model.follows(TpModel.Driver.AIM);
			this.strikes = model.follows(TpModel.Driver.ATTACK);
			float[] pose = model.model.pose();
			this.ext = this.extValue = model.model.restExt();
			this.work = entityClass == Layout.CLASS_TURRET ? 0 : pose[TpModel.Driver.WORK.ordinal()];
			this.progress = pose[TpModel.Driver.PROGRESS.ordinal()];
			this.aim = pose[TpModel.Driver.AIM.ordinal()];

			if (before != null) {
				this.shape = before.shape;
				this.tick = before.tick;
				this.value = before.value;
				this.delta = before.delta;
				this.extValue = before.extValue;
				this.extDelta = before.extDelta;
				this.ext = before.ext;
				this.turn = before.turn;
				this.work = before.work;
				this.progress = before.progress;
				this.aim = before.aim;
				this.attack = before.attack;
				this.item = before.item;
				this.travel = before.travel;
				this.works = before.works;
				this.strength = before.strength;
				this.power = before.power;
				this.arm = before.arm;
			}

			double r = model.reach();
			double x = entity.x() * (double) FX;
			double z = entity.z() * (double) FX;
			this.bounds = new AABB(x - r, INSTANCE.y, z - r, x + r, INSTANCE.y + TALLEST, z + r);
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

		/** The brightness left to a group as things are, 0 for none of it. */
		float bright(BakedTpModel.Group g) {
			float b = this.works ? 1 : g.idle();
			return this.power == 0 ? Math.min(b, g.unpowered()) : b;
		}

		/** Where each driver is, if the model does not hold it. */
		float driver(TpModel.Driver d) {
			float held = this.model.model.hold()[d.ordinal()];

			if (held == held) {
				return held;
			}

			return switch (d) {
			case WORK -> this.work;
			case PROGRESS -> this.progress;
			case ARM_ROT -> this.turn;
			case ARM_EXT -> this.ext;
			case AIM -> this.aim;
			case TRAVEL -> this.travel;
			case BOGIE_FRONT -> this.bogieFront;
			case BOGIE_BACK -> this.bogieBack;
			case ATTACK -> this.attack;
			// Of worms; one is always out.
			case RISE -> 1;
			};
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
		/** Those to look at each frame. */
		final List<Live> movers = new ArrayList<>();
		/** Those that rest, and what they hold; from the chunk's corner. */
		final Instances.Records still = new Instances.Records();
		int[] held = {};
		int holding;
		/** Surfaces of belts, all of them and those that run now. */
		int[] beltIds = {};
		PartMesh[] beltMeshes = {};
		int[] beltRecords = {};
		int belts;
		final Instances.Records running = new Instances.Records();
		final IntOpenHashSet stalls = new IntOpenHashSet();
		int[] items = {};
		int itemCount;
		SectionFrame.Robot[] robots = {};
		SectionFrame.Carriage[] carriages = {};
		final Herd.Flock flock = new Herd.Flock();
		/** Those that died here a moment ago, and the tick when the first of them is gone. */
		final List<Fallen> fallen = new ArrayList<>(0);
		long flockDue = Long.MAX_VALUE;
		/** Of each creature laid out: where it is, in the core's units, and how high, as bits. */
		int[] targets = {};
		int targeted;
		int flockVersion;
		/** In which tick it was written, and whether one of them is still seen to turn. */
		long flockTick;
		boolean flockTurns;
		final Shots.Volley volley = new Shots.Volley();
		boolean volleyStale;
		/** Of all its machines, whether they work or not. */
		final List<Plumes.Source> sources = new ArrayList<>(0);
		final WireMesh wires = new WireMesh();
		/** The room its wires hang in, if they reach further than its other things do. */
		@Nullable AABB span;
		final int[] seen = new int[Layout.KINDS];
		/** Of each tile, and what tells it from an older state of it, which can arrive after the chunk. */
		final int[] light = new int[Layout.CHUNK * Layout.CHUNK];
		long lit;
		/** Which of the game's chunks under it are on screen, and have their light. */
		final Arrival arrival = new Arrival(Scale.GAME_CHUNKS * Scale.GAME_CHUNKS);
		boolean first = true;
		/** What rests must be gone through again; the belts; the wires; the items. */
		boolean stale;
		boolean beltsStale;
		boolean wired;
		boolean itemsStale;
		/** The creatures, and those that differ from what was last laid out. */
		boolean flockStale;
		boolean flockNew;
		boolean flockRead;
		/** Has the heads of rows. */
		boolean heads;
		long looked;
		/** So far off that machines hold still. */
		boolean far;
		boolean visible;
		double distance;
		long frame;

		Chunk(int cx, int cz) {
			this.cx = cx;
			this.cz = cz;
			Arrays.fill(this.seen, -1);
		}

		boolean ready(int cell) {
			return this.arrival.built(cell);
		}

		/** Of a tile, by its place in the world; near ones outside get the edge's. */
		int light(int tileX, int tileZ) {
			int x = Math.clamp(tileX - this.cx * Layout.CHUNK, 0, Layout.CHUNK - 1);
			int z = Math.clamp(tileZ - this.cz * Layout.CHUNK, 0, Layout.CHUNK - 1);
			return this.light[z * Layout.CHUNK + x];
		}

		void close() {
			this.wires.close();
		}
	}

	/** Which of the game's chunks under a sim chunk a tile is in. */
	static int cell(int tileX, int tileZ) {
		int per = Layout.CHUNK / Scale.GAME_CHUNKS;
		return (tileZ & Layout.CHUNK - 1) / per * Scale.GAME_CHUNKS + (tileX & Layout.CHUNK - 1) / per;
	}

	private final Long2ObjectOpenHashMap<Chunk> chunks = new Long2ObjectOpenHashMap<>();
	private final Int2ObjectOpenHashMap<float[]> rolled = new Int2ObjectOpenHashMap<>();
	private final List<Chunk> drawn = new ArrayList<>();
	/** Those out of view whose wires come into it: the older of two poles has the wire, and one may look at the other. */
	private final List<Chunk> strung = new ArrayList<>();
	private ThroughputClient.@Nullable View shown;
	private @Nullable Models models;
	private long frameCount;

	private final Instances instances = new Instances();
	private final Instances.Layer still = new Instances.Layer("resting parts");
	private final Instances.Layer running = new Instances.Layer("belts");
	private final Instances.Layer moving = new Instances.Layer("moving parts");
	private final Herd herd = new Herd();
	private final CreatureSheet creatures = new CreatureSheet();
	private final Herd.Walkers walkers = new Herd.Walkers();
	/** By prototype, as far as one was seen. */
	private final Int2ObjectOpenHashMap<HerdMesh.@Nullable Kind> kinds = new Int2ObjectOpenHashMap<>();
	/** Those in many rings, which reach over chunks; the place they are counted from, and when they were laid. */
	private final Rows rows = new Rows();
	private final Herd.Flock rowed = new Herd.Flock();
	private int rowedX;
	private int rowedZ;
	private long rowedTick;
	private boolean rowsTurn;
	private boolean rowsStale;
	/** How many heads there were when rows were laid out last. */
	private int rowsLaid;
	private final Docking docking = new Docking();
	private int robotsDrawn;
	private int robotsBlack;
	private float docks = RenderConfig.DOCKS;
	private final Docking.Place place = new Docking.Place();
	private final Arcs arcs = new Arcs();
	private final Shots shots = new Shots();
	private final Plumes plumes = new Plumes();
	private Shots.@Nullable Pictures effects;
	private int shotsLaid;
	/** The tick at which no flash of a shot is left. */
	private long flashesOver = Long.MAX_VALUE;
	/** There are others, or the point they count from has moved. */
	private boolean shotsMoved;
	private Herd.@Nullable Source source;
	private boolean herdMoved;
	/** Nothing was drawn yet since the models were read. */
	private boolean cold = true;
	private float ahead;
	private final Instances.Things carried = new Instances.Things("items on belts");
	private final Instances.Things handled = new Instances.Things("items in hands");
	private final Instances.Records movers = new Instances.Records();
	private int[] hands = new int[256 * Instances.THING_STRIDE];
	private int inHands;
	private int robotsInView;
	private boolean stillChanged;
	private boolean runningChanged;
	private boolean carriedChanged;
	/** Tells one set of chunks in view, and roughly how far they are, from another. */
	private long viewed;

	private final BlockPos.MutableBlockPos lightPos = new BlockPos.MutableBlockPos();
	/** Each part's transform: three rows of four. */
	/** Numbers to a carriage in {@link #ends}. */
	private static final int E = 6;
	/** In blocks: how high the middle of couplers is, the longest and shortest gap a bar closes, how long the bar's model is and half its height. */
	private static final float COUPLER_Y = (float) Scale.blocks(21.5 / 32);
	/** A carriage tilts about its middle at the top of the rail, its front up; in degrees. */
	private static final TpModel.Anim TILT = new TpModel.Anim(false, new float[] {ModelBox.UNITS, ModelBox.UNITS * 11 / 32f, ModelBox.UNITS * 3}, new float[] {1, 0, 0},
			TpModel.Driver.PROGRESS, 1, 0, 1, false);
	private static final float LONGEST_BAR = (float) Scale.blocks(1.2);
	private static final float SHORTEST_BAR = (float) Scale.blocks(1 / 32.0);
	private static final float BAR = (float) Scale.blocks(0.5);
	private static final float BAR_HALF = (float) Scale.blocks(2.5 / 32);
	private float[] world = new float[12 * 16];
	private final int[] one = new int[Instances.STRIDE];
	/** Carriages drawn this frame: the train of each, its light, and where its couplers end, front and back. */
	private int cars;
	private int[] trains = new int[32];
	private float[] ends = new float[32 * E];
	private float handX;
	private float handY;
	private float handZ;

	private double lastTime;
	/** What the core had when the eye was placed in this frame, and when that was; null if nothing depended on it. */
	private @Nullable SimFrame early;
	private double earlier;
	private long lastTick;
	/** Where the machines of the surface shown stand. */
	private int y = Surfaces.PART_Y;
	private Vec3 camera = Vec3.ZERO;
	private @Nullable Frustum frustum;
	/** What all instances count from, with the ground's height. */
	private int anchorX;
	private int anchorZ;
	private final Matrix4f clock = new Matrix4f();
	private List<PreparedRenderType.Texture> blockTextures = List.of();
	private List<PreparedRenderType.Texture> itemTextures = List.of();
	private TextureAtlasSprite @Nullable [] icons;
	/** Corners of each item's picture, as the GPU takes them. */
	private int[] pictures = {};
	private @Nullable BakedTpModel @Nullable [] robotModels;
	/** An item that is drawn as a robot though its name does not say so: the robots of the tests' worlds have names of their own. */
	private String porter = "";

	/** Longest spent since last asked: preparing, going through chunks, writing what moves. For measurements. */
	private final long[] worst = new long[3];
	private long frameNanos;
	private double avgNanos;
	private long lastNanos;
	private int kept;
	private long builtTotal;

	private DynamicRenderer() {
	}

	/** Vertices drawn last frame of what is posed or placed anew all the time. */
	public int vertices() {
		return this.moving.vertices() + (this.carried.count() + this.handled.count()) * 4;
	}

	/** How many of {@link #vertices} were items on belts. */
	public int itemVertices() {
		return this.carried.count() * 4;
	}

	/** Vertices drawn last frame of what rests. */
	public int kept() {
		return this.kept;
	}

	/** Things ever put into the lists of what rests. */
	public long builtTotal() {
		return this.builtTotal;
	}

	/** Bytes of parts on the GPU. */
	public int libraryBytes() {
		return this.instances.bytes();
	}

	/** Milliseconds, and starts over. */
	public double[] takeWorst() {
		double[] out = {this.worst[0] / 1e6, this.worst[1] / 1e6, this.worst[2] / 1e6};
		Arrays.fill(this.worst, 0);
		return out;
	}

	/** The moment in the sim that the last frame showed, in ticks. */
	public double drawnTick() {
		return this.lastTime;
	}

	/** Render-thread time per frame, smoothed. */
	public double millis() {
		return this.avgNanos / 1e6;
	}

	private void clear() {
		this.chunks.values().forEach(Chunk::close);
		this.chunks.clear();
		this.drawn.clear();
		this.strung.clear();
		this.rolled.clear();
		this.bodies.clear();
		this.shown = null;
		this.early = null;
		this.robotModels = null;
		this.icons = null;
		this.still.close();
		this.running.close();
		this.moving.close();
		this.carried.close();
		this.handled.close();
		this.herd.clear();
		this.walkers.clear();
		this.kinds.clear();
		this.shots.clear();
		this.docking.clear();
		this.arcs.clear();
		this.plumes.clear();
		this.cold = true;
		this.effects = null;
		this.rows.clear();
		this.rowed.clear();
		this.movers.forget();
		this.instances.clear();
		this.kept = 0;
		this.viewed = 0;
	}

	/**
	 * Where a carriage near {@code cx}, {@code cz} is going to be drawn in this frame, or null. For the eye of whoever
	 * rides it, which is placed first: this frame is drawn from what is read here, or the two would shake against each other.
	 */
	public Carriage.@Nullable Place ahead(ThroughputClient.View view, int cx, int cz, int entity) {
		if (view != this.shown) {
			return null;
		}

		SimFrame frame = view.sim().frame();
		this.early = frame;
		this.earlier = view.sim().simTime();

		for (SimSection s : frame.sections()) {
			for (int i = Math.abs(s.cx() - cx) > 1 || Math.abs(s.cz() - cz) > 1 ? 0 : s.count(Layout.KIND_CARRIAGES); i-- > 0;) {
				SectionFrame.Carriage r = s.carriage(i);

				if (r.entity() == entity) {
					return Trains.place(r, view.y(), ahead(frame, this.earlier));
				}
			}
		}

		return null;
	}

	/** Never by more than two ticks: a stalled sim should look stalled. */
	private static float ahead(SimFrame frame, double time) {
		return (float) Math.clamp(time - frame.tick(), 0, 2);
	}

	/** Where a carriage was drawn last, or null if it was not. */
	public Carriage.@Nullable Place drawn(int entity) {
		for (Chunk c : this.drawn) {
			for (SectionFrame.Carriage r : c.carriages) {
				if (r.entity() == entity) {
					return Trains.place(r, this.y, this.ahead);
				}
			}
		}

		return null;
	}

	public void submit(LevelSubmitContext context) {
		ClientLevel level = Minecraft.getInstance().level;
		ThroughputClient.View view = ThroughputClient.view(level);
		Models models = Models.current();

		if (view != this.shown || models != this.models) {
			clear();
			this.shown = view;
			this.models = models;
		}

		if (view == null) {
			return;
		}

		this.y = view.y();

		// Close out the previous frame's measurement.
		this.avgNanos += (this.frameNanos - this.avgNanos) * 0.05;
		this.lastNanos = this.frameNanos;

		long start = System.nanoTime();
		Vec3 cam = context.levelState().cameraRenderState.pos;
		this.camera = cam;
		this.frustum = context.levelState().cameraRenderState.cullFrustum;
		int cx = Scale.chunk((int) Math.floor(cam.x));
		int cz = Scale.chunk((int) Math.floor(cam.z));
		SimFrame frame = this.early;
		view.sim().setView(view.surface(), cx, cz, RenderConfig.NEAR_CHUNKS, RenderConfig.ITEM_CHUNKS);
		frame = frame == null ? view.sim().frame() : frame;
		float ahead = ahead(frame, this.early == null ? view.sim().simTime() : this.earlier);
		this.early = null;
		double now = frame.tick() + ahead;
		float seconds = (float) Math.clamp((now - this.lastTime) / 60, 0, 0.25);
		this.ahead = ahead;
		this.lastTime = now;
		this.clock.m00(frame.tick() % CLOCK + ahead).m01(ahead * FX).m02(RenderConfig.ITEM_FULL).m03(RenderConfig.ITEM_DISTANCE);

		if (Math.abs(cam.x - this.anchorX) > STRAY || Math.abs(cam.z - this.anchorZ) > STRAY) {
			this.anchorX = cx * Scale.CHUNK;
			this.anchorZ = cz * Scale.CHUNK;
			this.stillChanged = this.runningChanged = this.carriedChanged = this.herdMoved = this.shotsMoved = true;
			this.plumes.moved();
			this.chunks.values().forEach(c -> c.movers.forEach(l -> l.recorded = -1));
		}

		icons(view);
		prepare(view, level, frame, cam);
		long prepared = System.nanoTime();
		this.worst[0] = Math.max(this.worst[0], prepared - start);
		build(view, level, frame.tick());
		long built = System.nanoTime();
		this.worst[1] = Math.max(this.worst[1], built - prepared);
		layers();
		herd(frame.tick(), cam);
		shots(view, frame.tick());
		plumes(level, frame.tick(), cam);
		move(view, level, frame, cam, ahead, seconds);
		this.worst[2] = Math.max(this.worst[2], System.nanoTime() - built);
		this.lastTick = frame.tick();
		this.blockTextures = Sheets.cutoutBlockItemSheet().prepare().textures();
		this.itemTextures = Sheets.cutoutItemSheet().prepare().textures();
		this.frameNanos = System.nanoTime() - start;
	}

	/** Draws smoke and the like, which one can see through, at the end of the game's own pass. */
	public void drawLoose(LevelRenderPassRenderContext context) {
		if (this.shown != null && !this.drawn.isEmpty()) {
			this.plumes.draw(context.renderPass(), this.blockTextures, RenderSystem.getModelViewMatrixCopy(),
					new Vector3f((float) (this.anchorX - this.camera.x), (float) (this.y - this.camera.y), (float) (this.anchorZ - this.camera.z)), this.clock);
		}
	}

	/** Draws all of it but for that, inside the game's own pass. */
	public void drawKept(LevelRenderPassRenderContext context) {
		if (this.shown == null || this.drawn.isEmpty() && this.strung.isEmpty() && !this.cold) {
			return;
		}

		this.cold = false;
		long start = System.nanoTime();
		Matrix4f modelView = RenderSystem.getModelViewMatrixCopy();
		Vector3f offset = new Vector3f((float) (this.anchorX - this.camera.x), (float) (this.y - this.camera.y), (float) (this.anchorZ - this.camera.z));
		this.instances.drawParts(context.renderPass(), this.blockTextures, modelView, offset, this.clock, this.still, this.running, this.moving);
		this.herd.draw(context.renderPass(), this.creatures.instead(this.blockTextures), modelView, offset, this.clock, this.ahead);
		this.shots.draw(context.renderPass(), this.blockTextures, modelView, offset, this.clock);
		this.instances.drawThings(context.renderPass(), this.itemTextures, modelView, offset, this.clock, this.carried, this.handled);
		int n = this.still.vertices() + this.running.vertices();
		WireMesh.begin(context.renderPass(), this.blockTextures);

		for (Chunk c : this.drawn) {
			if (c.wires.vertices() > 0 && (c.arrival.allBuilt() || c.arrival.spans(cell -> inView(c, cell)))) {
				n += hang(context, c, modelView, offset.y);
			}
		}

		for (Chunk c : this.strung) {
			n += hang(context, c, modelView, offset.y);
		}

		this.kept = n;
		this.frameNanos += System.nanoTime() - start;
	}

	/** Draws the wires of a chunk, and says of how many corners they are. */
	private int hang(LevelRenderPassRenderContext context, Chunk c, Matrix4f modelView, float y) {
		c.wires.draw(context.renderPass(), modelView, (float) ((double) c.cx * Scale.CHUNK - this.camera.x), y,
				(float) ((double) c.cz * Scale.CHUNK - this.camera.z));
		return c.wires.vertices();
	}

	/** Of the wires in view, how many corners are drawn; for tests. */
	public int wiresInView() {
		return this.drawn.stream().mapToInt(c -> c.wires.vertices()).sum() + this.strung.stream().mapToInt(c -> c.wires.vertices()).sum();
	}

	// ---- keeping up with the sim ----

	private void icons(ThroughputClient.View view) {
		TextureAtlasSprite[] now = ItemIcons.of(view.sim().items());

		if (now != this.icons) {
			this.icons = now;
			this.pictures = new int[now.length * 4];

			for (int i = 0; i < now.length; i++) {
				this.pictures[i * 4] = Float.floatToRawIntBits(now[i].getU0());
				this.pictures[i * 4 + 1] = Float.floatToRawIntBits(now[i].getV0());
				this.pictures[i * 4 + 2] = Float.floatToRawIntBits(now[i].getU1());
				this.pictures[i * 4 + 3] = Float.floatToRawIntBits(now[i].getV1());
			}

			this.robotModels = null;
			this.chunks.values().forEach(c -> c.stale = c.itemsStale = true);
		}

		if (this.robotModels == null) {
			this.robotModels = view.sim().items().stream().map(i -> i.name().endsWith("-robot") ? this.models.named(i.name(), 1, 1)
					: i.name().equals(this.porter) ? this.models.named("logistic-robot", 1, 1) : null).toArray(BakedTpModel[]::new);
		}
	}

	private void prepare(ThroughputClient.View view, ClientLevel level, SimFrame frame, Vec3 cam) {
		this.frameCount++;
		this.drawn.clear();
		this.strung.clear();
		long viewed = 1;

		for (SimSection s : frame.sections()) {
			long key = BlockPos.asLong(s.cx(), 0, s.cz());
			Chunk c = this.chunks.get(key);

			if (c == null) {
				c = new Chunk(s.cx(), s.cz());
				this.chunks.put(key, c);
			}

			c.frame = this.frameCount;

			if (c.section != s) {
				c.section = s;
				Arrays.fill(c.seen, -1);
			}

			SimClient.Statics statics = view.statics().peek(view.surface(), c.cx, c.cz);

			// While a chunk is read again, what was there stays on screen.
			if (statics != null && statics != c.statics || c.models != this.models && statics != null) {
				entities(c, statics, view);
			}

			int x0 = c.cx * Scale.CHUNK;
			int z0 = c.cz * Scale.CHUNK;
			double half = Scale.CHUNK / 2.0;
			double dx = Math.max(0, Math.abs(cam.x - x0 - half) - half);
			double dz = Math.max(0, Math.abs(cam.z - z0 - half) - half);
			c.distance = Math.sqrt(dx * dx + dz * dz);
			// Some way between the two, so that a step to and fro changes nothing.
			boolean far = c.distance > (c.far ? RenderConfig.SPIN_DISTANCE - 8 : RenderConfig.SPIN_DISTANCE + 8);
			c.stale |= far != c.far;
			c.far = far;
			records(c, frame.tick());
			c.visible = this.frustum.isVisible(new AABB(x0 - OVERHANG, this.y - 1, z0 - OVERHANG, x0 + Scale.CHUNK + OVERHANG, this.y + TALLEST,
					z0 + Scale.CHUNK + OVERHANG));

			if (c.visible) {
				arrived(level, c, frame.tick());
				c.visible = c.arrival.anyBuilt() || c.robots.length > 0;
			} else if (c.span != null && this.frustum.isVisible(c.span)) {
				this.strung.add(c);
			}

			if (c.visible) {
				this.drawn.add(c);
				viewed = viewed * 31 + key;
				viewed = viewed * 31 + (int) (c.distance / 16);
			}
		}

		if (viewed != this.viewed) {
			this.viewed = viewed;
			this.stillChanged = this.runningChanged = this.carriedChanged = this.herdMoved = true;
		}

		for (Iterator<Chunk> it = this.chunks.values().iterator(); it.hasNext();) {
			Chunk c = it.next();

			if (c.frame != this.frameCount) {
				c.close();
				ports(c, view, false);
				it.remove();
				this.shotsMoved |= c.volley.size() > 0;
			}
		}
	}

	/**
	 * Finds which of the game's chunks under one are on screen by now, or no longer. As long as any or its light is
	 * missing this asks every frame, whether the sim runs or not.
	 */
	private void arrived(ClientLevel level, Chunk c, long tick) {
		if (c.arrival.complete() && tick % SETTLE != (c.cx * 7 + c.cz * 3 & 15)) {
			return;
		}

		this.under.level = level;
		this.under.cx = c.cx * Scale.GAME_CHUNKS;
		this.under.cz = c.cz * Scale.GAME_CHUNKS;

		if (c.arrival.ask(this.under)) {
			relit(c);
			this.plumes.stale();
		}
	}

	/** Everything on a chunk is laid out again, for the light there or what of it is known has changed. */
	private void relit(Chunk c) {
		c.stale = c.beltsStale = c.itemsStale = c.flockStale = true;
		// The rings of a row may lie here while its head is elsewhere.
		this.rowsStale |= c.heads || this.rowsLaid > 0;
	}

	/** Which of the game's chunks under a sim chunk are on screen, as {@link #cell} counts them, one bit each. */
	int built(int cx, int cz) {
		Chunk c = this.chunks.get(BlockPos.asLong(cx, 0, cz));
		return c == null ? 0 : c.arrival.cells();
	}

	/** Whether the piece of land is in view that has to be built for a cell. */
	private boolean inView(Chunk c, int cell) {
		int x = c.cx * Scale.CHUNK + cell % Scale.GAME_CHUNKS * 16;
		int z = c.cz * Scale.CHUNK + cell / Scale.GAME_CHUNKS * 16;
		return this.frustum.isVisible(new AABB(x, this.y & -16, z, x + 16, (this.y & -16) + 16, z + 16));
	}

	/** The game's chunks under the sim chunk asked about. */
	private final class Under implements Arrival.Game {
		@Nullable ClientLevel level;
		int cx;
		int cz;

		private int x(int cell) {
			return this.cx + cell % Scale.GAME_CHUNKS;
		}

		private int z(int cell) {
			return this.cz + cell / Scale.GAME_CHUNKS;
		}

		@Override
		public boolean there(int cell) {
			// The level itself says yes to any.
			return this.level.getChunkSource().hasChunk(x(cell), z(cell));
		}

		@Override
		public boolean built(int cell) {
			return Minecraft.getInstance().levelRenderer.isSectionCompiledAndVisible(
					DynamicRenderer.this.lightPos.set(x(cell) * 16 + 8, DynamicRenderer.this.y, z(cell) * 16 + 8), 0);
		}

		@Override
		public boolean lit(int cell) {
			return this.level.getLightEngine().lightOnInColumn(SectionPos.getZeroNode(x(cell), z(cell)));
		}
	}

	private final Under under = new Under();


	private void entities(Chunk c, SimClient.Statics statics, ThroughputClient.View view) {
		Int2ObjectOpenHashMap<Live> before = c.live.clone();
		c.live.clear();
		c.movers.clear();
		c.sources.clear();
		this.plumes.stale();
		ports(c, view, false);
		c.statics = statics;
		ports(c, view, true);
		c.models = this.models;
		c.belts = 0;

		for (ChunkData.Entity e : statics.entities()) {
			Protos.EntityProto p = view.sim().entity(e.proto());

			// Each belongs to the chunk of its north-west tile, as in the core's frames.
			if (p == null || p.entityClass() == Layout.CLASS_STOCK || e.minX(p) >> 5 != c.cx || e.minZ(p) >> 5 != c.cz) {
				continue;
			}

			BakedTpModel m = this.models.get(p);

			if (!m.groups().isEmpty()) {
				Live old = before.get(e.id());
				Live l;
				// One that was turned or replaced starts from what it is now.
				// Its other parts are in the chunk's mesh, on its tiles.
				c.live.put(e.id(), l = new Live(p.entityClass() == Layout.CLASS_INERT ? e.snapped(p) : e, m, p.entityClass(), cell(e.minX(p), e.minZ(p)),
						old != null && old.model == m && old.entity.dir() == e.dir() && old.entity.shape() == e.shape() ? old : null));
				gives(c, l, this.models.gifts(p.name()));
			}

			if (!m.running().isEmpty()) {
				belt(c, e, m);
			}
		}

		// Entities may have come, gone or turned: start over.
		c.wired = false;
		c.span = Wires.span(statics.wires(), c.cx, c.cz, OVERHANG, this.y, this.y + TALLEST);
		c.seen[Layout.KIND_ARMS] = c.seen[Layout.KIND_ANIMS] = c.seen[Layout.KIND_SIGNALS] = -1;
		c.stale = c.beltsStale = true;
	}

	/** Remembers where it gives something off. */
	private void gives(Chunk c, Live l, Plumes.Gift @Nullable [] gifts) {
		if (gifts == null) {
			return;
		}

		ChunkData.Entity e = l.entity;
		root(l.model, e.x() * (double) FX - c.cx * Scale.CHUNK, 0, e.z() * (double) FX - c.cz * Scale.CHUNK, l.model.turns(e.dir()));
		float[] w = this.world;
		l.gives = new Plumes.Source[gifts.length];

		for (int i = 0; i < gifts.length; i++) {
			Plumes.Gift g = gifts[i];
			float x = g.x() * Scale.BLOCKS_PER_TILE;
			float z = g.z() * Scale.BLOCKS_PER_TILE;
			l.gives[i] = new Plumes.Source(g, w[0] * x + w[2] * z + w[3], g.y(), w[8] * x + w[10] * z + w[11], e.x() >> 8, e.z() >> 8, l.cell);
			l.gives[i].set(l.strength);
			c.sources.add(l.gives[i]);
		}
	}

	/** Remembers where the surfaces of a belt lie. */
	private void belt(Chunk c, ChunkData.Entity e, BakedTpModel m) {
		root(m, e.x() * (double) FX - c.cx * Scale.CHUNK, 0, e.z() * (double) FX - c.cz * Scale.CHUNK, m.turns(e.dir()));
		int shape = m.shape(e);

		for (BakedTpModel.Group g : m.running()) {
			if (g.shows(shape)) {
				if (c.belts == c.beltIds.length) {
					int more = Math.max(64, c.belts * 2);
					c.beltIds = Arrays.copyOf(c.beltIds, more);
					c.beltMeshes = Arrays.copyOf(c.beltMeshes, more);
					c.beltRecords = Arrays.copyOf(c.beltRecords, more * P);
				}

				write(0, c.beltRecords, c.belts * P, 0, -1);
				c.beltIds[c.belts] = e.id();
				c.beltMeshes[c.belts++] = g.mesh();
			}
		}
	}

	private static boolean changed(Chunk c, int kind) {
		int v = c.section.version(kind);

		if (c.seen[kind] == v) {
			return false;
		}

		c.seen[kind] = v;
		return true;
	}

	/** Something about a thing changed: it is looked at again until it has rested for a while. */
	private void touch(Chunk c, Live l, long tick) {
		if (l.kept) {
			for (int i = 0; i < l.placed; i += 2) {
				c.still.blot(l.places[i], l.places[i + 1]);
			}

			if (l.heldAt >= 0) {
				// No size, so nothing to see.
				c.held[l.heldAt + 3] = 0;
				this.carriedChanged = true;
			}

			l.kept = false;
			c.movers.add(l);
			this.stillChanged = true;
		}

		l.since = tick;
		l.recorded = -1;
	}

	private void records(Chunk c, long tick) {
		SimSection s = c.section;

		if (changed(c, Layout.KIND_ARMS)) {
			for (int i = 0, n = s.count(Layout.KIND_ARMS); i < n; i++) {
				Live l = c.live.get(s.armEntity(i));

				if (l != null) {
					int item = s.armItem(i);
					l.waits = s.armState(i) == Layout.ARM_AT_PICKUP || s.armState(i) == Layout.ARM_AT_DROP;
					boolean same = l.arm && l.item == item && l.value == s.armRot(i) && l.extValue == s.armExt(i) * TILE;
					boolean moved = l.moves;
					l.arm = true;
					l.item = item;
					l.reach(tick, s.armExt(i) * TILE);
					l.feed(tick, s.armRot(i), 0xFFFF);
					l.moves = !l.waits || !same;

					if (l.moves || moved) {
						touch(c, l, tick);
					}
				}
			}
		}

		if (changed(c, Layout.KIND_ANIMS)) {
			for (int i = 0, n = s.count(Layout.KIND_ANIMS); i < n; i++) {
				Live l = c.live.get(s.animEntity(i));

				if (l != null) {
					machine(c, l, s.animState(i) != 0, s.animProgress(i), s.animPower(i), tick);
				}
			}
		}

		if (changed(c, Layout.KIND_SIGNALS)) {
			for (int i = 0, n = s.count(Layout.KIND_SIGNALS); i < n; i++) {
				Live l = c.live.get(s.signalEntity(i));

				if (l != null) {
					int shape = lamp(s.signalState(i));

					if (shape != l.shape) {
						l.shape = shape;
						touch(c, l, tick);
					}
				}
			}
		}

		if (changed(c, Layout.KIND_STALLS)) {
			c.stalls.clear();

			for (int i = 0, n = s.count(Layout.KIND_STALLS); i < n; i++) {
				c.stalls.add(s.stallEntity(i));
			}

			c.beltsStale = true;
		}

		if (changed(c, Layout.KIND_CARRIAGES) || s.count(Layout.KIND_CARRIAGES) != c.carriages.length) {
			c.carriages = new SectionFrame.Carriage[s.count(Layout.KIND_CARRIAGES)];

			for (int i = 0; i < c.carriages.length; i++) {
				SectionFrame.Carriage r = c.carriages[i] = s.carriage(i);

				if (tick != this.lastTick && r.speed() != 0) {
					this.rolled.computeIfAbsent(r.entity(), k -> new float[1])[0] += r.speed() * TILE * Math.clamp(tick - this.lastTick, 0, 8);
				}
			}
		}

		if (changed(c, Layout.KIND_ROBOTS) || s.count(Layout.KIND_ROBOTS) != c.robots.length) {
			c.robots = new SectionFrame.Robot[s.count(Layout.KIND_ROBOTS)];
			Arrays.setAll(c.robots, s::robot);
		}

		c.itemsStale |= changed(c, Layout.KIND_ITEMS);
		int version = this.source == null ? s.version(Layout.KIND_CREATURES) : this.source.version(c.cx, c.cz);

		if (!c.flockRead || version != c.flockVersion) {
			c.flockRead = true;
			c.flockVersion = version;
			c.flockStale = true;
			boolean had = c.heads;
			c.heads = heads(c);
			this.rowsStale |= had || c.heads;
		}

		if (changed(c, Layout.KIND_SHOTS) | changed(c, Layout.KIND_BEAMS)) {
			c.volleyStale = true;
			this.shotsMoved = true;
		}
	}

	private void machine(Chunk c, Live l, boolean works, int progress, int power, long tick) {
		boolean first = l.tick < 0;
		boolean same = !first && l.value == progress;
		boolean turned = first || works != l.works || (power == 0) != (l.power == 0);
		boolean moved = l.moves;
		l.feed(tick, progress, 0xFF);

		if (l.gives != null) {
			// What makes steam or current tells how much of it by its progress.
			int strength = Plumes.strength(l.strength, works, l.entityClass == Layout.CLASS_BOILER || l.entityClass == Layout.CLASS_GENERATOR ? progress : power);

			if (strength != l.strength) {
				l.strength = strength;

				for (Plumes.Source s : l.gives) {
					if (first) {
						s.set(strength);
					} else {
						s.turn(strength, tick);
					}
				}

				// Others wait until the camera has come nearer: then all are gone through anyway.
				if (c.distance < Plumes.COUNTED) {
					this.plumes.stale();
				}
			}
		}

		l.works = works;
		l.power = power;

		if (l.entityClass == Layout.CLASS_GATE) {
			l.moves = l.progress != (works ? 1 : 0);
		} else if (l.aims) {
			l.moves = !same || l.strikes && !works && l.attack > 0;
			l.spins = works;
		} else {
			l.spins = works && l.cycles;
			turned |= !same && l.cycles && !works;
		}

		if (turned || l.moves || moved) {
			touch(c, l, tick);
		}

		if (!l.spins && !l.moves) {
			settle(l);
		}
	}

	/** The pose of a machine that does not move on by itself. */
	private static void settle(Live l) {
		if (l.aims) {
			l.aim = l.value / 256f - l.entity.dir() / 16f;
			l.work = l.works ? l.work : 0;
		} else if (l.entityClass != Layout.CLASS_GATE) {
			l.progress = l.value / 255f;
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

	// ---- what rests ----

	private static boolean under(Chunk c, Live l) {
		return l.moves || l.spins && !c.far;
	}

	private void build(ThroughputClient.View view, ClientLevel level, long tick) {
		int left = BUILDS;
		this.drawn.sort(Comparator.comparingDouble(c -> c.distance));

		for (int k = 0; k < this.drawn.size(); k++) {
			Chunk c = this.drawn.get(k);

			if (c.statics == null) {
				continue;
			}

			boolean look = c.first || tick - c.looked >= SETTLE;
			int came = c.arrival.fresh();

			if (came != 0) {
				// Read at once and not at the next look: until then its things would stand there black.
				light(level, c, came);
				relit(c);
				c.wired = false;
			}

			if (look) {
				c.looked = tick;
				long lit = lightSum(level, c);

				if (c.first || lit != c.lit) {
					c.lit = lit;
					light(level, c, -1);
					relit(c);
					c.wired = false;
				}

				if (!c.stale) {
					int rested = 0;

					for (int i = 0; i < c.movers.size(); i++) {
						Live l = c.movers.get(i);
						rested += !under(c, l) && tick - l.since >= SETTLE ? 1 : 0;
					}

					c.stale = rested > FEW;
				}
			}

			if (c.stale && left > 0) {
				rest(c, tick);
				left--;
			}

			if (!c.wired && left > 0) {
				wires(c, view);
				left--;
			}

			if (c.beltsStale) {
				belts(c);
			}

			if (c.itemsStale && c.distance < RenderConfig.ITEM_DISTANCE) {
				items(c);
			}
		}

		for (Chunk c : this.strung) {
			if (!c.wired && c.statics != null && left > 0) {
				if (c.first) {
					light(level, c, -1);
				}

				wires(c, view);
				left--;
			}
		}
	}

	/** Tells one state of a chunk's light from another, by a sample every four tiles. */
	private long lightSum(ClientLevel level, Chunk c) {
		long sum = 1;

		for (int z = 2; z < Layout.CHUNK; z += 4) {
			for (int x = 2; x < Layout.CHUNK; x += 4) {
				sum = sum * 31 + lightAt(level, c.cx * Layout.CHUNK + x, c.cz * Layout.CHUNK + z);
			}
		}

		return sum;
	}

	/** Reads the light of the tiles in some of the game's chunks under one, a bit for each. */
	private void light(ClientLevel level, Chunk c, int cells) {
		for (int i = 0; i < c.light.length; i++) {
			int x = i % Layout.CHUNK;
			int z = i / Layout.CHUNK;

			if ((cells >> cell(x, z) & 1) != 0) {
				c.light[i] = lightAt(level, c.cx * Layout.CHUNK + x, c.cz * Layout.CHUNK + z);
			}
		}
	}

	/** For tests: how many tiles on screen have another light than the one things there are drawn with. */
	public int misread(ClientLevel level) {
		int n = 0;

		for (Chunk c : this.drawn) {
			for (int i = 0; i < c.light.length; i++) {
				int x = c.cx * Layout.CHUNK + i % Layout.CHUNK;
				int z = c.cz * Layout.CHUNK + i / Layout.CHUNK;
				n += c.ready(cell(x, z)) && c.light[i] != lightAt(level, x, z) ? 1 : 0;
			}
		}

		return n;
	}

	private int lightAt(ClientLevel level, int tileX, int tileZ) {
		return LightCoordsUtil.getLightCoords(level, this.lightPos.set(Scale.block(tileX), this.y, Scale.block(tileZ)));
	}

	/** Sorts a chunk's things into those that rest and those to look at each frame. */
	private void rest(Chunk c, long tick) {
		c.still.clear();
		c.movers.clear();
		c.holding = 0;

		for (Live l : c.live.values()) {
			l.kept = false;
			l.heldAt = -1;
			l.recorded = -1;
			l.light = c.light(l.entity.x() >> 8, l.entity.z() >> 8);

			if (!c.ready(l.cell)) {
				// Stands on nothing yet; the chunk is gone through again when it does.
				continue;
			}

			if (under(c, l) || !c.first && tick - l.since < SETTLE) {
				c.movers.add(l);
				continue;
			}

			if (l.arm) {
				l.ext = l.extValue;
				l.turn = (l.value - l.entity.dir() * 4096) / 65536f;
			}

			pose(l.model, l, l.entity.x() * (double) FX - c.cx * Scale.CHUNK, 0, l.entity.z() * (double) FX - c.cz * Scale.CHUNK, l.model.turns(l.entity.dir()));
			record(l);
			l.kept = true;
			l.placed = l.recorded * 2;

			if (l.places.length < l.placed) {
				l.places = new int[l.groups.size() * 2];
			}

			for (int i = 0; i < l.recorded; i++) {
				int slot = c.still.slot(l.meshes[i]);
				l.places[i * 2] = slot;
				l.places[i * 2 + 1] = c.still.add(slot, l.record, i * P);
			}

			if (l.item < this.icons.length && hand(l)) {
				if (c.held.length < (c.holding + 1) * T) {
					c.held = Arrays.copyOf(c.held, Math.max(16 * T, c.held.length * 2));
				}

				l.heldAt = c.holding++ * T;
				thing(c.held, l.heldAt, this.handX, this.handY, this.handZ, l.item, 0, 0, l.light);
			}

			this.builtTotal++;
		}

		c.first = false;
		c.stale = false;
		this.stillChanged = this.carriedChanged = true;
	}

	private void wires(Chunk c, ThroughputClient.View view) {
		Vec3 origin = new Vec3(c.cx * Scale.CHUNK, Surfaces.PART_Y, c.cz * Scale.CHUNK);
		WireMesh.Builder b = new WireMesh.Builder();
		c.wired = true;

		for (ChunkData.Wire w : c.statics.wires()) {
			// The far end's chunk may still be being read: look again next time.
			if (w.own() && Wires.draw(b.out, w, view, this.models, origin, c.light(w.ax() >> 8, w.az() >> 8)) < 0) {
				c.wired = false;
			}
		}

		c.wires.set(b);
	}

	private void belts(Chunk c) {
		c.running.clear();

		for (int i = 0; i < c.belts; i++) {
			int at = i * P;
			// From the corner of the chunk, so the tile is easily had.
			int x = c.cx * Layout.CHUNK + Scale.tile((int) Float.intBitsToFloat(c.beltRecords[at + 3]));
			int z = c.cz * Layout.CHUNK + Scale.tile((int) Float.intBitsToFloat(c.beltRecords[at + 11]));

			if (!c.stalls.contains(c.beltIds[i]) && c.ready(cell(x, z))) {
				c.beltRecords[at + 12] = c.light(x, z);
				c.running.add(c.running.slot(c.beltMeshes[i]), c.beltRecords, at);
			}
		}

		c.beltsStale = false;
		this.runningChanged = true;
	}

	private void items(Chunk c) {
		SimSection s = c.section;
		int n = s.count(Layout.KIND_ITEMS);
		int x0 = c.cx * Layout.CHUNK * Layout.FX;
		int z0 = c.cz * Layout.CHUNK * Layout.FX;
		int k = 0;

		if (c.items.length < n * T) {
			c.items = new int[(n + n / 4 + 16) * T];
		}

		for (int i = 0; i < n; i++) {
			int x = s.itemX(i);
			int z = s.itemZ(i);
			int id = s.itemId(i);

			if (id < this.icons.length && (c.arrival.allBuilt() || c.ready(cell(x >> 8, z >> 8)))) {
				thing(c.items, k++ * T, (x - x0) * FX, DECK, (z - z0) * FX, id, s.itemVx(i), s.itemVz(i), c.light(x >> 8, z >> 8));
			}
		}

		c.itemCount = k;
		c.itemsStale = false;
		this.carriedChanged = true;
	}

	/** One item, lying flat. Speeds are in the core's units to a tick. */
	private void thing(int[] to, int at, float x, float y, float z, int item, int vx, int vz, int light) {
		to[at] = Float.floatToRawIntBits(x);
		to[at + 1] = Float.floatToRawIntBits(y);
		to[at + 2] = Float.floatToRawIntBits(z);
		to[at + 3] = Float.floatToRawIntBits(ITEM_HALF);
		System.arraycopy(this.pictures, item * 4, to, at + 4, 4);
		to[at + 8] = vx & 0xFFFF | vz << 16;
		to[at + 9] = light;
	}

	/** Puts the lists of the chunks in view together, those in which something changed. */
	private void layers() {
		this.instances.ready();
		this.shots.ready();

		if (this.stillChanged) {
			this.stillChanged = false;
			this.still.begin();

			for (Chunk c : this.drawn) {
				this.still.add(c.still, c.cx * Scale.CHUNK - this.anchorX, 0, c.cz * Scale.CHUNK - this.anchorZ, least(c));
			}

			this.still.finish(this.instances);
		}

		if (this.runningChanged) {
			this.runningChanged = false;
			this.running.begin();

			for (Chunk c : this.drawn) {
				if (c.distance < RenderConfig.BELT_DISTANCE) {
					this.running.add(c.running, c.cx * Scale.CHUNK - this.anchorX, 0, c.cz * Scale.CHUNK - this.anchorZ, 0);
				}
			}

			this.running.finish(this.instances);
		}

		if (this.carriedChanged) {
			this.carriedChanged = false;
			int most = 0;

			for (Chunk c : this.drawn) {
				most += c.itemCount + c.holding;
			}

			this.carried.begin(most);

			for (Chunk c : this.drawn) {
				if (c.distance < RenderConfig.ITEM_DISTANCE) {
					float x = c.cx * Scale.CHUNK - this.anchorX;
					float z = c.cz * Scale.CHUNK - this.anchorZ;
					this.carried.add(c.items, c.itemCount, x, 0, z);
					this.carried.add(c.held, c.holding, x, 0, z);
				}
			}

			this.carried.finish();
		}
	}

	/** Creatures: written anew where the core has news of them, and laid out again if anything is. */
	private void herd(long tick, Vec3 cam) {
		this.herd.begin();
		double up = cam.y - Surfaces.PART_Y;

		for (int k = 0; k < this.drawn.size(); k++) {
			Chunk c = this.drawn.get(k);

			if (c.flockStale || c.flockTurns && tick != c.flockTick || tick >= c.flockDue) {
				boolean none = c.flock.empty();
				flock(c, tick);
				c.flockTick = tick;
				c.flockStale = false;
				c.flockNew = !none || !c.flock.empty();
			}

			if (c.flock.empty() && !c.flockNew) {
				continue;
			}

			double x = c.cx * (double) Scale.CHUNK;
			double z = c.cz * (double) Scale.CHUNK;
			double dx = Math.max(cam.x - x, x + Scale.CHUNK - cam.x);
			double dz = Math.max(cam.z - z, z + Scale.CHUNK - cam.z);
			this.herd.add(c.flock, (float) (x - this.anchorX), (float) (z - this.anchorZ), Math.sqrt(c.distance * c.distance + up * up),
					Math.sqrt(dx * dx + dz * dz + up * up), c.flockNew);
			c.flockNew = false;
		}

		rows(tick);

		if (this.cold) {
			// One of each, too small to see: what is made at its first use is made as the world comes into view, not in the first fight.
			Herd.Flock all = new Herd.Flock();

			for (HerdMesh.Kind k : this.models.herds()) {
				all.add(k, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, -1);
			}

			this.herd.add(all, 0, 0, 0, Double.MAX_VALUE, true);
		}

		this.herd.finish(this.herdMoved);
		this.herdMoved = this.cold;
		this.walkers.sweep(tick, this.herd.count());
	}

	private void flock(Chunk c, long tick) {
		c.flock.clear();
		c.targeted = 0;
		c.flockTurns = false;
		List<SectionFrame.Creature> made = this.source == null ? null : this.source.in(c.cx, c.cz);
		int n = made == null ? c.section.count(Layout.KIND_CREATURES) : made.size();
		c.flockDue = Long.MAX_VALUE;

		if (n == 0 && c.fallen.isEmpty() || this.models == null) {
			return;
		}

		for (int i = c.fallen.size() - 1; i >= 0; i--) {
			Fallen f = c.fallen.get(i);

			if (tick >= f.from + Herd.FALL || tick < f.from) {
				c.fallen.remove(i);
				continue;
			}

			c.flockDue = Math.min(c.flockDue, f.from + Herd.FALL);
			target(c, f.x, f.z, f.facing, f.kind);
			c.flock.fall(f.kind, (float) (f.x * (double) FX - c.cx * Scale.CHUNK), (float) (f.z * (double) FX - c.cz * Scale.CHUNK), f.facing, f.strides,
					Math.floorMod(f.from, CLOCK), (f.body & 1) == 0, c.light(f.x >> 8, f.z >> 8));
		}

		for (int i = 0; i < n; i++) {
			SectionFrame.Creature r = made == null ? c.section.creature(i) : made.get(i);
			HerdMesh.Kind kind = kind(r.proto());

			if (kind != null && kind.ring == null && !fell(c, r) && c.ready(cell(r.x() >> 8, r.z() >> 8))) {
				target(c, r.x(), r.z(), (r.facing() & 0xFFFF) / 65536f, kind);
				c.flockTurns |= creature(c.flock, kind, r, tick, c.cx * Scale.CHUNK, c.cz * Scale.CHUNK, c.light(r.x() >> 8, r.z() >> 8));
			}
		}
	}

	private static void target(Chunk c, int x, int z, float facing, HerdMesh.Kind kind) {
		int n = c.targeted++ * TARGET;

		if (n == c.targets.length) {
			c.targets = Arrays.copyOf(c.targets, Math.max(8 * TARGET, n * 2));
		}

		c.targets[n] = x;
		c.targets[n + 1] = z;
		c.targets[n + 2] = Float.floatToRawIntBits(kind.top);
		c.targets[n + 3] = Float.floatToRawIntBits(kind.backX(facing));
		c.targets[n + 4] = Float.floatToRawIntBits(kind.backZ(facing));
	}

	/**
	 * Where to hit at a place, into {@link #aimed}: how far from it the body of the creature is that is there, and how high near its top, as
	 * there may be a wall before it. All 0 if none is.
	 */
	private void aim(int x, int z) {
		Chunk c = this.chunks.get(BlockPos.asLong(x >> 13, 0, z >> 13));
		long least = AIMED * AIMED;
		Arrays.fill(this.aimed, 0);

		for (int i = 0, n = c == null ? 0 : c.targeted * TARGET; i < n; i += TARGET) {
			long dx = c.targets[i] - x;
			long dz = c.targets[i + 1] - z;

			if (dx * dx + dz * dz < least) {
				least = dx * dx + dz * dz;
				this.aimed[0] = Float.intBitsToFloat(c.targets[i + 3]);
				this.aimed[1] = Float.intBitsToFloat(c.targets[i + 2]) * AIM;
				this.aimed[2] = Float.intBitsToFloat(c.targets[i + 4]);
			}
		}
	}

	/** The core said so before it said what is left. */
	private static boolean fell(Chunk c, SectionFrame.Creature r) {
		for (int i = 0; i < c.fallen.size(); i++) {
			Fallen f = c.fallen.get(i);

			if (f.body == r.body() && f.life == r.life()) {
				return true;
			}
		}

		return false;
	}

	/** How far one may have gone since it was aimed at, in the core's units, and how high it is hit, as a part of its height. */
	private static final long AIMED = 2 * Layout.FX;
	private static final float AIM = 0.85f;
	/** Where the side of a thing is hit, as a part of the way from its middle to the edge of its footprint. */
	private static final float SIDE = 0.8f;
	/** Ints to a creature that may be hit. */
	private static final int TARGET = 5;
	private final float[] aimed = new float[3];

	/** One that died in the tick {@code from}, as it was seen last. */
	private record Fallen(HerdMesh.Kind kind, int body, int life, int x, int z, float facing, float strides, long from) {
	}

	/** How large its end is, to its height in blocks: 1 is two blocks wide. */
	private static final float DEATH = 0.6f;

	/** A creature died: it goes down where it stood. */
	public void died(SimEvent.CreatureDied e) {
		Chunk c = this.shown == null || this.shown.surface() != e.surface() ? null : this.chunks.get(BlockPos.asLong(e.x() >> 13, 0, e.z() >> 13));
		HerdMesh.Kind kind = c == null ? null : kind(e.proto());

		if (kind == null || kind.ring != null || !c.ready(cell(e.x() >> 8, e.z() >> 8))) {
			return;
		}

		// Nobody lays out a chunk that is not on screen, however many die in it.
		c.fallen.removeIf(f -> this.lastTick >= f.from + Herd.FALL);
		int w = this.walkers.find(e.body(), e.life());
		float facing = w < 0 ? (e.facing() & 0xFFFF) / 65536f : this.walkers.facing(w);
		c.fallen.add(new Fallen(kind, e.body(), e.life(), e.x(), e.z(), facing, w < 0 ? 0 : this.walkers.strides(w), this.lastTick));
		c.flockStale = true;
		c.volley.death(effects(), DEATH * kind.top, (float) (e.x() * (double) FX - c.cx * Scale.CHUNK) + kind.backX(facing),
				(float) (e.z() * (double) FX - c.cz * Scale.CHUNK) + kind.backZ(facing), this.lastTick, c.light(e.x() >> 8, e.z() >> 8));
		this.shotsMoved = true;
	}

	private Shots.Pictures effects() {
		if (this.effects == null) {
			this.effects = Shots.Pictures.of(this.models);
		}

		return this.effects;
	}

	private HerdMesh.@Nullable Kind kind(int proto) {
		HerdMesh.Kind kind = this.kinds.get(proto);

		if (kind == null && !this.kinds.containsKey(proto) && this.shown != null) {
			Protos.EntityProto p = this.shown.sim().entity(proto);
			this.kinds.put(proto, kind = p == null ? null : this.models.herd(p.name()));
		}

		return kind;
	}

	/** Adds one, counted from a place in blocks; true while it is still seen to turn. */
	private boolean creature(Herd.Flock to, HerdMesh.Kind kind, SectionFrame.Creature r, long tick, int fromX, int fromZ, int light) {
		float arm = kind.back / Scale.BLOCKS_PER_TILE;
		int w = this.walkers.seen(r.body(), r.life(), tick, r.x(), r.z(), r.facing(), kind.strides, arm);
		float turning = this.walkers.turning(w);
		to.add(kind, (float) (r.x() * (double) FX - fromX), 0, (float) (r.z() * (double) FX - fromZ), kind.size, this.walkers.facing(w), turning, this.walkers.strides(w),
				((float) Math.hypot(r.vx(), r.vz()) * TILE + Herd.Walkers.round(turning, arm)) * kind.strides, r.pause() == 0 ? 0 : Herd.begins(r, tick, kind.muzzle != null), r.pause(), r.vx(), r.vz(), light, -1);
		return turning != 0;
	}

	/** Whether any in a chunk goes ahead of a row. */
	private boolean heads(Chunk c) {
		List<SectionFrame.Creature> made = this.source == null ? null : this.source.in(c.cx, c.cz);

		for (int i = 0, n = made == null ? c.section.count(Layout.KIND_CREATURES) : made.size(); i < n; i++) {
			HerdMesh.Kind kind = kind(made == null ? c.section.creatureProto(i) : made.get(i).proto());

			if (kind != null && kind.ring != null) {
				return true;
			}
		}

		return false;
	}

	/** Lays out creatures of many rings, wherever in view their heads are, on screen or beside it. */
	private void rows(long tick) {
		boolean again = this.rowsStale || this.rowsTurn && tick != this.rowedTick;

		if (again) {
			this.rowsStale = false;
			this.rowsTurn = false;
			this.rowedTick = tick;
			this.rowedX = this.anchorX;
			this.rowedZ = this.anchorZ;
			this.rowed.clear();
			int n = 0;

			for (Chunk c : this.chunks.values()) {
				if (!c.heads) {
					continue;
				}

				List<SectionFrame.Creature> made = this.source == null ? null : this.source.in(c.cx, c.cz);

				for (int i = 0, m = made == null ? c.section.count(Layout.KIND_CREATURES) : made.size(); i < m; i++) {
					SectionFrame.Creature r = made == null ? c.section.creature(i) : made.get(i);
					HerdMesh.Kind kind = kind(r.proto());

					if (kind == null || kind.ring == null) {
						continue;
					}

					// One below 0 is only there to be looked at, without the rest of its row.
					boolean row = r.life() >= 0;
					n += row ? 1 : 0;

					// Until the light there is known it would be black.
					if (c.ready(cell(r.x() >> 8, r.z() >> 8))) {
						this.rowsTurn |= creature(this.rowed, kind, r, tick, this.rowedX, this.rowedZ, c.light(r.x() >> 8, r.z() >> 8));
					}

					if (row) {
						this.rows.add(this.rows.follow(r, kind, tick), r, kind, this.rowedX / (double) Scale.BLOCKS_PER_TILE, this.rowedZ / (double) Scale.BLOCKS_PER_TILE, this::lightAt,
								this.rowed);
					}
				}
			}

			this.rows.sweep(tick, n);
			this.rowsLaid = n;
		}

		// They may be both near and far: both meshes are laid out, and the GPU shows one.
		this.herd.add(this.rowed, this.rowedX - this.anchorX, this.rowedZ - this.anchorZ, 0, Double.MAX_VALUE, again);
	}

	private int lightAt(int tileX, int tileZ) {
		Chunk c = this.chunks.get(BlockPos.asLong(tileX >> 5, 0, tileZ >> 5));
		return c == null || !c.ready(cell(tileX, tileZ)) ? -1 : c.light(tileX, tileZ);
	}

	// ---- what flies ----

	/** The GPU flies them, so this has work to do only when there are new ones. */
	private void shots(ThroughputClient.View view, long tick) {
		if (!this.shotsMoved && !this.cold && tick < this.flashesOver) {
			return;
		}

		this.shotsMoved = false;
		this.flashesOver = Long.MAX_VALUE;
		int n = 0;

		// Of all chunks, for a shot may cross the picture that comes from beside it.
		for (Chunk c : this.chunks.values()) {
			if (c.volleyStale) {
				c.volleyStale = false;
				volley(view, c, tick);
			} else if (c.volley.marked > 0) {
				c.volley.sweep(tick);
			}

			if (c.volley.marked > 0) {
				long over = c.volley.over();
				this.flashesOver = this.flashesOver == Long.MAX_VALUE ? over : Math.max(this.flashesOver, over);
			}

			n += c.volley.size();
		}

		n += this.arcs.volley.count;
		this.shotsLaid = n;

		if (n == 0 && this.shots.count() == 0 && !this.cold) {
			return;
		}

		this.shots.begin(n + 1);

		if (this.cold) {
			// One that is long over, for the same reason as one of each creature.
			Shots.Volley over = new Shots.Volley();
			over.begin(1, tick);
			over.end(tick);
			over.add(effects(), Layout.LOOK_RAY, 0, 0, 0, 1, 1, 0, tick - 1000, 1, 0);
			this.shots.add(over, 0, 0);
			this.shotsMoved = true;
		}

		for (Chunk c : this.chunks.values()) {
			if (c.volley.size() > 0) {
				this.shots.add(c.volley, (float) (c.cx * (double) Scale.CHUNK - this.anchorX), (float) (c.cz * (double) Scale.CHUNK - this.anchorZ));
			}
		}

		if (this.arcs.volley.count > 0) {
			this.shots.add(this.arcs.volley, (float) (this.arcs.x - this.anchorX), (float) (this.arcs.z - this.anchorZ));
		}

		this.shots.finish();
	}

	/** The GPU moves these too, so this has work to do only when a machine starts or stops, or the camera has gone some way. */
	private void plumes(ClientLevel level, long tick, Vec3 cam) {
		this.plumes.ready();
		this.plumes.look(level, this.y);

		if (!this.plumes.due(cam.x, cam.y - this.y, cam.z, tick)) {
			return;
		}

		for (Chunk c : this.chunks.values()) {
			for (int i = 0; i < c.sources.size() && c.distance < Plumes.COUNTED; i++) {
				Plumes.Source s = c.sources.get(i);

				if (s.gives(tick) && c.ready(s.cell)) {
					this.plumes.offer(s, c.cx * (double) Scale.CHUNK, c.cz * (double) Scale.CHUNK, c.light(s.tileX, s.tileZ));
				}
			}
		}

		this.plumes.finish(level, this.y, this.anchorX, this.anchorZ, tick, this.models);
	}

	/** Sources of smoke and the like in the last picture, how often their list was written so far, and how many microseconds that took at most since this was last asked. */
	public int[] plumeCounts() {
		return new int[] {this.plumes.count(), this.plumes.written(), (int) (this.plumes.took() / 1000)};
	}

	/** How much of the view great plumes would cover without a limit, as {@code Plumes} counts it. */
	public float plumeCover() {
		return this.plumes.cover();
	}

	/** Whether a machine smokes, steams, throws up dust or sparks when it works. */
	public boolean givesOff(String name) {
		return this.models.gifts(name) != null;
	}

	/** How often what they give off is drawn over itself. For measurements. */
	public void repeatPlumes(int times) {
		this.plumes.repeat(times);
	}

	/** For measuring: without it robots fly on as if roboports had no opening and no coils. */
	public void dock(boolean on) {
		this.docks = on ? RenderConfig.DOCKS : 0;
	}

	private void volley(ThroughputClient.View view, Chunk c, long tick) {
		SimSection s = c.section;
		int flying = s.count(Layout.KIND_SHOTS);
		int hits = s.count(Layout.KIND_BEAMS);
		Protos protos = view.sim().protos();
		c.volley.begin(protos == null ? 0 : flying + hits, tick);

		for (int i = 0; protos != null && i < flying; i++) {
			SectionFrame.Shot r = s.shot(i);
			shoot(view, c, protos.looks.get(r.spec()), r.fromX(), r.fromZ(), r.toX(), r.toZ(), tick + (r.depart() - (int) tick), Math.max(1, r.arrive() - r.depart()));
		}

		for (int i = 0; protos != null && i < hits; i++) {
			SectionFrame.Beam r = s.beam(i);
			shoot(view, c, protos.looks.get(r.spec()), r.fromX(), r.fromZ(), r.toX(), r.toZ(), tick + (r.tick() - (int) tick), 0);
		}

		c.volley.end(tick);
	}

	/** One shot, from the muzzle of whatever stands where it comes from, or from a creature. */
	private void shoot(ThroughputClient.View view, Chunk c, int look, int fromX, int fromZ, int toX, int toZ, long leaves, int ticks) {
		if (look == Layout.LOOK_NONE) {
			return;
		}

		ChunkData.Entity e = view.statics().peekAt(view.surface(), fromX >> 8, fromZ >> 8);
		Protos.EntityProto p = e == null ? null : view.sim().entity(e.proto());
		float x = (float) (fromX * (double) FX - c.cx * Scale.CHUNK);
		float z = (float) (fromZ * (double) FX - c.cz * Scale.CHUNK);
		float ahead = SPIT_AHEAD;
		float up = SPIT_HEIGHT;

		if (p != null && p.entityClass() == Layout.CLASS_TURRET) {
			BakedTpModel m = this.models.get(p);
			TpModel.Muzzle muzzle = m.muzzle();
			double turn = m.turns(e.dir()) * 2 * Math.PI;
			float sin = (float) Math.sin(turn);
			float cos = (float) Math.cos(turn);
			x += (muzzle.east() * cos - muzzle.south() * sin) * BakedTpModel.BLOCK;
			z += (muzzle.east() * sin + muzzle.south() * cos) * BakedTpModel.BLOCK;
			ahead = muzzle.ahead() * BakedTpModel.BLOCK;
			up = muzzle.up() * BakedTpModel.BLOCK;
		}

		aim(toX, toZ);
		float dx = (float) (toX * (double) FX - c.cx * Scale.CHUNK) + this.aimed[0] - x;
		float dz = (float) (toZ * (double) FX - c.cz * Scale.CHUNK) + this.aimed[2] - z;
		float part = Math.min(0.8f, ahead / Math.max(0.01f, (float) Math.hypot(dx, dz)));
		float whole = 1;
		ChunkData.Entity at = this.aimed[1] > 0 ? null : view.statics().peekAt(view.surface(), toX >> 8, toZ >> 8);
		Protos.EntityProto struck = at == null ? null : view.sim().entity(at.proto());

		if (struck != null) {
			// What is as large as a nest is hit on the near side, not in its middle.
			float w = (at.dir() & 4) == 0 ? struck.w() : struck.h();
			float h = (at.dir() & 4) == 0 ? struck.h() : struck.w();
			float half = Scale.BLOCKS_PER_TILE * SIDE / 2f;
			whole = Math.max(part, 1 - Math.min(half * w / Math.max(0.01f, Math.abs(dx)), half * h / Math.max(0.01f, Math.abs(dz))));
		}

		c.volley.add(effects(), look, x + dx * part, up, z + dz * part, x + dx * whole, z + dz * whole, this.aimed[1], leaves, ticks, c.light(fromX >> 8, fromZ >> 8));
	}

	/** What the last whole frame cost the processor here, in ms. */
	public double lastMillis() {
		return this.lastNanos / 1e6;
	}

	/** Shots laid out for the last frame. */
	public int shotCount() {
		return this.shotsLaid;
	}

	/** Who tells of creatures from now on, or null for the frame. */
	public void creatures(Herd.@Nullable Source from) {
		this.source = from;
		this.chunks.values().forEach(c -> c.flockRead = false);
	}

	/** Robots drawn last frame, those among them that are home and still sink, the arcs to those that charge, and those on which no light falls. */
	public int[] robotCounts() {
		return new int[] {this.robotsDrawn, this.docking.sinking(), this.arcs.volley.count, this.robotsBlack};
	}

	/** For tests: has an item of this name drawn as a robot. */
	public void drawsAsRobot(String item) {
		this.porter = item;
		this.robotModels = null;
	}

	/** Robots that wait at a roboport's door in the core, and how many of them are seen to go in. */
	public int[] robotsAtDoors() {
		return this.docking.atDoors();
	}

	/** Creatures drawn last frame. */
	public int herdCount() {
		return this.herd.count();
	}

	/** Vertices the GPU went through for them. */
	public int herdVertices() {
		return this.herd.vertices();
	}

	/** The smallest radius of a part that is still to be made out in a chunk. */
	private static float least(Chunk c) {
		return (float) c.distance * RenderConfig.SMALLEST;
	}

	// ---- what moves ----

	private void move(ThroughputClient.View view, ClientLevel level, SimFrame frame, Vec3 cam, float ahead, float seconds) {
		this.movers.clear();
		this.inHands = 0;
		this.plumes.begin();
		this.robotsInView = 0;

		for (int k = 0; k < this.drawn.size(); k++) {
			this.robotsInView += this.drawn.get(k).robots.length;
		}

		this.robotsDrawn = 0;
		this.robotsBlack = 0;
		this.docking.begin(frame.tick(), ahead);
		this.arcs.begin();

		for (int k = 0; k < this.drawn.size(); k++) {
			Chunk c = this.drawn.get(k);
			float least = least(c);

			for (int i = 0; i < c.movers.size(); i++) {
				Live l = c.movers.get(i);

				if (!this.frustum.isVisible(l.bounds)) {
					continue;
				}

				if (under(c, l)) {
					advance(l, ahead, seconds);
					l.recorded = -1;
				}

				if (l.recorded < 0) {
					pose(l.model, l, l.entity.x() * (double) FX - this.anchorX, 0, l.entity.z() * (double) FX - this.anchorZ, l.model.turns(l.entity.dir()));
					record(l);
					l.heldAt = l.item < this.icons.length && hand(l) ? 0 : -1;

					if (l.heldAt == 0) {
						if (l.places.length < T) {
							l.places = new int[Math.max(T, l.groups.size() * 2)];
						}

						// Nothing keeps its places while it moves.
						thing(l.places, 0, this.handX, this.handY, this.handZ, l.item, 0, 0, l.light);
					}
				}

				for (int j = 0; j < l.recorded; j++) {
					PartMesh m = l.meshes[j];

					if (m.radius >= least) {
						this.movers.add(this.movers.slot(m), l.record, j * P);
					}
				}

				if (l.heldAt == 0) {
					handle(l.places, 0);
				}
			}

			for (SectionFrame.Robot r : c.robots) {
				robot(level, c, r, frame, cam, ahead);
			}

			for (SectionFrame.Carriage r : c.carriages) {
				carriage(view, c, r, ahead);
			}
		}

		sinking(frame, ahead);
		this.shotsMoved |= this.arcs.end(effects(), frame.tick());
		drawbars();
		this.plumes.driven();
		this.moving.begin();
		this.moving.add(this.movers, 0, 0, 0, 0);
		this.moving.finish(this.instances);
		this.handled.begin(this.inHands);
		this.handled.add(this.hands, this.inHands, 0, 0, 0);
		this.handled.finish();
	}

	private void handle(int[] from, int at) {
		if (this.hands.length < (this.inHands + 1) * T) {
			this.hands = Arrays.copyOf(this.hands, this.hands.length * 2);
		}

		System.arraycopy(from, at, this.hands, this.inHands++ * T, T);
	}

	private static void advance(Live l, float ahead, float seconds) {
		if (l.arm) {
			// One that rests must not creep on with the speed it came in at.
			float on = l.waits ? 0 : ahead;
			l.ext = l.extValue + l.extDelta * on;
			l.turn = (l.value + l.delta * on - l.entity.dir() * 4096) / 65536f;
			return;
		}

		if (l.entityClass == Layout.CLASS_GATE) {
			float to = l.works ? 1 : 0;
			l.progress = l.progress < to ? Math.min(to, l.progress + seconds * GATE_SPEED) : Math.max(to, l.progress - seconds * GATE_SPEED);
			l.moves = l.progress != to;
			return;
		}

		if (l.aims) {
			l.aim = (l.value + l.delta * ahead) / 256f - l.entity.dir() / 16f;

			if (l.strikes) {
				l.attack = l.works ? Math.min(STRUCK, l.attack + seconds * STRIKE_SPEED) : Math.max(0, l.attack - seconds * STRIKE_SPEED);
				l.moves &= l.works || l.attack > 0 || l.delta != 0;
			}
		} else {
			l.progress = Math.clamp((l.value + l.delta * ahead) / 255f, 0, 1);
		}

		if (l.works) {
			l.work += seconds * l.power / 255;
		} else if (l.aims) {
			l.work = 0;
		}
	}

	/** The middles of the roboports in a chunk. */
	private void ports(Chunk c, ThroughputClient.View view, boolean there) {
		if (c.statics == null) {
			return;
		}

		for (ChunkData.Entity e : c.statics.entities()) {
			Protos.EntityProto p = view.sim().entity(e.proto());

			if (p != null && p.entityClass() == Layout.CLASS_ROBOPORT) {
				this.docking.port(e.x() + 128 >> 8, e.z() + 128 >> 8, there);
			}
		}
	}

	/** Robots that are home already, and still sink into their roboport. */
	private void sinking(SimFrame frame, float ahead) {
		for (int i = 0; i < this.docking.sinking(); i++) {
			int item = this.docking.sinks(i, ahead, this.place);
			BakedTpModel m = item < 0 || item >= this.robotModels.length ? null : this.robotModels[item];

			if (m != null) {
				Live l = body(m);
				l.shape = FLYING;
				l.work = (frame.tick() % CLOCK + i * 7 + ahead) / 60f;
				l.progress = 0;
				l.light = dimmed(this.docking.light(i), this.place.dim);
				pose(m, l, this.place.x - this.anchorX, this.place.y, this.place.z - this.anchorZ, this.place.heading);
				show(l);
				this.robotsDrawn++;
			}
		}
	}

	private static int dimmed(int light, float by) {
		return Math.round((light & 0xFFFF) * by) | Math.round((light >>> 16) * by) << 16;
	}

	/**
	 * The light on what flies. Under it may be a hill or a roof, and in there, at the height the machines stand on, it is dark: then
	 * that at the height it flies at counts. Over open ground it is the same, and the world is not asked.
	 */
	private int lightAloft(ClientLevel level, Chunk c, int tileX, int tileZ) {
		int light = c.light(tileX, tileZ);

		if (LightCoordsUtil.sky(light) == 15) {
			return light;
		}

		return LightCoordsUtil.max(light, LightCoordsUtil.getLightCoords(level, this.lightPos.set(Scale.block(tileX), this.y + ROBOT_HEIGHT, Scale.block(tileZ))));
	}

	private void robot(ClientLevel level, Chunk c, SectionFrame.Robot r, SimFrame frame, Vec3 cam, float ahead) {
		double x = (r.x() + r.vx() * ahead) * (double) FX;
		double z = (r.z() + r.vz() * ahead) * (double) FX;
		double d2 = cam.distanceToSqr(x, this.y + ROBOT_HEIGHT, z);

		if (!RenderConfig.robotShown(r.id(), d2, this.robotsInView) || r.item() >= this.robotModels.length) {
			return;
		}

		BakedTpModel m = this.robotModels[r.item()];

		if (m == null || !c.arrival.there(cell(r.x() >> 8, r.z() >> 8))) {
			return;
		}

		boolean loaded = r.cargo() < this.icons.length;
		boolean heads = r.toX() != r.x() || r.toZ() != r.z();
		float heading = heads ? (float) (Math.atan2(r.toX() - r.x(), r.z() - r.toZ()) / (2 * Math.PI)) : (r.id() & 7) / 8f;
		Live l = body(m);
		l.shape = d2 < RenderConfig.SPIN_DISTANCE * RenderConfig.SPIN_DISTANCE ? FLYING : FAR_OFF;
		l.work = ((frame.tick() + r.id() * 7) % CLOCK + ahead) / 60f;
		l.progress = loaded ? 1 : 0;
		l.light = lightAloft(level, c, r.x() >> 8, r.z() >> 8);
		this.robotsBlack += l.light == 0 ? 1 : 0;
		double y;

		if (d2 < this.docks * this.docks) {
			Docking.Place at = this.place;
			this.docking.place(r, x, z, ahead, l.light, at);
			x = at.x;
			y = at.y;
			z = at.z;
			heading = at.heading;
			l.light = dimmed(l.light, at.dim);

			if (at.charges) {
				this.arcs.charges(r.id(), x, y, z);
			}
		} else {
			// A slow bob, each in its own time.
			y = Docking.height(r.state(), Math.hypot(r.toX() - r.x(), r.toZ() - r.z()) * FX) + Math.sin((frame.tick() + ahead + r.id() * 13) / 20) * Scale.blocks(0.06);
		}

		pose(m, l, x - this.anchorX, y, z - this.anchorZ, heading);
		show(l);
		this.robotsDrawn++;

		if (loaded) {
			TpModel.Hand h = m.model.hand();
			float[] w = this.world;
			this.handY = h == null ? (float) y - 0.05f : (float) y + h.pos()[1] * BakedTpModel.BLOCK;
			thing(this.one, 0, (float) (x - this.anchorX), this.handY, (float) (z - this.anchorZ), r.cargo(), 0, 0, l.light);
			handle(this.one, 0);
		}
	}

	private void carriage(ThroughputClient.View view, Chunk c, SectionFrame.Carriage r, float ahead) {
		Protos.EntityProto p = view.sim().entity(r.proto());

		if (p == null || !c.ready(cell(r.x() >> 8, r.z() >> 8))) {
			return;
		}

		double turn = r.orientation() / 65536.0;
		double tilt = r.tilt() / 65536.0;
		double step = r.speed() * ahead * TILE;
		double level = Scale.blocks(step * Math.cos(tilt * 2 * Math.PI));
		double x = r.x() * (double) FX + Math.sin(turn * 2 * Math.PI) * level;
		double y = Scale.blocks(TrackPath.RAISED * r.height() / 255.0 + step * Math.sin(tilt * 2 * Math.PI));
		double z = r.z() * (double) FX - Math.cos(turn * 2 * Math.PI) * level;
		BakedTpModel m = this.models.get(p);
		Live l = body(m);
		float[] rolled = this.rolled.get(r.entity());
		l.travel = (rolled == null ? 0 : rolled[0]) + (float) step;
		l.bogieFront = r.front() / 65536f;
		l.bogieBack = r.back() / 65536f;
		l.light = c.light(r.x() >> 8, r.z() >> 8);
		pose(m, l, x - this.anchorX, y, z - this.anchorZ, (float) turn, (float) tilt);
		show(l);
		AltIcons.INSTANCE.carriage(r.entity(), x, this.y + y, z);
		smoke(c, r, l, m, this.models.gifts(p.name()));

		float[] reach = m.model.couplers();

		if (reach == null) {
			return;
		}

		if (this.trains.length < (this.cars + 1) * 2) {
			this.trains = Arrays.copyOf(this.trains, this.trains.length * 2);
			this.ends = Arrays.copyOf(this.ends, this.ends.length * 2);
		}

		int root = m.model.parts().size() * 12;
		float side = m.model.w() * ModelBox.UNITS / 2f * BakedTpModel.BLOCK;
		this.trains[this.cars * 2] = r.train();
		this.trains[this.cars * 2 + 1] = l.light;

		for (int i = 0; i < E; i++) {
			int row = root + i % 3 * 4;
			this.ends[this.cars * E + i] = this.world[row] * side + this.world[row + 1] * COUPLER_Y + this.world[row + 2] * reach[i / 3] * BakedTpModel.BLOCK + this.world[row + 3];
		}

		this.cars++;
	}

	/** What an engine leaves behind while it goes; it has just been posed. */
	private void smoke(Chunk c, SectionFrame.Carriage r, Live l, BakedTpModel m, Plumes.Gift @Nullable [] gifts) {
		if (gifts == null || r.speed() == 0 || c.distance >= Plumes.DRIVEN) {
			return;
		}

		double way = Math.signum(r.speed());
		double turn = r.orientation() / 65536.0 * 2 * Math.PI;
		int root = m.model.parts().size() * 12;
		float[] w = this.world;

		for (Plumes.Gift g : gifts) {
			float x = g.x() * Scale.BLOCKS_PER_TILE;
			float y = g.y();
			float z = g.z() * Scale.BLOCKS_PER_TILE;
			this.plumes.drive(g, w[root] * x + w[root + 1] * y + w[root + 2] * z + w[root + 3], w[root + 4] * x + w[root + 5] * y + w[root + 6] * z + w[root + 7],
					w[root + 8] * x + w[root + 9] * y + w[root + 10] * z + w[root + 11], (float) (way * Math.sin(turn)), (float) (-way * Math.cos(turn)),
					way * Scale.blocks(l.travel), l.light, this.models);
		}
	}

	/** Bars between couplers of a train that face each other and do not meet. */
	private void drawbars() {
		BakedTpModel bar = this.cars < 2 ? null : this.models.named("kit-drawbar", 1, 1);

		for (int a = 0; bar != null && a < this.cars; a++) {
			for (int b = a + 1; b < this.cars; b++) {
				if (this.trains[a * 2] == this.trains[b * 2]) {
					drawbar(bar, a, b);
				}
			}
		}

		this.cars = 0;
	}

	private void drawbar(BakedTpModel bar, int a, int b) {
		float[] e = this.ends;
		int from = 0;
		int to = 0;
		float least = LONGEST_BAR * LONGEST_BAR;

		for (int i = a * E; i < (a + 1) * E; i += 3) {
			for (int j = b * E; j < (b + 1) * E; j += 3) {
				float x = e[j] - e[i];
				float y = e[j + 1] - e[i + 1];
				float z = e[j + 2] - e[i + 2];
				float d = x * x + y * y + z * z;

				if (d < least) {
					least = d;
					from = i;
					to = j;
				}
			}
		}

		if (from == to) {
			return;
		}

		int other = from % E == 0 ? from + 3 : from - 3;
		float x = e[to] - e[from];
		float y = e[to + 1] - e[from + 1];
		float z = e[to + 2] - e[from + 2];
		float flat = (float) Math.sqrt(x * x + z * z);

		// Heads that lie in one another point the wrong way.
		if (flat < SHORTEST_BAR || x * (e[from] - e[other]) + z * (e[from + 2] - e[other + 2]) < 0) {
			return;
		}

		float[] w = this.world;
		float size = ModelBox.UNITS * BakedTpModel.BLOCK / 2;
		w[0] = z / flat;
		w[1] = 0;
		w[2] = x / BAR;
		w[4] = 0;
		w[5] = 1;
		w[6] = y / BAR;
		w[8] = -x / flat;
		w[9] = 0;
		w[10] = z / BAR;
		w[3] = e[from] - w[0] * size;
		w[7] = e[from + 1] - BAR_HALF;
		w[11] = e[from + 2] - w[8] * size;
		List<BakedTpModel.Group> all = bar.whole();

		for (int i = 0; i < all.size(); i++) {
			write(0, this.one, 0, this.trains[a * 2 + 1], -1);
			this.movers.add(this.movers.slot(all.get(i).mesh()), this.one, 0);
		}
	}

	private static final ChunkData.Entity NOWHERE = new ChunkData.Entity(-1, 0, 0, 0, 0, 0, 0);
	private final Map<BakedTpModel, Live> bodies = new IdentityHashMap<>();

	/** A pose to fill in, for things that are not entities of a chunk. */
	private Live body(BakedTpModel m) {
		Live l = this.bodies.get(m);

		if (l == null) {
			l = new Live(NOWHERE, m, Layout.CLASS_STOCK, 0, null);
			l.works = true;
			l.shape = 0;
			this.bodies.put(m, l);
		}

		return l;
	}

	/** Draws all of a thing as {@link #pose} left it. */
	private void show(Live l) {
		List<BakedTpModel.Group> all = l.model.whole();

		for (int i = 0; i < all.size(); i++) {
			BakedTpModel.Group g = all.get(i);

			if (g.shows(l.shape)) {
				write(g.part(), this.one, 0, l.light, -1);
				this.movers.add(this.movers.slot(g.mesh()), this.one, 0);
			}
		}
	}

	/** Writes down each part to be seen of a thing as {@link #pose} left it. */
	private void record(Live l) {
		if (l.record.length < l.groups.size() * P) {
			l.record = new int[l.groups.size() * P];
			l.meshes = new PartMesh[l.groups.size()];
		}

		int n = 0;

		for (int i = 0; i < l.groups.size(); i++) {
			BakedTpModel.Group g = l.groups.get(i);
			float b = g.shows(l.shape) ? l.bright(g) : 0;

			if (b > 0) {
				int k = Math.round(b * 255);
				write(g.part(), l.record, n * P, l.light, k | k << 8 | k << 16 | (l.works ? 0xFF000000 : 0));
				l.meshes[n++] = g.mesh();
			}
		}

		l.recorded = n;
	}

	/** One instance: a part's transform, its light, its brightness. */
	private void write(int part, int[] to, int at, int light, int tint) {
		for (int i = 0; i < 12; i++) {
			to[at + i] = Float.floatToRawIntBits(this.world[part * 12 + i]);
		}

		to[at + 12] = light;
		to[at + 13] = tint;
	}

	/** How a thing looks at this moment: each part's transform, 12 numbers to a part, for the thing standing at nought. */
	record Look(BakedTpModel model, int shape, boolean works, boolean powered, float[] parts) {
	}

	/** As it is seen in the world, or at rest if it is not in view. */
	Look look(ChunkData.Entity e, BakedTpModel model) {
		Live l = null;

		for (Chunk c : this.chunks.values()) {
			l = l == null ? c.live.get(e.id()) : l;
		}

		if (l == null || l.model != model) {
			l = new Live(e, model, Layout.CLASS_INERT, 0, null);
			l.works = true;
		}

		pose(model, l, 0, 0, 0, model.turns(e.dir()));
		return new Look(model, l.shape, l.works, l.power != 0, Arrays.copyOf(this.world, model.model.parts().size() * 12));
	}

	/** Finds where an arm holds its item; false if it has no hand. */
	private boolean hand(Live l) {
		TpModel.Hand h = l.model.model.hand();

		if (h == null || !l.arm) {
			return false;
		}

		float x = h.pos()[0] * BakedTpModel.BLOCK;
		float y = h.pos()[1] * BakedTpModel.BLOCK;
		float z = h.pos()[2] * BakedTpModel.BLOCK;
		float[] w = this.world;
		int o = h.part() * 12;
		this.handX = w[o] * x + w[o + 1] * y + w[o + 2] * z + w[o + 3];
		this.handY = w[o + 4] * x + w[o + 5] * y + w[o + 6] * z + w[o + 7];
		this.handZ = w[o + 8] * x + w[o + 9] * y + w[o + 10] * z + w[o + 11];
		return true;
	}

	/** The first transform of a model standing at a point, turned clockwise. */
	private void root(BakedTpModel model, double x, double y, double z, float turns) {
		// Quarter turns come out exact, so that still faces lie in the planes they should.
		double angle = turns * 2 * Math.PI;
		boolean quarter = turns * 4 == Math.rint(turns * 4);
		float cos = quarter ? Math.round(Math.cos(angle)) : (float) Math.cos(angle);
		float sin = quarter ? Math.round(Math.sin(angle)) : (float) Math.sin(angle);
		float mx = (float) Scale.blocks(model.model.w() / 2.0);
		float mz = (float) Scale.blocks(model.model.h() / 2.0);
		float[] w = this.world;
		w[0] = cos;
		w[1] = 0;
		w[2] = -sin;
		w[3] = (float) (x - cos * mx + sin * mz);
		w[4] = 0;
		w[5] = 1;
		w[6] = 0;
		w[7] = (float) y;
		w[8] = sin;
		w[9] = 0;
		w[10] = cos;
		w[11] = (float) (z - sin * mx - cos * mz);
	}

	/** Fills {@link #world} with each part's transform for a model standing at a point, turned clockwise. */
	private void pose(BakedTpModel model, Live l, double x, double y, double z, float turns) {
		pose(model, l, x, y, z, turns, 0);
	}

	/** The same for a carriage whose front points up by {@code tilt}, in turns. */
	private void pose(BakedTpModel model, Live l, double x, double y, double z, float turns, float tilt) {
		List<TpModel.Part> parts = model.model.parts();
		int n = parts.size();

		if (this.world.length < (n + 1) * 12) {
			this.world = new float[(n + 1) * 24];
		}

		// Kept behind the parts, for those that hang on none.
		root(model, x, y, z, turns);

		if (tilt != 0) {
			TILT.apply(this.world, 0, 0, tilt * 360, BakedTpModel.BLOCK);
		}

		System.arraycopy(this.world, 0, this.world, n * 12, 12);

		for (int i = 0; i < n; i++) {
			TpModel.Part p = parts.get(i);
			int from = (p.parent() >= 0 ? p.parent() : n) * 12;
			TpModel.Anim a = p.anim();

			if (a == null) {
				System.arraycopy(this.world, from, this.world, i * 12, 12);
			} else {
				a.apply(this.world, from, i * 12, a.value(l.driver(a.driver())), BakedTpModel.BLOCK);
			}
		}
	}
}
