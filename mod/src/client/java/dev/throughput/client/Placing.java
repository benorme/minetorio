package dev.throughput.client;

import dev.throughput.Throughput;
import dev.throughput.bar.Rows;
import dev.throughput.client.render.Hologram;
import dev.throughput.nat.ChunkData;
import dev.throughput.nat.Layout;
import dev.throughput.nat.Over;
import dev.throughput.nat.Protos;
import dev.throughput.sim.Action;
import dev.throughput.sim.Exchange;
import dev.throughput.sim.PlacePayload;
import dev.throughput.sim.SimHost;
import dev.throughput.world.Bodies;
import dev.throughput.world.Gallery;
import dev.throughput.world.Obstacles;
import dev.throughput.world.Planet;
import dev.throughput.world.Reach;
import dev.throughput.world.Scale;
import dev.throughput.world.Shore;
import dev.throughput.world.Surfaces;
import dev.throughput.world.TrackEnds;
import dev.throughput.world.TrackGrid;
import dev.throughput.world.TrackPath;
import dev.throughput.world.TrackPlan;
import dev.throughput.world.Volume;
import it.unimi.dsi.fastutil.longs.LongOpenHashSet;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Iterator;
import java.util.List;
import java.util.Objects;
import net.fabricmc.fabric.api.client.rendering.v1.level.LevelSubmitContext;
import net.fabricmc.fabric.api.client.networking.v1.ClientPlayNetworking;
import net.minecraft.ChatFormatting;
import net.minecraft.client.Minecraft;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.network.chat.Component;
import net.minecraft.tags.BlockTags;
import net.minecraft.world.InteractionHand;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.level.BlockGetter;
import net.minecraft.world.level.ClipContext;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.phys.AABB;
import net.minecraft.world.phys.BlockHitResult;
import net.minecraft.world.phys.HitResult;
import net.minecraft.world.phys.Vec3;
import net.minecraft.world.phys.shapes.Shapes;
import net.minecraft.world.phys.shapes.VoxelShape;
import org.jspecify.annotations.Nullable;

/**
 * Building by hand. {@link #ghost} is where the item in hand would go, and the outline shows
 * just that: where it is clear a click builds, and where there is none the click is the
 * game's, which opens the menu of what is pointed at. The button held on lays one piece after
 * the other and never opens anything. After a single click a line of belts is offered its
 * next piece; of all else nothing more is built until the crosshair has left what the click built,
 * or a second click in the same place would build a second one before one's nose.
 *
 * <p>The server builds, some ticks later. Until then what was asked for counts as standing, so
 * that nothing is asked for twice. Client thread.
 */
public final class Placing {
	/** Ticks after which what has not been built is taken to have been refused. */
	private static final int PATIENCE = 40;

	/**
	 * Where an item would be built. Centre in 1/256 tile; {@code y} is the lowest block. {@code over}: it takes the place of what stands
	 * there, or, if that is the same, only turns it.
	 */
	public record Ghost(int proto, int quality, int x, int y, int z, int dir, int w, int d, int height, boolean clear, boolean over) {
		Ghost(int proto, int quality, int x, int y, int z, int dir, int w, int d, int height, boolean clear) {
			this(proto, quality, x, y, z, dir, w, d, height, clear, false);
		}

		ChunkData.Entity entity() {
			return new ChunkData.Entity(-1, this.proto, this.x, this.z, this.dir, this.quality, 0);
		}

		int minX() {
			return Math.floorDiv(this.x - this.w * 128, 256);
		}

		int minZ() {
			return Math.floorDiv(this.z - this.d * 128, 256);
		}

		boolean covers(int tx, int tz) {
			return tx >= minX() && tx < minX() + this.w && tz >= minZ() && tz < minZ() + this.d;
		}

		boolean meets(Ghost o) {
			return this.y == o.y && minX() < o.minX() + o.w && o.minX() < minX() + this.w && minZ() < o.minZ() + o.d && o.minZ() < minZ() + this.d;
		}
	}

	/** An item that builds something. */
	private record Held(ItemStack stack, Protos protos, int proto, Protos.EntityProto p, int quality) {
		/** What goes on in a line: belts. */
		boolean line() {
			return this.p.is(Layout.PF_BELT);
		}

		/** Straight track, of which more is laid after the first piece, in a way of its own: see {@link Laying}. */
		boolean track() {
			return this.p.entityClass() == Layout.CLASS_TRACK && this.p.variant() == Layout.RAIL_STRAIGHT && !this.p.is(Layout.PF_HIGH);
		}

		boolean stock() {
			return this.p.entityClass() == Layout.CLASS_STOCK;
		}
	}

	/** A place pointed at: its tile, the point itself in tiles, and the height a machine would stand on there. */
	private record Pointed(int tx, int tz, double x, double z, Direction face, int y, boolean machine, boolean opens) {
	}

	/** Asked for, and not there yet. */
	private static final class Asked {
		final Ghost ghost;
		final AABB box;
		final int since;
		/** The way it is to be turned once it is there, or -1. */
		int turn = -1;

		Asked(Ghost ghost, Protos.EntityProto p, int since) {
			this.ghost = ghost;
			this.since = since;
			int x = Scale.block(ghost.minX());
			int z = Scale.block(ghost.minZ());
			this.box = new AABB(x, ghost.y, z, x + Scale.block(ghost.w), ghost.y + Volume.of(p).top(), z + Scale.block(ghost.d));
		}
	}

	private static final List<Asked> asked = new ArrayList<>();
	/** {@link #carried} when the first of {@link #asked} was asked for, less what has been since. */
	private static int left;
	/** What the button held lays, or null. */
	private static @Nullable Stroke stroke;
	/** Turns given to the item in hand before placing it. */
	private static int turned;
	/** The machine in hand if it was turned by hand since the last of it was placed, or -1. It then stays as it was turned. */
	private static int byHand = -1;
	/** The way the pieces of {@link #stroke} face. */
	private static int strokeDir;
	/** The slot of the bar {@link #stroke} is laid from. */
	private static int from;
	/** The slot in which something else has taken the place of what the button still held was laying, or -1. */
	private static int spent = -1;
	/** Whether {@link #stroke} has gone on from its first piece. */
	private static boolean goesOn;
	/** The last piece of what is being laid, by one click after the other or by a held button, and the way it went on. */
	private static @Nullable Ghost last;
	private static int stepX;
	private static int stepZ;
	/** Tiles of these pieces, and those pointed at when they were laid. */
	private static final LongOpenHashSet run = new LongOpenHashSet();
	private static @Nullable Level level;

