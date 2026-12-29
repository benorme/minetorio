package dev.throughput.client.render;

import dev.throughput.nat.Layout;
import dev.throughput.nat.SectionFrame;
import dev.throughput.world.Scale;
import it.unimi.dsi.fastutil.ints.Int2ObjectMap;
import it.unimi.dsi.fastutil.ints.Int2ObjectOpenHashMap;
import it.unimi.dsi.fastutil.longs.Long2ObjectOpenHashMap;
import it.unimi.dsi.fastutil.longs.LongOpenHashSet;
import it.unimi.dsi.fastutil.objects.ObjectIterator;
import java.util.ArrayList;
import java.util.List;
import org.jspecify.annotations.Nullable;

/**
 * How high robots are, and what they do at a roboport: they queue one above another, come down on a coil, charge, sink into the opening and
 * rise out of it. The core knows where a robot is over the ground and what it is about; all else is made up here, so none of it is computed,
 * saved or sent. A robot is drawn where the core has it, but for the moments after it came out or has charged: then it starts late, straight
 * up, and catches up. The core has it wait at a roboport's door, out as in: it stands over the middle until it is through. Nobody sees that:
 * coming out it rises meanwhile, and home it sinks.
 *
 * <p>Those near the camera are remembered by their number, from the first frame they are seen in to the last. All others only get a height.
 * Lengths are blocks, times are ticks and parts of them. Nothing in here draws. Render thread.
 */
final class Docking {
	/** How high robots fly: their feet are above every aerial there is on a roboport. */
	static final float HIGH = 5 * Scale.BLOCKS_PER_TILE;
	/** Of the roboport's model ({@code attach} in it): its coils' points, the rim of the opening, and the floor of the shaft under it. */
	static final float TIP = 58 / 16f;
	static final float MOUTH = 102 / 16f;
	/** From its middle to its edge, and a little. */
	private static final double WIDE = 2;
	static final float FLOOR = 54 / 16f;
	/** How far a robot's feet are over the point it charges from. */
	static final float OVER = 7 / 16f;
	/** From one that waits to the next above it, and how many hang one above another. */
	private static final float STACK = 14 / 16f;
	private static final int DEEP = 4;
	/** Waiting robots nearer to each other than this would be in each other. */
	private static final double BESIDE = 1.1 * Scale.BLOCKS_PER_TILE;
	/** So far from its coil, over the ground, it begins to come down. */
	private static final double DOWN = 1.0 * Scale.BLOCKS_PER_TILE;
	/** A robot goes no faster up and down than this in a tick, and turns no faster. */
	private static final float STEEP = 0.16f;
	private static final float TURN = 1 / 70f;
	/** To hang over the opening, and to sink. */
	private static final float STANDS = 14;
	private static final float SINKS = 95;
	/** From the floor of the shaft up to where it flies. */
	private static final float RISES = 58;
	/** Off a coil. */
	private static final float LIFTS = 42;
	/** How long it goes straight up before it sets out, as a part of its rise, and how long it then takes to be where the core has it. */
	private static final float UPRIGHT = 0.72f;
	private static final float CATCHES = 75;
	/** Robots that use an opening the same way, and against each other: ticks from one to the next. */
	private static final float AFTER = 24;
	private static final float AGAINST = 62;
	/** Who would have to wait longer than this for its turn at the opening goes at once, past the others, in the time the core takes for a shut door. */
	private static final float PATIENCE = 75;
	private static final float QUICK = 34;
	/** An arc is there so long. */
	static final int ARC = 5;

	/** Where a robot is drawn. {@code dim} is how much of the day's light it gets, down in the shaft. */
	static final class Place {
		double x;
		double y;
		double z;
		/** In turns, clockwise from north. */
		float heading;
		float dim;
		boolean charges;
	}

	/** One that is remembered. */
	static final class Known {
		final int id;
		int item;
		int state = -1;
		/** The last frame's tick it was sent in. */
		long seen;
		double x;
		double y;
		double z;
		float heading;
		double last;
		/** Where it set out from straight up, and when; {@code rise} is 0 if it did not. */
		double fromX;
		double fromZ;
		double fromY;
		double since;
		float rise;
		/** How far above others it waits. */
		int rank;
		int light;
		/** Where the core had it, and how far from the end of its way. */
		double atX;
		double atZ;
		double left;
		double speed;
		/** When it begins to sink, and how long that takes. It is home then; the core may still have it wait at the door. */
		double sinks = Double.NaN;
		float takes;

