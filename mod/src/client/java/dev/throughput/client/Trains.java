package dev.throughput.client;

import dev.throughput.client.render.DynamicRenderer;
import dev.throughput.mixin.client.CollideInvoker;
import dev.throughput.nat.Layout;
import dev.throughput.nat.Protos;
import dev.throughput.nat.SectionFrame;
import dev.throughput.world.Carriage;
import dev.throughput.world.Scale;
import dev.throughput.world.TrackPath;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import net.minecraft.client.player.LocalPlayer;
import net.minecraft.util.Mth;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.phys.Vec3;
import org.jspecify.annotations.Nullable;

/**
 * Carriages near the player: one bumps into them, stands on them and rides along on their roofs.
 * They are no blocks, so the player's own step asks here; see {@link Carriage}. As with belts
 * ({@link Carried}) it is done on the player's own computer, which is where a player moves.
 * Read once a tick, and nothing at all where there is no train. Client thread.
 */
public final class Trains {
	/** The view of the core that only this class sets, and how far it sees, in chunks. */
	private static final int VIEW = 1;
	private static final int CHUNKS = 1;
	/** Sim ticks to one of the game's: a step is over, and seen as such, one of the game's ticks later. */
	private static final double PACE = 3;
	/** Further than this from the player nothing can be met in a tick, in blocks. */
	private static final double NEAR = 24;
	/** What is as good as standing on it. */
	private static final double TOUCH = 0.05;

	private record Body(int entity, Carriage shape, Carriage.Place at) {
	}

	private static final SectionFrame frame = new SectionFrame();
	/** The world asked last, and whether its rules know any carriages. */
	private static @Nullable SimClient asked;
	private static boolean any;
	private static final Map<Protos.EntityProto, Carriage> shapes = new HashMap<>();
	private static final double[] step = new double[3];
	private static List<Body> bodies = List.of();
	/** When the player's step ends, in sim ticks. The game's ticks come unevenly, this goes evenly. */
	private static double clock = Double.NaN;
	private static boolean riding;
	/** Whoever jumps comes down on the roof they stand on: carried on while there is some of it so far below them, in blocks. */
	private static final double LEAP = 2.5;
	private static List<Body> earlier = List.of();
	/** The carriage they were carried by in this tick, or -1. */
	private static int carrier = -1;

	/** A tick on a carriage: where that was when it began and when it was over, and the player likewise. */
	private record Ride(int entity, Carriage.Place before, Carriage.Place after, Vec3 from, Vec3 to) {
	}

	private static @Nullable Ride ride;
	/** Where the player was when this tick began, before anything took them along. */
	private static Vec3 stood = Vec3.ZERO;
	private static Vec3 shift = Vec3.ZERO;

	private Trains() {
	}

	/** What is round the player as of this tick, or null where there are no carriages to know of. */
	public static @Nullable SectionFrame near(ThroughputClient.View view) {
		return view.sim() == asked && any && frame.surface == view.surface() ? frame : null;
	}

	private static @Nullable SectionFrame read(LocalPlayer player, ThroughputClient.View view) {
		if (view.sim() != asked) {
			asked = view.sim();
			any = view.sim().entities().stream().anyMatch(e -> e.entityClass() == Layout.CLASS_STOCK);
			shapes.clear();
		}

		if (!any || !(view.sim() instanceof LocalSimClient sim)) {
			return null;
		}

		sim.host.setView(VIEW, view.surface(), Scale.chunk(player.getBlockX()), Scale.chunk(player.getBlockZ()), CHUNKS, 0);
		sim.host.copySections(VIEW, frame);
		return near(view);
	}

	/** Before the player's own step: where the carriages will be when it is over, and along with the one they stand on. */
	public static void tick(LocalPlayer player) {
		int last = carrier;
		stood = player.position();
		earlier = bodies;
		bodies = bodies(player);
		carrier = -1;

		if (earlier.isEmpty() || bodies.isEmpty() || !rides(player)) {
			return;
		}

		for (Body b : earlier) {
			if ((player.onGround() || b.entity == last) && b.shape.bears(b.at, player.getX(), player.getY(), player.getZ(), player.getBbWidth() / 2, player.onGround() ? TOUCH : LEAP)) {
				carrier = b.entity;
				Body now = find(bodies, b.entity);

				if (now != null && !now.at.equals(b.at)) {
					double[] to = now.at.carry(b.at, player.getX(), player.getY(), player.getZ());
					riding = true;
					Carried.move(player, new Vec3(to[0] - player.getX(), to[1] - player.getY(), to[2] - player.getZ()));
					riding = false;
				}

				return;
			}
		}
	}

	private static boolean rides(LocalPlayer player) {
		return !player.isPassenger() && !player.isSpectator() && !player.getAbilities().flying;
	}

	private static @Nullable Body find(List<Body> in, int entity) {
		for (Body b : in) {
			if (b.entity == entity) {
				return b;
			}
		}

		return null;
	}

	/** After the player's own step: what the frames until the next one are to go by. */
	public static void stepped(LocalPlayer player) {
		ride = null;

		if (carrier < 0 && player.onGround() && rides(player)) {
			for (Body b : bodies) {
				carrier = b.shape.bears(b.at, player.getX(), player.getY(), player.getZ(), player.getBbWidth() / 2, TOUCH) ? b.entity : carrier;
			}
		}

		Body before = carrier < 0 ? null : find(earlier, carrier);
		Body after = carrier < 0 ? null : find(bodies, carrier);

		if (before != null && after != null) {
			ride = new Ride(carrier, before.at, after.at, new Vec3(player.xo, player.yo, player.zo), player.position());
		}
	}