	/** For what the ghost below was found. The game looks anew at what is pointed at for every picture. */
	private static @Nullable HitResult seenHit;
	private static @Nullable ItemStack seenStack;
	private static int seenTick;
	private static boolean seen;
	private static @Nullable Ghost ghost;
	/** While track is being laid: there is something in hand that builds, and what it is {@link Laying} knows. */
	private static final Ghost LAYING = new Ghost(-1, 0, 0, 0, 0, 0, 1, 1, 1, false);

	private Placing() {
	}

	private static long key(int tx, int tz) {
		return (long) tx << 32 | tz & 0xFFFFFFFFL;
	}

	/** Null too while something lies over it ({@link Interaction#covered}). */
	private static @Nullable Held held(Minecraft mc, ItemStack stack) {
		String name = Interaction.covered() ? null : Exchange.name(stack);
		SimClient sim = name == null || mc.level == null || mc.level.dimension() == Gallery.DIMENSION || mc.player.isSpectator() ? null : ThroughputClient.any();
		Protos protos = sim == null ? null : sim.protos();
		Protos.ItemProto item = protos == null ? null : protos.item(protos.itemId(name));
		Protos.EntityProto p = item == null ? null : protos.entity(item.places());
		return p == null ? null : new Held(stack, protos, item.places(), p, Math.max(0, protos.qualityId(stack.get(Throughput.SIM_QUALITY))));
	}

	/** What is in the main hand, if it is something that can be built. */
	static Protos.@Nullable EntityProto inHand(Minecraft mc) {
		Held held = mc.player == null ? null : held(mc, mc.player.getMainHandItem());
		return held == null ? null : held.p;
	}

	// ---- how much of it is to be seen ----

	/**
	 * What is in hand stands before one's eyes, and is as high as the sky if it is large. So its shape is to be seen while one looks for
	 * a place, fainter while one walks if it is large, and not at all while one runs, with only the ground it would take, or digs.
	 */
	private static final float WALKING = 0.4f;
	/** Ticks after the last blow before it comes back: digging on, one lets go of the button for a moment now and then. */
	private static final int DUG = 12;
	/** How much it goes and comes back in a tick. */
	private static final float GOES = 0.34f;
	private static final float COMES = 0.12f;
	private static float presence = 1;
	private static int dug = -DUG;

	static float presence() {
		return stroke != null ? 1 : presence;
	}

	/** Whether the player is digging or taking something away, and has nothing in mind to build. */
	static boolean digs() {
		return presence() <= 0 && Minecraft.getInstance().player.tickCount - dug < DUG;
	}

	private static void fade(Minecraft mc) {
		int now = mc.player.tickCount;
		dug = mc.options.keyAttack.isDown() && mc.gui.screen() == null ? now : Math.min(dug, now);
		Ghost g = presence > 0 ? ghost : null;
		boolean large = g != null && Math.min(g.w, g.d) >= LARGE;
		boolean walks = Math.hypot(mc.player.getX() - mc.player.xo, mc.player.getZ() - mc.player.zo) > 0.05;
		float to = now - dug < DUG || mc.player.isSprinting() ? 0 : walks && large ? WALKING : 1;
		presence = to < presence ? Math.max(to, presence - GOES) : Math.min(to, presence + COMES);
	}

	// ---- where ----

	/** What a click would build now, or null when it would build nothing. */
	public static @Nullable Ghost ghost(Minecraft mc) {
		if (mc.player == null || mc.level == null || !(mc.hitResult instanceof BlockHitResult)) {
			return null;
		}

		ItemStack stack = mc.player.getMainHandItem();

		if (!seen || seenHit != mc.hitResult || seenStack != stack || seenTick != mc.player.tickCount) {
			seen = true;
			seenHit = mc.hitResult;
			seenStack = stack;
			seenTick = mc.player.tickCount;
			Held held = held(mc, stack);
			ghost = held == null ? null : find(mc, held);
		}

		return ghost;
	}

	/**
	 * Whether a click on a machine that holds something opens it, with another machine in hand too, as with a chest of the game's; to
	 * build against it one crouches then. If not, one builds against it, and opens it with anything else in hand. The owner is asked.
	 */
	private static final boolean MACHINES_OPEN = false;

	/** What goes against machines all the time: arms, belts, pipes and poles, but no chest. */
	private static boolean joins(Protos.EntityProto p) {
		return p.is(Layout.PF_BELT) || p.w() == 1 && p.h() == 1 && p.entityClass() != Layout.CLASS_CHEST;
	}

	/** Whether what is pointed at has something in it one would open it for. */
	private static boolean holds(Minecraft mc, Pointed at) {
		ThroughputClient.View view = ThroughputClient.view(mc.level, at.y);
		ChunkData.Entity e = view == null ? null : view.statics().peekAt(view.surface(), at.tx, at.tz);
		Protos.EntityProto p = e == null ? null : view.sim().entity(e.proto());
		return p != null && (p.entityClass() == Layout.CLASS_CHEST || !joins(p) && p.entityClass() != Layout.CLASS_POLE && p.entityClass() != Layout.CLASS_TRACK
				&& p.entityClass() != Layout.CLASS_INERT);
	}