		Known(int id) {
			this.id = id;
		}
	}

	/** Who used an opening last. */
	private static final class Mouth {
		double at = Double.NEGATIVE_INFINITY;
		boolean in;
	}

	/** The middles of all roboports in view, in tiles. */
	private final LongOpenHashSet ports = new LongOpenHashSet();
	private final Int2ObjectOpenHashMap<Known> known = new Int2ObjectOpenHashMap<>();
	private final Long2ObjectOpenHashMap<Mouth> mouths = new Long2ObjectOpenHashMap<>();
	/** Those that are home and sink. */
	private final List<Known> sinking = new ArrayList<>();
	private long tick = Long.MIN_VALUE;
	private boolean fresh = true;

	private static long key(long x, long z) {
		return x << 32 | z & 0xFFFFFFFFL;
	}

	/** A roboport's middle, in tiles: it is four tiles wide, so that is a corner of tiles. */
	void port(int x, int z, boolean there) {
		if (there) {
			this.ports.add(key(x, z));
		} else {
			this.ports.remove(key(x, z));
			this.mouths.remove(key(x, z));
		}
	}

	int ports() {
		return this.ports.size();
	}

	int remembered() {
		return this.known.size() + this.sinking.size();
	}

	void clear() {
		this.known.clear();
		this.sinking.clear();
		this.mouths.clear();
		this.ports.clear();
		this.tick = Long.MIN_VALUE;
		this.fresh = true;
	}

	static float ease(double t) {
		float c = (float) Math.clamp(t, 0, 1);
		return c * c * (3 - 2 * c);
	}

	/** How high one is that nobody remembers: {@code left} is how far it is from the end of its way over the ground. */
	static float height(int state, double left) {
		return switch (state) {
		case Layout.ROBOT_CHARGING -> TIP + OVER;
		case Layout.ROBOT_TO_PAD -> TIP + OVER + (HIGH - TIP - OVER) * ease(left / DOWN);
		default -> HIGH;
		};
	}

	/**
	 * Before the robots of a frame. What was there in the last tick and is not in this one has come home, if it was about to; then it is
	 * still seen to sink.
	 */
	void begin(long tick, float ahead) {
		if (tick == this.tick) {
			return;
		}

		// After a leap of the clock nobody knows what happened meanwhile.
		if (tick < this.tick || tick - this.tick > 30) {
			this.known.clear();
			this.sinking.clear();
			this.mouths.clear();
			this.fresh = true;
		} else {
			this.fresh = false;
		}

		long before = this.tick;
		this.tick = tick;
		double now = tick + ahead;

		for (ObjectIterator<Int2ObjectMap.Entry<Known>> i = this.known.int2ObjectEntrySet().fastIterator(); i.hasNext();) {
			Known k = i.next().getValue();

			// This frame's robots have not been told yet: whoever was missing in the last one is gone.
			if (k.seen >= before) {
				continue;
			}

			i.remove();

			if (k.state == Layout.ROBOT_TO_DOCK && k.left < 3 * k.speed + 0.3) {
				home(k, now);
				this.sinking.add(k);
			}
		}

		this.sinking.removeIf(k -> now > k.sinks + k.takes);
	}

	/** One has come home: when it sinks, if that is not settled yet. */
	private void home(Known k, double now) {
		if (Double.isNaN(k.sinks)) {
			double at = turn(k.atX, k.atZ, now, true);
			boolean patient = at - now < PATIENCE;
			k.sinks = patient ? at + STANDS : now;
			k.takes = patient ? SINKS : QUICK;
			k.rise = 0;
		}
	}

	/** When it is somebody's turn at the opening over {@code x, z}, in blocks. */
	private double turn(double x, double z, double now, boolean in) {
		long port = key(Math.round(x / Scale.BLOCKS_PER_TILE), Math.round(z / Scale.BLOCKS_PER_TILE));
		Mouth m = this.mouths.computeIfAbsent(port, k -> new Mouth());
		double at = Math.max(now, m.at + (m.in == in ? AFTER : AGAINST));

		if (at - now < PATIENCE) {
			m.at = at;
			m.in = in;
		}

		return at;
	}

