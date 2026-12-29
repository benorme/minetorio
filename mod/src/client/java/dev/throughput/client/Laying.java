package dev.throughput.client;

import dev.throughput.client.render.Hologram;
import dev.throughput.nat.ChunkData;
import dev.throughput.nat.Layout;
import dev.throughput.nat.Protos;
import dev.throughput.sim.SimHost;
import dev.throughput.world.Obstacles;
import dev.throughput.world.Scale;
import dev.throughput.world.Surfaces;
import dev.throughput.world.TrackGrid;
import dev.throughput.world.TrackPath;
import dev.throughput.world.TrackPlan;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashMap;
import java.util.Iterator;
import java.util.List;
import java.util.Map;
import java.util.Set;
import net.fabricmc.fabric.api.client.rendering.v1.level.LevelSubmitContext;
import net.minecraft.client.Minecraft;
import net.minecraft.world.level.Level;
import net.minecraft.world.phys.Vec3;
import org.jspecify.annotations.Nullable;

/**
 * Laying track. A click puts down the first piece, or begins at the end of track that is there already. From then on what
 * would be laid follows the crosshair from that end, straight on and in bends, round whatever stands in its way; a click
 * lays it, and it goes on from the new end. The attack key ends it, as does taking something else in hand. Client thread.
 */
final class Laying {
	/** How near an end one points to begin at it, in tiles. */
	private static final double BY = 1.25;
	/** Ends looked at for one picture. What is in the way is asked for each once, so the first picture of a way costs the most. */
	private static final int LOOKS = 250;
	/** After this many the best so far is as good as it gets. */
	private static final int MOST = 4000;
	/** Ticks after which what is not there has been refused. */
	private static final int PATIENCE = 40;

	/** One that was asked for. */
	private record Asked(TrackPlan.Piece piece, int since) {
	}

	/** Where it goes on from: one end, or both of a first piece. Empty: nothing is being laid. */
	private static List<TrackPlan.End> from = List.of();
	private static @Nullable Level level;
	private static int proto;
	private static int y;

	private static boolean ending;
	private static @Nullable TrackPlan plan;
	private static double aimX;
	private static double aimZ;
	private static int looked;
	private static List<TrackPlan.Piece> way = List.of();
	/** Whether a piece can lie where it would, as found since {@link #since}. */
	private static final Map<TrackPlan.Piece, Boolean> room = new HashMap<>();
	private static int since;
	private static final List<Asked> asked = new ArrayList<>();

	private Laying() {
	}

	static boolean on() {
		return !from.isEmpty();
	}

	/** Whether the attack key is still down with which it was ended: it breaks nothing then. */
	static boolean ending(boolean down) {
		ending &= down;
		return ending;
	}

	/** Ends it by the attack key. True if there was anything to end. */
	static boolean end() {
		ending = on();
		stop();
		return ending;
	}

	static void stop() {
		from = List.of();
		plan = null;
		way = List.of();
		room.clear();
	}

	/** The first piece has been asked for: it goes on from whichever end one walks to. */
	static void begin(Minecraft mc, int item, List<TrackPlan.End> ends, int height) {
		stop();
		level = mc.level;
		proto = item;
		y = height;
		from = List.copyOf(ends);
	}

	/** The end of track one points at to begin there, or null. An end to which nothing is joined goes before one in the middle of a line. */
	static TrackPlan.@Nullable End end(Minecraft mc, ThroughputClient.@Nullable View view, double x, double z) {
		TrackPlan.End best = null;
		double least = BY;

		if (view == null) {
			return null;
		}

		List<ChunkData.Rail> near = Tracks.near(view, x, z);
		Vec3 look = mc.player.getLookAngle();

		for (ChunkData.Rail r : near) {
			if (!TrackGrid.on(r)) {
				// Nothing new joins it.
				continue;
			}

			for (int i = 0; i < 2; i++) {
				TrackPlan.End e = i == 0 ? new TrackPlan.End(r.ax(), r.az(), r.aDir()) : new TrackPlan.End(r.bx(), r.bz(), r.bDir());
				double far = Math.hypot(e.x() / 256.0 - x, e.z() / 256.0 - z);

				if ((i == 0 ? r.aHigh() : r.bHigh()) || far > BY) {
					continue;
				}

				boolean open = near.stream().noneMatch(o -> joins(e, o));
				double a = TrackPath.heading(e.dir());
				boolean away = Math.sin(a) * look.x - Math.cos(a) * look.z > 0;
				far += (open ? 0 : 2 * BY) + (away ? 0 : BY);

				if (best == null || far < least) {
					best = e;
					least = far;
				}
			}
		}

		return best;
	}