	private static @Nullable Ghost find(Minecraft mc, Held held) {
		if (held.track() && Laying.on()) {
			// Even with nothing to lay the click is not the game's: the track under the crosshair would open.
			return LAYING;
		}

		if (stroke != null) {
			return held.line() || goesOn ? next(mc, held, strokeDir) : null;
		}

		// One of these is planned right there: a click builds that.
		if (PlanHand.meant(mc)) {
			return null;
		}

		Pointed at = Interaction.overCarriage() ? null : pointed(mc);

		// What answers to a click itself, a door or somebody's chest, is built onto only by who crouches, as with any block.
		if (at == null || (at.opens || MACHINES_OPEN && at.machine && !joins(held.p) && holds(mc, at)) && !mc.player.isSecondaryUseActive()) {
			return null;
		}

		if (held.p.letGo()) {
			return at.machine ? null : letGo(mc, held, at);
		}

		int dir = held.p.is(Layout.PF_TURNS) ? ahead(mc) + turned & 15 : 0;

		if (held.stock()) {
			return carriage(mc, held, at, dir);
		}

		// Laying goes on from there, in the middle of a line too, where a piece of its own would have no room. Of older track the click says why it does not.
		if (begins(mc, held, at).any()) {
			return LAYING;
		}

		if (last != null && last.proto == held.proto && run.contains(key(at.tx, at.tz))) {
			if (!held.line()) {
				return null;
			}

			Ghost g = next(mc, held, dir);

			if (g != null) {
				return g;
			}
		} else if (at.machine) {
			Ghost instead = over(mc, held, at, dir);

			if (instead != null) {
				return instead;
			}
		}

		boolean sideways = (dir & 7) == 4;
		int w = sideways ? held.p.h() : held.p.w();
		int d = sideways ? held.p.w() : held.p.h();
		int x = at.face.getAxis() == Direction.Axis.X ? beside(at.tx, at.face.getStepX(), w) : centre(at.tx, at.x, w);
		int z = at.face.getAxis() == Direction.Axis.Z ? beside(at.tz, at.face.getStepZ(), d) : centre(at.tz, at.z, d);

		if (TrackGrid.keeps(held.p)) {
			// Not rounded yet: its own grid is wider.
			x = (int) Math.floor(at.x * 256);
			z = (int) Math.floor(at.z * 256);
		}

		if (Dive.pipes(held.p) && byHand != held.proto) {
			// The second end of a pipe under the ground turns to the first by itself.
			ThroughputClient.View view = ThroughputClient.view(mc.level, at.y);
			ChunkData.Entity e = new ChunkData.Entity(-1, held.proto, x, z, dir, held.quality, 0);
			dir = view == null ? dir : Dive.toward(e, held.p, (tx, tz) -> view.statics().peekAt(view.surface(), tx, tz), view.sim()::entity);
		}

		int[] before = at.face == Direction.UP ? before(mc, held, x, at.y, z, w, d) : null;
		Ghost g = before == null ? null : at(mc, held, before[0], at.y, before[1], dir);

		if (g == null || !g.clear) {
			Ghost there = at(mc, held, x, at.y, z, dir);
			g = g == null || there.clear ? there : g;
		}

		return g.clear || !at.machine ? g : null;
	}

	/**
	 * In the place of the lesser thing pointed at, the same way round as that, so that nothing has to be aimed anew. The same thing once
	 * more is only turned, and pointed at from above, or a row of them could not be built side to side.
	 */
	private static @Nullable Ghost over(Minecraft mc, Held held, Pointed at, int dir) {
		ThroughputClient.View view = ThroughputClient.view(mc.level, at.y);
		ChunkData.Entity o = view == null ? null : view.statics().peekAt(view.surface(), at.tx, at.tz);
		Protos.EntityProto old = o == null ? null : view.sim().entity(o.proto());

		if (old == null || held.p.group() == 0 || old.group() != held.p.group()) {
			return null;
		}

		boolean same = o.proto() == held.proto && o.quality() == held.quality;

		if (same && at.face != Direction.UP) {
			return null;
		}

		boolean halves = Over.splits(held.p) != Over.splits(old);
		int way = same ? dir : o.dir();
		boolean sideways = (way & 7) == 4;
		int x = halves ? centre(at.tx, at.x, sideways ? held.p.h() : held.p.w()) : o.x();
		int z = halves ? centre(at.tz, at.z, sideways ? held.p.w() : held.p.h()) : o.z();
		Ghost g = at(mc, held, x, at.y, z, way, true);
		return g.clear && g.over ? g : null;
	}

	/**
	 * A robot flies off from where it is let go, over whatever is there, water and hills too, and finds its roboport at any height.
	 * One held towards a machine leaves that its click, or a roboport could not be opened to put it in.
	 */
	private static Ghost letGo(Minecraft mc, Held held, Pointed at) {
		// From the middle of the tile under the cross, or the outline would lie beside it.
		return new Ghost(held.proto, held.quality, at.tx * 256 + 128, at.y, at.tz * 256 + 128, 0, 1, 1, held.p.height(), Surfaces.shown(mc.level));
	}

	/** What is this large is not built over whoever builds it, but before them, or they would see nothing else. In tiles, and in blocks. */
	private static final int LARGE = 2;
	private static final double TALL = 1.5;
	/** How far off its edge is at least, in tiles. */
	private static final double GAP = 0.6;

	/** Where to keep something large that would reach over the player, as far off as it has to be the way they look, or null if it may stay. */
	private static int @Nullable [] before(Minecraft mc, Held held, int x, int y, int z, int w, int d) {
		double top = held.stock() || Math.min(w, d) < LARGE ? 0 : Volume.of(held.p).top();
		double px = Scale.tiles(mc.player.getX());
		double pz = Scale.tiles(mc.player.getZ());

		if (top < TALL || mc.player.getY() > y + top || Math.abs(px - x / 256.0) >= w / 2.0 + GAP || Math.abs(pz - z / 256.0) >= d / 2.0 + GAP) {
			return null;
		}

		Direction way = mc.player.getDirection();
		int right = (int) Math.ceil(px + GAP) * 256 + w * 128;
		int left = (int) Math.floor(px - GAP) * 256 - w * 128;
		int down = (int) Math.ceil(pz + GAP) * 256 + d * 128;
		int up = (int) Math.floor(pz - GAP) * 256 - d * 128;
		return switch (way) {
			case EAST -> new int[] {Math.max(x, right), z};
			case WEST -> new int[] {Math.min(x, left), z};
			case SOUTH -> new int[] {x, Math.max(z, down)};
			default -> new int[] {x, Math.min(z, up)};
		};
	}

	/** The way the player looks, to the nearest quarter. */
	private static int ahead(Minecraft mc) {
		return mc.player.getDirection().get2DDataValue() * 4 + 8 & 15;
	}

	/** What is in hand next is to face this way, if it is one of the four. */
	static void face(Minecraft mc, int dir) {
		if ((dir & 3) == 0) {
			turned = dir - ahead(mc) & 15;
			seen = false;
		}
	}