	/** Whether a roboport's middle is right here, in blocks. */
	private boolean overPort(double x, double z, double near) {
		long px = Math.round(x / Scale.BLOCKS_PER_TILE);
		long pz = Math.round(z / Scale.BLOCKS_PER_TILE);
		return Math.hypot(px * Scale.BLOCKS_PER_TILE - x, pz * Scale.BLOCKS_PER_TILE - z) < near && this.ports.contains(key(px, pz));
	}

	/** Where to draw one near the camera. {@code x} and {@code z} are where the core has it now, in blocks. */
	void place(SectionFrame.Robot r, double x, double z, float ahead, int light, Place to) {
		double now = this.tick + ahead;
		double toX = r.toX() * (Scale.BLOCKS_PER_TILE / 256.0);
		double toZ = r.toZ() * (Scale.BLOCKS_PER_TILE / 256.0);
		double left = Math.hypot(toX - x, toZ - z);
		double speed = Math.hypot(r.vx(), r.vz()) * (Scale.BLOCKS_PER_TILE / 256.0);
		Known k = this.known.get(r.id());
		boolean first = k == null || k.item != r.item();

		if (first) {
			k = new Known(r.id());
			k.item = r.item();
			k.heading = left > 0.01 ? heading(toX - x, toZ - z) : (r.id() & 7) / 8f;
			k.last = now;
			k.y = height(r.state(), left);
			this.known.put(r.id(), k);

			// Out of nowhere, right over a port: it has come out. Not in the first look at a place, when all robots are new.
			if (!this.fresh && (r.state() == Layout.ROBOT_FLYING || r.state() == Layout.ROBOT_TO_CHARGE) && overPort(x, z, 0.3 + 3 * speed)) {
				double middleX = Math.round(x / Scale.BLOCKS_PER_TILE) * (double) Scale.BLOCKS_PER_TILE;
				double middleZ = Math.round(z / Scale.BLOCKS_PER_TILE) * (double) Scale.BLOCKS_PER_TILE;
				double at = turn(middleX, middleZ, now, false);
				boolean patient = at - now < PATIENCE;
				sets(k, middleX, FLOOR, middleZ, patient ? at : now, patient ? RISES : QUICK);
				k.y = FLOOR;

				// Where it is bound for it does not know before it is through the door: it stands as the opening does.
				if (left <= 0.01) {
					k.heading = (r.id() & 3) / 4f;
				}
			}
		} else if (r.state() != k.state) {
			if (k.state == Layout.ROBOT_CHARGING) {
				sets(k, k.atX, k.y, k.atZ, now, LIFTS);
			}

			if (r.state() == Layout.ROBOT_WAITING) {
				k.rank = rank(k, x, z);
			}
		}

		k.state = r.state();
		k.seen = this.tick;
		k.light = light;
		k.atX = x;
		k.atZ = z;
		k.left = left;
		k.speed = speed;
		float passed = (float) Math.clamp(now - k.last, 0, 20);
		k.last = now;
		double wants = height(k.state, left) + (k.state == Layout.ROBOT_WAITING ? k.rank * STACK : 0);
		to.charges = k.state == Layout.ROBOT_CHARGING;

		if (waits(r)) {
			home(k, now);
			sink(k, now, passed, to);
			return;
		}

		if (!Double.isNaN(k.sinks)) {
			// Called while it sank: up again from where it is.
			k.sinks = Double.NaN;
			sets(k, k.x, k.y, k.z, now, Math.max(1, RISES * (HIGH - (float) k.y) / (HIGH - FLOOR)));
		}

		if (k.rise > 0) {
			double t = now - k.since;
			double upright = k.rise * UPRIGHT;
			double on = t < 0 ? 0 : ease((t - upright) / CATCHES);
			k.x = k.fromX + (x - k.fromX) * on;
			k.z = k.fromZ + (z - k.fromZ) * on;
			// Straight up to where it flies, then to where it is wanted, which can be a coil already.
			double up = k.fromY + (HIGH - k.fromY) * ease(t / k.rise);
			k.y = up + (wants - HIGH) * on;

			if (t > upright + CATCHES) {
				k.rise = 0;
			}
		} else {
			k.x = x;
			k.z = z;
			double way = wants - k.y;
			k.y += Math.clamp(way, -STEEP * passed, STEEP * passed);
		}

		if (to.charges && k.rise == 0) {
			to.y = k.y + 0.05 * Math.sin((now + r.id() * 13) / 7);
		} else {
			// A slow bob, each in its own time.
			to.y = k.y + Math.sin((now + r.id() * 13) / 20) * Scale.blocks(0.06) * ease((k.y - MOUTH) / 2);
		}

		// One that waits or charges keeps the heading it came with: its nose is to the port.
		if (left > 0.01 && k.state != Layout.ROBOT_CHARGING && k.state != Layout.ROBOT_WAITING && k.y > MOUTH - 1) {
			float off = heading(toX - x, toZ - z) - k.heading;
			off -= Math.round(off);
			k.heading += Math.clamp(off, -TURN * passed, TURN * passed);
		}

		to.x = k.x;
		to.z = k.z;
		to.heading = k.heading;
		// One over a coil is as low, but stands in the daylight.
		to.dim = k.y < MOUTH && overPort(k.x, k.z, WIDE) ? dim(k.y) : 1;
	}