	/**
	 * How far from where the game would show them whoever rides is shown in this frame. A tick comes by the game's clock,
	 * a frame of the carriage by the core's, and at full speed five milliseconds are most of a block: so the
	 * eye goes by the carriage as it is drawn. Once a frame, before anything is drawn.
	 */
	public static void look(Entity eye, float partial) {
		Ride r = ride;
		shift = Vec3.ZERO;

		if (r == null || !(eye instanceof LocalPlayer player) || !player.position().equals(r.to) || player.xo != r.from.x || player.zo != r.from.z) {
			return;
		}

		ThroughputClient.View view = ThroughputClient.view(player.level());
		Carriage.Place drawn = view == null ? null : DynamicRenderer.INSTANCE.ahead(view, Scale.chunk(player.getBlockX()), Scale.chunk(player.getBlockZ()), r.entity);

		if (drawn != null) {
			double[] from = drawn.carry(r.before, r.from.x, r.from.y, r.from.z);
			double[] to = drawn.carry(r.after, r.to.x, r.to.y, r.to.z);
			shift = new Vec3(Mth.lerp(partial, from[0] - r.from.x, to[0] - r.to.x), Mth.lerp(partial, from[1] - r.from.y, to[1] - r.to.y), Mth.lerp(partial, from[2] - r.from.z, to[2] - r.to.z));
		}
	}

	/** As {@link #look} has found it in this frame. */
	public static Vec3 shift() {
		return shift;
	}

	private static List<Body> bodies(LocalPlayer player) {
		ThroughputClient.View view = ThroughputClient.view(player.level());
		SectionFrame seen = view == null ? null : read(player, view);

		if (seen == null) {
			return List.of();
		}

		double end = view.sim().simTime() + PACE;
		clock += PACE;
		clock = Math.abs(end - clock) < 2 * PACE ? clock + (end - clock) / 8 : end;
		List<Body> found = null;

		for (SectionFrame.Section s : seen.sections) {
			for (int i = 0; i < s.count(Layout.KIND_CARRIAGES); i++) {
				SectionFrame.Carriage c = s.carriage(i);

				if (Math.abs(Scale.blocks(c.x() / 256.0) - player.getX()) > NEAR || Math.abs(Scale.blocks(c.z() / 256.0) - player.getZ()) > NEAR) {
					continue;
				}

				Protos.EntityProto p = view.sim().entity(c.proto());

				if (p != null) {
					found = found == null ? new ArrayList<>() : found;
					found.add(new Body(c.entity(), shapes.computeIfAbsent(p, Carriage::of), place(c, view.y(), Math.clamp(clock - seen.tick, 0, 3 * PACE))));
				}
			}
		}

		return found == null ? List.of() : found;
	}

	/** Where a carriage is at the end of the player's tick, as they are: at full speed that is several blocks on from what the core said last. */
	public static Carriage.Place at(SectionFrame.Carriage c, ThroughputClient.View view) {
		Body b = find(bodies, c.entity());
		return b == null ? place(c, view.y(), 0) : b.at;
	}

	/** Where a carriage is so many sim ticks on, as it is drawn. */
	public static Carriage.Place place(SectionFrame.Carriage c, int ground, double ahead) {
		double turns = c.orientation() / 65536.0;
		double tilt = c.tilt() / 65536.0;
		double on = c.speed() * ahead / Layout.FX;
		double level = Scale.blocks(on * Math.cos(tilt * 2 * Math.PI));
		return Carriage.Place.of(Scale.blocks(c.x() / 256.0) + Math.sin(turns * 2 * Math.PI) * level,
				ground + Scale.blocks(TrackPath.RAISED * c.height() / 255.0 + on * Math.sin(tilt * 2 * Math.PI)),
				Scale.blocks(c.z() / 256.0) - Math.cos(turns * 2 * Math.PI) * level, turns, tilt);
	}

	/** What the carriages leave of a step that the world has let through already. */
	public static Vec3 stop(LocalPlayer player, Vec3 way) {
		if (bodies.isEmpty() || riding) {
			return way;
		}

		step[0] = way.x;
		step[1] = way.y;
		step[2] = way.z;

		for (Body b : bodies) {
			// Whoever rides has gone along with their own already.
			Body was = b.entity == carrier ? null : find(earlier, b.entity);
			b.shape.stop(was == null ? b.at : was.at, was == null ? player.getX() : stood.x, was == null ? player.getZ() : stood.z,
					b.at, player.getX(), player.getY(), player.getZ(), player.getBbHeight(), player.getBbWidth() / 2, player.onGround(), step);
		}

		if (step[0] == way.x && step[1] == way.y && step[2] == way.z) {
			return way;
		}

		Vec3 left = new Vec3(step[0], step[1], step[2]);
		// Moved up or aside: as far as there is room in the world, and up onto the track's bed as when walking.
		riding = true;
		Vec3 world = ((CollideInvoker) player).throughput$collide(left);
		riding = false;
		return left.y <= 0 || world.y >= left.y ? world : new Vec3(0, Math.max(way.y, Math.min(0, left.y)), 0);
	}

	/** Whether there is a roof no further below somebody who has taken a step, as when they crouch at its edge. */
	public static boolean below(LocalPlayer player, double dx, double dz, double drop) {
		for (Body b : bodies) {
			if (b.shape.bears(b.at, player.getX() + dx, player.getY(), player.getZ() + dz, player.getBbWidth() / 2, drop + TOUCH)) {
				return true;
			}
		}

		return false;
	}
}