	/**
	 * A carriage stands on the track nearest to where one points, along it. There is always something to see of it, so that a click is
	 * never without an answer.
	 */
	private static Ghost carriage(Minecraft mc, Held held, Pointed at, int dir) {
		ThroughputClient.View view = ThroughputClient.view(mc.level, at.y);
		TrackPath.At on = view == null ? null : TrackGrid.near(Tracks.near(view, at.x, at.z), at.x, at.z);

		if (on != null) {
			return at(mc, held, (int) Math.round(on.x() * 256), at.y, (int) Math.round(on.z() * 256), TrackGrid.along(on.angle(), dir));
		}

		boolean sideways = (dir & 7) == 4;
		return new Ghost(held.proto, held.quality, (int) Math.round(at.x * 256), at.y, (int) Math.round(at.z * 256), dir, sideways ? held.p.h() : held.p.w(), sideways ? held.p.w() : held.p.h(),
				held.p.height(), false);
	}

	/** Odd widths centre on the tile, even ones on its edge nearest the aim. All in tiles. */
	private static int centre(int tile, double aim, int size) {
		return (size & 1) == 1 ? tile * 256 + 128 : (int) Math.round(aim) * 256;
	}

	/** Against a side: edge to edge with the tile that has it. */
	private static int beside(int tile, int step, int size) {
		return step > 0 ? (tile + 1) * 256 + size * 128 : tile * 256 - size * 128;
	}

	/**
	 * Where it goes on from the last piece, or null if there is no room. Belts go on the way they
	 * face, or, laid backwards, the way they have come; all else the way the last two went. After
	 * one that took the place of a lesser one, only over the next lesser one.
	 */
	private static @Nullable Ghost next(Minecraft mc, Held held, int dir) {
		if (last == null || held.stock()) {
			return null;
		}

		if (last.over) {
			// Along the line that is being bettered, and not beside it.
			Direction on = Direction.from2DDataValue((last.dir >> 2) + 2 & 3);
			Ghost g = !held.line() ? null : along(mc, held, at(mc, held, last.x + on.getStepX() * 256, last.y, last.z + on.getStepZ() * 256, last.dir));
			return g != null && g.clear && g.over ? g : null;
		}

		Direction front = Direction.from2DDataValue((dir >> 2) + 2 & 3);
		int[] ways = held.line() ? new int[] {front.getStepX(), front.getStepZ(), stepX, stepZ, -front.getStepX(), -front.getStepZ()} : new int[] {stepX, stepZ};
		boolean sideways = (dir & 7) == 4;
		int w = sideways ? held.p.h() : held.p.w();
		int d = sideways ? held.p.w() : held.p.h();

		for (int i = 0; i < ways.length; i += 2) {
			if (ways[i] != 0 || ways[i + 1] != 0) {
				// Edge to edge, should the next be of another size.
				Ghost g = at(mc, held, last.x + ways[i] * (last.w + w) * 128, last.y, last.z + ways[i + 1] * (last.d + d) * 128, dir);

				if (g.clear) {
					return g;
				}
			}
		}

		return null;
	}

	/** The item in hand at a place, and whether it can be built there as far as can be told here. */
	private static Ghost at(Minecraft mc, Held held, int nearX, int y, int nearZ, int dir) {
		return at(mc, held, nearX, y, nearZ, dir, false);
	}

	/** @param over whether it may take the place of what stands there */
	private static Ghost at(Minecraft mc, Held held, int nearX, int y, int nearZ, int dir, boolean over) {
		Protos.EntityProto p = held.p;
		int x = TrackGrid.x(p, dir, nearX);
		int z = TrackGrid.z(p, dir, nearZ);
		boolean sideways = (dir & 7) == 4;
		Ghost g = new Ghost(held.proto, held.quality, x, y, z, dir, sideways ? p.h() : p.w(), sideways ? p.w() : p.h(), p.height(), true);
		over &= over(mc, g, p);
		return new Ghost(g.proto, g.quality, x, y, z, dir, g.w, g.d, g.height, clear(mc, held, g, over), over);
	}

	/** Whether something stands there, and all of it gives way. */
	private static boolean over(Minecraft mc, Ghost g, Protos.EntityProto p) {
		ThroughputClient.View view = ThroughputClient.view(mc.level, g.y);
		boolean any = false;

		for (int i = 0; view != null && i < g.w * g.d; i++) {
			ChunkData.Entity o = view.statics().peekAt(view.surface(), g.minX() + i % g.w, g.minZ() + i / g.w);
			Protos.EntityProto old = o == null ? null : view.sim().entity(o.proto());

			if (o != null && (old == null || !Over.takes(old, o, p, g.entity()))) {
				return false;
			}

			any |= o != null;
		}

		return any;
	}

	private static boolean clear(Minecraft mc, Held held, Ghost g, boolean over) {
		Protos.EntityProto p = held.p;
		ThroughputClient.View view = ThroughputClient.view(mc.level, g.y);

		if (!asked.isEmpty() && left <= 0 && !mc.player.hasInfiniteMaterials()) {
			return false;
		}

		for (Asked a : asked) {
			if (a.ghost.meets(g)) {
				return false;
			}
		}

		ChunkData.Entity e = g.entity();

		if (view != null && !SimHost.inReach(mc.player, view.surface(), e, p)) {
			return false;
		}

		if (held.stock()) {
			// Whether there is track is known already, see {@link #carriage}; whether it is long enough, and free, the core says.
			return true;
		}

		boolean own = Surfaces.of(mc.level) >= 0;

		if (own && view != null) {
			// Past the edge of what has been explored nothing is built, but in space there is nothing to explore.
			boolean space = Planet.of(held.protos.surfaces.get(view.surface()).name()) == Planet.SPACE;
			boolean outside = p.entityClass() == Layout.CLASS_THRUSTER || p.entityClass() == Layout.CLASS_COLLECTOR;

			for (int tz = g.minZ(); tz < g.minZ() + g.d; tz++) {
				for (int tx = g.minX(); tx < g.minX() + g.w; tx++) {
					SimClient.Statics s = view.statics().peek(view.surface(), tx >> 5, tz >> 5);
					int tile = s == null ? Layout.TILE_NONE : s.tile(tx, tz);
					boolean middle = tx == g.x >> 8 && tz == g.z >> 8;

					if (tile == Layout.TILE_NONE ? s != null && !outside && (space || middle) : !held.protos.carries(tile, p)) {
						return false;
					}
				}
			}
		}

		ChunkData.Rail piece = TrackGrid.piece(p, g.x, g.z, g.dir);

		for (int cz = g.minZ() - 3 >> 5; view != null && p.entityClass() != Layout.CLASS_GATE && cz <= g.minZ() + g.d + 3 >> 5; cz++) {
			for (int cx = g.minX() - 3 >> 5; cx <= g.minX() + g.w + 3 >> 5; cx++) {
				SimClient.Statics s = view.statics().peek(view.surface(), cx, cz);

				if (s != null && Arrays.stream(s.rails()).anyMatch(r -> piece != null ? TrackGrid.meet(piece, r) : TrackGrid.under(r, g.minX(), g.minZ(), g.w, g.d))) {
					return false;
				}
			}
		}

		for (int tz = g.minZ(); view != null && tz < g.minZ() + g.d; tz++) {
			for (int tx = g.minX(); tx < g.minX() + g.w; tx++) {
				ChunkData.Entity o = view.statics().peekAt(view.surface(), tx, tz);
				Protos.EntityProto there = o == null ? null : view.sim().entity(o.proto());

				if (o != null && !over && !shares(p, there) && (piece == null || there == null || TrackGrid.under(piece, o.minX(there), o.minZ(there), o.width(there), o.depth(there)))) {
					return false;
				}
			}
		}

		return Obstacles.clear(mc.level, g.y, e, p, (px, pz) -> view != null && view.statics().peekAt(view.surface(), px, pz) != null)
				&& (over ? Bodies.other(mc.level, mc.player, g.y, e, p) : Bodies.at(mc.level, g.y, e, p)) == null
				&& (own || !Shore.draws(p) || Shore.wet(mc.level, g.y, e));
	}