	/** Whether it is over its roboport and the core has it wait for the door. */
	private static boolean waits(SectionFrame.Robot r) {
		return r.state() == Layout.ROBOT_TO_DOCK && r.x() == r.toX() && r.z() == r.toZ();
	}

	private static void sets(Known k, double x, double y, double z, double at, float rise) {
		k.fromX = x;
		k.fromY = y;
		k.fromZ = z;
		k.since = at;
		k.rise = rise;
	}

	/** Who are home and still seen: how many, then one by one. */
	int sinking() {
		return this.sinking.size();
	}

	/** Those that wait at a door, as the core has it, and how many of them are seen to sink or to hang there for their turn. For tests. */
	int[] atDoors() {
		int[] n = new int[2];

		for (Known k : this.known.values()) {
			if (k.state == Layout.ROBOT_TO_DOCK && k.left < 0.05 && k.speed == 0) {
				n[0]++;
				n[1] += Double.isNaN(k.sinks) ? 0 : 1;
			}
		}

		return n;
	}

	int light(int i) {
		return this.sinking.get(i).light;
	}

	/** @return the item it is, or -1 if it is out of sight. */
	int sinks(int i, float ahead, Place to) {
		Known k = this.sinking.get(i);
		double now = this.tick + ahead;

		if (now >= k.sinks + k.takes) {
			return -1;
		}

		float passed = (float) Math.clamp(now - k.last, 0, 20);
		k.last = now;
		sink(k, now, passed, to);
		return k.item;
	}

	/** Where one is that is home: over the opening, and then ever deeper in it. */
	private static void sink(Known k, double now, float passed, Place to) {
		// Until it is its turn it hangs above the one before it.
		double wait = Math.max(0, k.sinks - STANDS - now) / AFTER * STACK;
		double y = FLOOR + (HIGH - FLOOR) * (1 - ease((now - k.sinks) / k.takes));
		k.y += Math.clamp(y + wait - k.y, -2 * STEEP * passed, STEEP * passed);
		// One that has only just charged may be a little behind.
		double on = 1 - Math.pow(0.85, passed);
		k.x += (k.atX - k.x) * on;
		k.z += (k.atZ - k.z) * on;
		to.x = k.x;
		to.y = k.y;
		to.z = k.z;
		// It squares up with the opening.
		float off = Math.round(k.heading * 4) / 4f - k.heading;
		k.heading += Math.clamp(off, -TURN * passed, TURN * passed);
		to.heading = k.heading;
		to.dim = dim(y);
		to.charges = false;
	}

	/** Down in the shaft it gets dark, so that one does not see where a robot is put away. */
	private static float dim(double y) {
		return 0.08f + 0.92f * ease((y - FLOOR) / (MOUTH - FLOOR));
	}

	/** The lowest place in a queue that none has who waits about here. */
	private int rank(Known me, double x, double z) {
		int taken = 0;

		for (Known k : this.known.values()) {
			if (k != me && k.state == Layout.ROBOT_WAITING && Math.abs(k.atX - x) < BESIDE && Math.abs(k.atZ - z) < BESIDE) {
				taken |= 1 << k.rank;
			}
		}

		int free = Integer.numberOfTrailingZeros(~taken);
		return free < DEEP ? free : me.id & DEEP - 1;
	}

	@Nullable Known known(int id) {
		return this.known.get(id);
	}

	static float heading(double dx, double dz) {
		return (float) (Math.atan2(dx, -dz) / (2 * Math.PI));
	}
}