	/** Whether one points at an end of track that an earlier version let lie beside the grid. Nothing new joins that. */
	static boolean older(ThroughputClient.@Nullable View view, double x, double z) {
		return view != null && Tracks.near(view, x, z).stream().anyMatch(r -> !TrackGrid.on(r)
				&& (!r.aHigh() && Math.hypot(r.ax() / 256.0 - x, r.az() / 256.0 - z) <= BY || !r.bHigh() && Math.hypot(r.bx() / 256.0 - x, r.bz() / 256.0 - z) <= BY));
	}

	private static boolean joins(TrackPlan.End e, ChunkData.Rail o) {
		TrackPlan.End b = e.back();
		return o.ax() == b.x() && o.az() == b.z() && o.aDir() == b.dir() || o.bx() == b.x() && o.bz() == b.z() && o.bDir() == b.dir();
	}

	/** What a click would lay now, from the end it goes on from. Looked for once a picture at most. */
	static List<TrackPlan.Piece> way(Minecraft mc, Protos protos) {
		if (!on() || mc.player == null || mc.level != level) {
			return List.of();
		}

		// What has been built or taken away meanwhile.
		if (mc.player.tickCount - since > 10 || mc.player.tickCount < since) {
			room.clear();
			since = mc.player.tickCount;

			if (plan != null && way.stream().anyMatch(p -> !fits(mc, protos, p))) {
				plan = null;
			}
		}

		double[] aim = aim(mc);

		if (plan == null || Math.hypot(aim[0] - aimX, aim[1] - aimZ) > 0.25) {
			aimX = aim[0];
			aimZ = aim[1];
			plan = new TrackPlan(from, aimX * 256, aimZ * 256, TrackPlan.MOST, p -> room.computeIfAbsent(p, q -> fits(mc, protos, q)));
			looked = 0;
		} else if (looked >= MOST) {
			return way;
		}

		if (plan.look(LOOKS)) {
			looked = MOST;
		} else {
			looked += LOOKS;
		}

		way = plan.best();
		return way;
	}

	/** Where the crosshair meets the ground the track lies on, in tiles; far ahead if it looks over it. */
	private static double[] aim(Minecraft mc) {
		Vec3 eye = Placing.eye(mc);
		Vec3 look = Placing.look(mc);
		double most = Scale.block(TrackPlan.MOST / 256) * 2;
		double far = look.y > -1e-3 ? most : Math.min(most, (y - eye.y) / look.y);
		double level = Math.max(1e-3, Math.hypot(look.x, look.z));
		// Over the horizon it is the way one looks that counts.
		double go = look.y > -1e-3 ? most / level : far;
		return new double[] {Scale.tiles(eye.x + look.x * go), Scale.tiles(eye.z + look.z * go)};
	}

	/** The prototype of a kind of piece on the ground, or -1. */
	private static int proto(Protos protos, int kind) {
		if (kind == Layout.RAIL_STRAIGHT) {
			return proto;
		}

		Protos.EntityProto straight = protos.entity(proto);

		for (int i = 0; i < protos.entities.size(); i++) {
			Protos.EntityProto p = protos.entities.get(i);

			// Of the same stuff, and not the kind that stands on pillars.
			if (p.entityClass() == Layout.CLASS_TRACK && p.variant() == kind && p.gives() == straight.gives() && !p.is(Layout.PF_HIGH)) {
				return i;
			}
		}

		return -1;
	}

	private static boolean fits(Minecraft mc, Protos protos, TrackPlan.Piece piece) {
		int id = proto(protos, piece.kind());

		ChunkData.Rail rail = piece.rail();

		if (id < 0 || asked.stream().anyMatch(a -> TrackGrid.meet(a.piece.rail(), rail))) {
			return false;
		}

		Protos.EntityProto p = protos.entity(id);
		ChunkData.Entity e = new ChunkData.Entity(-1, id, piece.x(), piece.z(), piece.dir(), 0, 0);
		ThroughputClient.View view = ThroughputClient.view(mc.level, y);

		if (view != null && !SimHost.inReach(mc.player, view.surface(), e, p)) {
			return false;
		}

		int[] under = TrackPath.tiles(rail);
		boolean own = Surfaces.of(mc.level) >= 0;
		SimClient.Statics last = null;

		for (int i = 0; i < under.length; i += 2) {
			int x = under[i];
			int z = under[i + 1];
			SimClient.Statics s = view == null ? null : view.statics().peek(view.surface(), x >> 5, z >> 5);
			ChunkData.Entity o = s == null ? null : view.statics().peekAt(view.surface(), x, z);

			if (s != null && s != last && Arrays.stream(s.rails()).anyMatch(r -> TrackGrid.meet(rail, r))) {
				return false;
			}

			// Past the edge of what has been explored nothing is built.
			if (own && s != null && (s.tile(x, z) == Layout.TILE_NONE || !protos.carries(s.tile(x, z), p)) || o != null && !Placing.shares(p, protos.entity(o.proto()))
					|| Obstacles.on(mc.level, y, x, z, (px, pz) -> o != null)) {
				return false;
			}

			last = s;
		}

		return true;
	}