	/** Track crosses track, and a gate stands on it; nothing else shares a tile. */
	static boolean shares(Protos.EntityProto p, Protos.@Nullable EntityProto there) {
		int a = p.entityClass();
		int b = there == null ? -1 : there.entityClass();
		// What has to do with track has been asked before, by the ends of the pieces.
		return b == Layout.CLASS_TRACK || a == Layout.CLASS_TRACK && b == Layout.CLASS_GATE;
	}

	// ---- what is pointed at ----

	/** The eye as in the last picture, not where the step it is in the middle of will end: on a fast belt that is half a block further on. */
	static Vec3 eye(Minecraft mc) {
		return mc.player.getEyePosition(mc.getDeltaTracker().getGameTimeDeltaPartialTick(true));
	}

	static Vec3 look(Minecraft mc) {
		return mc.player.getViewVector(mc.getDeltaTracker().getGameTimeDeltaPartialTick(true));
	}

	private static @Nullable BlockHitResult aim(Minecraft mc) {
		return aim(mc, false);
	}

	/** What is pointed at, past machines if they are to be looked through. */
	static @Nullable BlockHitResult aim(Minecraft mc, boolean past) {
		// Unlike the game's own, this stops at the surface of water, or a pump would go where the lake bed is, but not at every blade of grass.
		Vec3 eye = eye(mc);
		Vec3 end = eye.add(look(mc).scale(Reach.far(mc.player)));
		ClipContext.Fluid water = mc.player.isUnderWater() ? ClipContext.Fluid.NONE : ClipContext.Fluid.ANY;
		BlockHitResult hit = mc.level.clip(new ClipContext(eye, end, ClipContext.Block.OUTLINE, water, mc.player) {
			@Override
			public VoxelShape getBlockShape(BlockState s, BlockGetter in, BlockPos at) {
				return Obstacles.through(s) || past && s.is(Throughput.PART) ? Shapes.empty() : super.getBlockShape(s, in, at);
			}
		});
		return hit.getType() == HitResult.Type.BLOCK ? hit : null;
	}

	private static @Nullable Pointed pointed(Minecraft mc) {
		BlockHitResult hit = aim(mc);
		Vec3 eye = eye(mc);
		Vec3 end = eye.add(look(mc).scale(Reach.far(mc.player)));
		double best = hit == null ? Double.MAX_VALUE : hit.getLocation().distanceToSqr(eye);
		Asked near = null;
		Vec3 at = null;

		for (Asked a : asked) {
			Vec3 p = a.box.clip(eye, end).orElse(null);

			if (p != null && p.distanceToSqr(eye) < best) {
				best = p.distanceToSqr(eye);
				near = a;
				at = p;
			}
		}

		if (near != null) {
			AABB b = near.box;
			Direction face = at.y > b.maxY - 1e-6 ? Direction.UP : at.x < b.minX + 1e-6 ? Direction.WEST : at.x > b.maxX - 1e-6 ? Direction.EAST
					: at.z < b.minZ + 1e-6 ? Direction.NORTH : Direction.SOUTH;
			return new Pointed((int) Math.floor(Scale.tiles(at.x - face.getStepX() * 0.01)), (int) Math.floor(Scale.tiles(at.z - face.getStepZ() * 0.01)),
					Scale.tiles(at.x), Scale.tiles(at.z), face, near.ghost.y, true, false);
		}

		if (hit == null) {
			return null;
		}

		BlockPos pos = hit.getBlockPos();
		BlockState state = mc.level.getBlockState(pos);
		return new Pointed(Scale.tile(pos.getX()), Scale.tile(pos.getZ()), Scale.tiles(hit.getLocation().x), Scale.tiles(hit.getLocation().z), hit.getDirection(),
				Surfaces.of(mc.level) >= 0 ? Surfaces.PART_Y : height(mc.level, hit, state), state.is(Throughput.PART), opens(mc.level, pos, state));
	}

	/** In an ordinary world: the height a machine would stand on, pointed at like this. By a machine it is that machine's, and on top of one nothing is built. */
	private static int height(Level level, BlockHitResult hit, BlockState state) {
		BlockPos pos = hit.getBlockPos();

		if (state.is(Throughput.PART)) {
			int surface = Surfaces.at(level, pos.getY(), s -> ThroughputClient.any().chunk(s, Scale.chunk(pos.getX()), Scale.chunk(pos.getZ()))
					.coverage()[ChunkData.index(Scale.tile(pos.getX()), Scale.tile(pos.getZ()))] != 0);

			if (surface >= 0) {
				return Surfaces.partY(surface);
			}
		}

		return state.canBeReplaced() || hit.getDirection() != Direction.UP ? pos.getY() : pos.getY() + 1;
	}

	/** Whether a block of the game's answers to a click. */
	private static boolean opens(Level level, BlockPos pos, BlockState s) {
		return !s.is(Throughput.PART) && (s.getMenuProvider(level, pos) != null || s.is(BlockTags.DOORS) || s.is(BlockTags.TRAPDOORS)
				|| s.is(BlockTags.FENCE_GATES) || s.is(BlockTags.BUTTONS) || s.is(BlockTags.BEDS) || s.is(Blocks.LEVER));
	}

	/**
	 * Where the crosshair meets the ground a stroke is laid on, in tiles, or null if it does not or something stands before it. What gives
	 * way to the thing in hand does not stand before the place, it is the place.
	 */
	private static @Nullable Vec3 ground(Minecraft mc, Held held, int y) {
		Vec3 eye = eye(mc);
		Vec3 look = look(mc);
		double far = look.y > -1e-3 ? -1 : (y - eye.y) / look.y;

		if (far < 0 || far > Reach.far(mc.player)) {
			return null;
		}

		BlockHitResult hit = aim(mc);

		if (hit != null && hit.getLocation().distanceTo(eye) < far - 0.01) {
			BlockPos pos = hit.getBlockPos();
			int tx = Scale.tile(pos.getX());
			int tz = Scale.tile(pos.getZ());

			if (!mc.level.getBlockState(pos).is(Throughput.PART)) {
				return null;
			}

			if (!run.contains(key(tx, tz))) {
				return lesser(mc, held, y, tx, tz) ? new Vec3(tx + 0.5, 0, tz + 0.5) : null;
			}
		}

		Vec3 at = eye.add(look.scale(far));
		return new Vec3(Scale.tiles(at.x), 0, Scale.tiles(at.z));
	}

	/** Whether what stands on a tile is another thing of the kind of that in hand, which may take its place. */
	private static boolean lesser(Minecraft mc, Held held, int y, int tx, int tz) {
		ThroughputClient.View view = ThroughputClient.view(mc.level, y);
		ChunkData.Entity o = view == null ? null : view.statics().peekAt(view.surface(), tx, tz);
		Protos.EntityProto old = o == null ? null : view.sim().entity(o.proto());
		return old != null && held.p.group() != 0 && old.group() == held.p.group() && (o.proto() != held.proto || o.quality() != held.quality);
	}

	// ---- what is asked for ----

	/** Before the game handles the use key: it would ask the machine pointed at first, and open its menu. */
	static void begin(Minecraft mc) {
		if (mc.player == null || mc.level != level) {
			level = mc.level;
			asked.clear();
			forget();
			return;
		}

		if (Interaction.covered()) {
			// What lies in the slot behind it is not in the hand.
			forget();
			return;
		}

		Held held = held(mc, mc.player.getMainHandItem());
		int slot = mc.player.getInventory().getSelectedSlot();
		boolean pressed = mc.gui.screen() == null && mc.options.keyUse.isDown();
		spent = pressed && slot == spent ? spent : -1;

		if (stroke != null && (!pressed || held == null || last != null && (last.proto() != held.proto || last.quality() != held.quality))) {
			stroke = null;
			seen = false;
			// The toolbar brings what the slot is for; nobody has asked to have that laid as well.
			spent = pressed && slot == from ? slot : -1;
		}

		if (stroke != null) {
			from = slot;

			while (mc.options.keyUse.consumeClick()) {
				// The button was let go and pressed again between two looks; it goes on.
			}

			sweep(mc, held);
		} else if (held != null && mc.gui.screen() == null && !mc.player.isHandsBusy() && !mc.gameMode.isDestroying()) {
			for (Ghost g = ghost(mc); stroke == null && g != null && mc.options.keyUse.consumeClick(); g = ghost(mc)) {
				press(mc, held, g);
			}
		}
	}

	private static void forget() {
		stroke = null;
		last = null;
		stepX = 0;
		stepZ = 0;
		run.clear();
		seen = false;
	}

	/** Whether the game may use the item again as its button is still down. Never on a machine, which would open its menu. */
	public static boolean mayRepeat(Minecraft mc) {
		return !Interaction.covered() && !CopySettings.using() && !PlanHand.meant(mc) && stroke == null && spent < 0 && !Laying.on() && !Flooring.lays() && (mc.player == null || mc.player.isSecondaryUseActive() || !(mc.hitResult instanceof BlockHitResult hit)
				|| hit.getType() != HitResult.Type.BLOCK || !mc.level.getBlockState(hit.getBlockPos()).is(Throughput.PART));
	}

	/** The game uses the item: if the button was pressed over nothing and has now come over ground. */
	static boolean place(Player player, InteractionHand hand) {
		Minecraft mc = Minecraft.getInstance();
		Held held = player != mc.player || hand != InteractionHand.MAIN_HAND ? null : held(mc, player.getItemInHand(hand));
		Ghost g = held == null ? null : ghost(mc);

		if (g != null && stroke == null) {
			press(mc, held, g);
		}

		return g != null || held == null && player == mc.player && hand == InteractionHand.MAIN_HAND && Flooring.place(mc);
	}

	private static void press(Minecraft mc, Held held, Ghost g) {
		if (held.p.letGo()) {
			// One for each press, and nothing will ever stand there to be waited for.
			send(mc, g);
			mc.player.swing(InteractionHand.MAIN_HAND, held.stack.getInteractAnimation(), false);
			spent = mc.player.getInventory().getSelectedSlot();
			return;
		}

		Pointed at = pointed(mc);

		if (held.track() && (Laying.on() ? Laying.lay(mc, held.protos, held.quality, carried(mc, held.stack)) : begin(mc, held, at))) {
			mc.player.swing(InteractionHand.MAIN_HAND, held.stack.getInteractAnimation(), false);
			seen = false;
			return;
		} else if (Laying.on()) {
			return;
		}

		if (at == null || last == null || last.proto != g.proto || last.y != g.y || !run.contains(key(at.tx, at.tz))) {
			forget();
		}

		if (at != null) {
			run.add(key(at.tx, at.tz));
		}

		if (g.clear) {
			ask(mc, held, g);
		} else if (!held.stock() && Bodies.at(mc.level, g.y, new ChunkData.Entity(-1, g.proto, g.x, g.z, g.dir, 0, 0), held.p) == mc.player) {
			// The server would set one out beside it, as it knows no better than a moment ago where one is.
			mc.gui.chatListener().handleOverlay(Component.literal("You are standing there").withStyle(ChatFormatting.GOLD));
		} else {
			// The server says what is wrong. Of a carriage it is never that one stands there oneself: it wants track.
			send(mc, g);
		}

		mc.player.swing(InteractionHand.MAIN_HAND, held.stack.getInteractAnimation(), false);

		if (held.track()) {
			if (g.clear) {
				Laying.begin(mc, held.proto, TrackPlan.ends(g.x, g.z, g.dir), g.y);
				last = null;
				seen = false;
			}
		} else if (mc.options.keyUse.isDown() && !held.stock()) {
			begin(mc, held, g);
		}
	}