	/** A click: what is shown is laid, as far as there is something in the bag to lay it with, and it goes on from there. */
	static boolean lay(Minecraft mc, Protos protos, int quality, int carried) {
		TrackPlan.End last = null;

		for (TrackPlan.Piece p : way(mc, protos)) {
			int id = proto(protos, p.kind());
			carried -= Math.max(1, protos.entity(id).given());

			if (carried < 0 && !mc.player.hasInfiniteMaterials()) {
				break;
			}

			Placing.send(mc, new Placing.Ghost(id, quality, p.x(), y, p.z(), p.dir(), 1, 1, 1, true));
			asked.add(new Asked(p, mc.player.tickCount));
			last = p.to();
		}

		if (last == null) {
			return false;
		}

		from = List.of(last);
		plan = null;
		way = List.of();
		room.clear();
		return true;
	}

	/** After the game's tick. {@code item} is what is in hand builds, or -1. */
	static void tick(Minecraft mc, int item) {
		if (mc.player == null || mc.level != level) {
			asked.clear();
			stop();
			return;
		}

		if (on() && (item != proto || mc.player.isSpectator())) {
			stop();
		}

		ThroughputClient.View view = asked.isEmpty() ? null : ThroughputClient.view(mc.level, y);

		for (Iterator<Asked> it = asked.iterator(); it.hasNext(); ) {
			Asked a = it.next();
			boolean late = mc.player.tickCount - a.since > PATIENCE || mc.player.tickCount < a.since;

			if (late || view != null && there(view, a.piece)) {
				it.remove();

				if (late && on() && Set.copyOf(from).contains(a.piece.to())) {
					// It was refused, and there is nothing to go on from.
					stop();
				}
			}
		}
	}

	private static boolean there(ThroughputClient.View view, TrackPlan.Piece p) {
		SimClient.Statics s = view.statics().peek(view.surface(), p.x() >> 13, p.z() >> 13);

		for (ChunkData.Rail r : s == null ? new ChunkData.Rail[0] : s.rails()) {
			if (r.kind() == p.kind() && joins(p.from(), r) && joins(p.to().back(), r)) {
				return true;
			}
		}

		return false;
	}

	/** What would be laid and what has been asked for. */
	static void draw(Minecraft mc, LevelSubmitContext context, @Nullable Protos protos) {
		for (Asked a : asked) {
			draw(context, a.piece, y, Hologram.Tone.ASKED);
		}

		if (on() && protos != null) {
			List<TrackPlan.Piece> now = way(mc, protos);
			now.forEach(p -> draw(context, p, y, Hologram.Tone.CLEAR));

			for (TrackPlan.End e : now.isEmpty() ? from : List.of(now.getLast().to())) {
				arrow(context, e, y);
			}
		}
	}

	static void draw(LevelSubmitContext context, TrackPlan.Piece p, int height, Hologram.Tone tone) {
		Vec3 cam = context.levelState().cameraRenderState.pos;
		Hologram.track(context.submitNodeCollector(), context.poseStack(), p.x() * Scale.FX - cam.x, height + 0.01 - cam.y, p.z() * Scale.FX - cam.z, p, tone);
	}

	/** Shows where track goes on, and which way. */
	static void arrow(LevelSubmitContext context, TrackPlan.End e, int height) {
		Vec3 cam = context.levelState().cameraRenderState.pos;
		Hologram.arrow(context.submitNodeCollector(), context.poseStack(), e.x() * Scale.FX - cam.x, height + 0.01 - cam.y, e.z() * Scale.FX - cam.z, e.dir(), Hologram.Tone.CLEAR);
	}
}