	/** The attack key ends the laying of track. True if there was any to end. */
	public static boolean end() {
		return Laying.end();
	}

	/** Whether the attack key, held on, is still that with which it was ended. */
	public static boolean ending(boolean down) {
		return Laying.ending(down);
	}

	/** The click is on track that lies there, from which it goes on without a first piece. True if there was any. */
	private static boolean begin(Minecraft mc, Held held, @Nullable Pointed at) {
		TrackEnds.Found found = begins(mc, held, at);

		if (found.older()) {
			tellOlder(mc);
		} else if (!found.ends().isEmpty()) {
			Laying.begin(mc, held.proto, found.ends(), at.y);
		}

		return found.any();
	}

	private static void tellOlder(Minecraft mc) {
		mc.gui.chatListener().handleOverlay(Component.literal(OLD_TRACK).withStyle(ChatFormatting.GOLD));
	}

	/** Where laying would begin on the track one points at. */
	private static TrackEnds.Found begins(Minecraft mc, Held held, @Nullable Pointed at) {
		if (!held.track() || at == null || Interaction.overCarriage()) {
			return TrackEnds.Found.NOTHING;
		}

		ThroughputClient.View view = ThroughputClient.view(mc.level, at.y);
		ChunkData.Entity e = view == null || !at.machine ? null : view.statics().peekAt(view.surface(), at.tx, at.tz);
		Protos.EntityProto p = e == null ? null : view.sim().entity(e.proto());
		boolean track = p != null && p.entityClass() == Layout.CLASS_TRACK;
		BlockHitResult hit = track ? null : aim(mc);
		// The hit is on the box of the track itself, or on something else, which one does not see through.
		return Laying.ends(mc, view, at.y, track ? Double.MAX_VALUE : hit == null ? 0 : hit.getLocation().distanceTo(eye(mc)) + 0.01);
	}

	/** Draws the track that is being laid, or shows the end one points at to begin there. True if that is all there is to see of what is in hand. */
	static boolean track(Minecraft mc, LevelSubmitContext context) {
		Held held = mc.player == null ? null : held(mc, mc.player.getMainHandItem());
		boolean track = held != null && held.track();
		Laying.draw(mc, context, track ? held.protos : null);

		if (!track || Laying.on()) {
			return track;
		}

		Pointed at = pointed(mc);
		TrackEnds.Found found = begins(mc, held, at);

		if (found.any()) {
			Laying.arrows(context, found.ends(), at.y);
			return true;
		}

		Ghost g = ghost(mc);

		if (g != null && !digs()) {
			// The first piece looks as those do that follow it.
			Laying.draw(context, TrackPlan.straight(g.x, g.z, g.dir), g.y, g.clear ? Hologram.Tone.CLEAR : Hologram.Tone.BLOCKED);
		}

		return false;
	}

	private static void begin(Minecraft mc, Held held, Ghost g) {
		Vec3 aim = ground(mc, held, g.y);
		Stroke.Ways ways = !held.line() ? Stroke.Ways.ALL : (g.dir & 7) == 4 ? Stroke.Ways.X : Stroke.Ways.Z;
		stroke = new Stroke(g.x, g.z, g.w, g.d, ways, aim == null ? g.x / 256.0 : aim.x, aim == null ? g.z / 256.0 : aim.z);
		strokeDir = g.dir;
		from = mc.player.getInventory().getSelectedSlot();
		goesOn = false;
		seen = false;
	}

	private static void sweep(Minecraft mc, Held held) {
		int y = last == null ? Integer.MIN_VALUE : last.y;
		Vec3 aim = last == null ? null : ground(mc, held, y);
		boolean any = false;

		for (int[] to : aim == null ? List.<int[]>of() : stroke.to(aim.x, aim.z)) {
			Ghost g = at(mc, held, to[0], y, to[1], strokeDir);
			g = g.clear ? g : along(mc, held, g);

			if (g.clear) {
				ask(mc, held, g);
				any = true;
				goesOn = true;
			}
		}

		if (any) {
			mc.player.swing(InteractionHand.MAIN_HAND, held.stack.getInteractAnimation(), false);
		}
	}

	/**
	 * The button held goes on over lesser things as over free ground. Those that face another way keep it: a belt that crosses the line is
	 * not to be broken by it, so it stays as it is unless the line is one that is being bettered, of which it is the corner.
	 */
	private static Ghost along(Minecraft mc, Held held, Ghost g) {
		ThroughputClient.View view = ThroughputClient.view(mc.level, g.y);
		ChunkData.Entity o = view == null ? null : view.statics().peekAt(view.surface(), g.x >> 8, g.z >> 8);

		if (o == null || o.proto() == held.proto && o.quality() == held.quality || o.dir() != g.dir && (last == null || !last.over)) {
			return g;
		}

		return at(mc, held, g.x, g.y, g.z, o.dir(), true);
	}

	static void send(Minecraft mc, Ghost g) {
		ChunkData.Entity same = g.over ? same(mc, g) : null;

		if (same != null) {
			ThroughputClient.view(mc.level, g.y).sim().push(Action.rotate(same.id(), g.dir));
		} else {
			send(mc, g.y, g.proto, g.x, g.z, g.dir, g.quality);
		}
	}

	/** Asks the server to build something at a place, from the player's bag. */
	static void send(Minecraft mc, int y, int proto, int x, int z, int dir, int quality) {
		if (Surfaces.of(mc.level) < 0) {
			ClientPlayNetworking.send(new PlacePayload(y, proto, x, z, (byte) dir, (byte) quality));
		} else {
			ThroughputClient.View view = ThroughputClient.view(mc.level);
			view.sim().push(Action.build(view.surface(), proto, x, z, dir, quality, 0));
		}
	}

	/** What stands there already and is the same as this, whichever way it faces. */
	private static ChunkData.@Nullable Entity same(Minecraft mc, Ghost g) {
		ThroughputClient.View view = ThroughputClient.view(mc.level, g.y);
		ChunkData.Entity o = view == null ? null : view.statics().peekAt(view.surface(), g.minX(), g.minZ());
		return o != null && o.proto() == g.proto && o.quality() == g.quality && o.x() == g.x && o.z() == g.z ? o : null;
	}

	/** Said when something is laid next to track that an earlier version let lie beside the grid: one sees no more than that the two do not meet. */
	private static final String OLD_TRACK = "This does not join the older track here. Take that up and lay it again";

	private static boolean besideTheGrid(Minecraft mc, Held held, Ghost g) {
		ThroughputClient.View view = ThroughputClient.view(mc.level, g.y);
		ChunkData.Rail piece = TrackGrid.piece(held.p, g.x, g.z, g.dir);

		if (view == null) {
			return false;
		}

		// A stop stands beside its track; a piece would join with an end if only both lay on the grid.
		return piece == null ? besideTheGrid(view, g.x, g.z, 3) : besideTheGrid(view, piece.ax(), piece.az(), 1) || besideTheGrid(view, piece.bx(), piece.bz(), 1);
	}

	/** Whether track beside the grid ends within so many tiles. */
	private static boolean besideTheGrid(ThroughputClient.View view, int x, int z, int far) {
		return Tracks.near(view, x / 256.0, z / 256.0).stream().anyMatch(r -> !TrackGrid.on(r)
				&& Math.min(Math.max(Math.abs(r.ax() - x), Math.abs(r.az() - z)), Math.max(Math.abs(r.bx() - x), Math.abs(r.bz() - z))) <= far * 256);
	}

	/** What can be laid before the hand is empty: the stack in it, and those behind the toolbar, which take its place by themselves. */
	private static int carried(Minecraft mc, ItemStack stack) {
		List<ItemStack> bag = mc.player.getInventory().getNonEquipmentItems();
		int n = stack.getCount();

		for (ItemStack s : bag.subList(Rows.WIDE, bag.size())) {
			n += ItemStack.isSameItemSameComponents(s, stack) ? s.getCount() : 0;
		}

		return n;
	}

	private static void ask(Minecraft mc, Held held, Ghost g) {
		send(mc, g);

		if (TrackGrid.keeps(held.p) && besideTheGrid(mc, held, g)) {
			// It is laid all the same: it may be meant to cross that track.
			tellOlder(mc);
		}

		left = (asked.isEmpty() ? carried(mc, held.stack) : left) - 1;

		if (!held.stock()) {
			asked.add(new Asked(g, held.p, mc.player.tickCount));
		}

		if (last != null) {
			stepX = Integer.signum(g.x - last.x);
			stepZ = stepX == 0 ? Integer.signum(g.z - last.z) : 0;
		}

		last = g;
		byHand = -1;

		for (int i = 0; i < g.w * g.d; i++) {
			run.add(key(g.minX() + i % g.w, g.minZ() + i / g.w));
		}

		seen = false;
	}

	/** The rotate key while something that builds is in hand. In the middle of a line of belts it makes a corner of the last one. */
	static boolean turn(Minecraft mc, int step) {
		Held held = mc.player == null ? null : held(mc, mc.player.getMainHandItem());

		if (held == null) {
			return false;
		}

		if (!held.p.is(Layout.PF_TURNS)) {
			// What was turned before stays so for when it is in hand again.
			return true;
		}

		Ghost g = stroke == null && Dive.pipes(held.p) ? ghost(mc) : null;

		if (g != null) {
			// From the way one sees it, which it may have turned to by itself.
			face(mc, g.dir);
		}

		byHand = held.proto;
		turned = turned + step & 15;
		seen = false;

		if (stroke == null) {
			return true;
		}

		strokeDir = strokeDir + step & 15;

		if (last != null && held.line()) {
			last = at(mc, held, last.x, last.y, last.z, strokeDir);
			stepX = 0;
			stepZ = 0;

			if (held.p.is(Layout.PF_BELT)) {
				turnLast(mc);
			}

			begin(mc, held, last);
		}

		return true;
	}

	private static void turnLast(Minecraft mc) {
		for (Asked a : asked) {
			if (a.ghost.x == last.x && a.ghost.z == last.z && a.ghost.y == last.y) {
				a.turn = strokeDir;
				return;
			}
		}

		ThroughputClient.View view = ThroughputClient.view(mc.level, last.y);
		ChunkData.Entity e = view == null ? null : view.statics().peekAt(view.surface(), last.minX(), last.minZ());

		if (e != null && e.proto() == last.proto) {
			view.sim().push(Action.rotate(e.id(), strokeDir));
		}
	}

	/** After the game's tick: what was asked for has come, or will not. */
	static void tick(Minecraft mc) {
		Held now = mc.player == null ? null : held(mc, mc.player.getMainHandItem());
		Laying.tick(mc, now == null ? -1 : now.proto);

		if (mc.player == null || mc.level != level) {
			return;
		}

		fade(mc);

		for (Iterator<Asked> it = asked.iterator(); it.hasNext(); ) {
			Asked a = it.next();
			Ghost g = a.ghost;
			boolean there = mc.level.getBlockState(new BlockPos(Scale.block(g.minX()), g.y, Scale.block(g.minZ()))).is(Throughput.PART);

			if (there && g.over) {
				ChunkData.Entity e = same(mc, g);
				there = e != null && e.dir() == g.dir;
			}

			if (there && a.turn >= 0) {
				ThroughputClient.View view = ThroughputClient.view(mc.level, g.y);
				ChunkData.Entity e = view == null ? null : view.statics().peekAt(view.surface(), g.minX(), g.minZ());
				there = e != null && e.proto() == g.proto;

				if (there) {
					view.sim().push(Action.rotate(e.id(), a.turn));
				}
			}

			if (there || mc.player.tickCount - a.since > PATIENCE || mc.player.tickCount < a.since) {
				it.remove();
				seen = false;
			}
		}

		// Once the crosshair has left what was laid, a click on it opens it like any other.
		if (last != null && stroke == null) {
			Pointed at = pointed(mc);

			if (at == null || !run.contains(key(at.tx, at.tz)) || !Objects.equals(at.y, last.y)) {
				forget();
			}
		}
	}

	/** What has been asked for and is not there yet, to be drawn meanwhile. */
	static void eachAsked(java.util.function.Consumer<Ghost> to) {
		for (Asked a : asked) {
			to.accept(a.ghost);
		}
	}
}
