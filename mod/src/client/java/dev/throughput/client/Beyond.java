package dev.throughput.client;

import com.mojang.blaze3d.vertex.PoseStack;
import dev.throughput.client.render.Hologram;
import dev.throughput.nat.ChunkData;
import dev.throughput.nat.EntityDetail;
import dev.throughput.nat.Layout;
import dev.throughput.nat.Protos;
import dev.throughput.world.Scale;
import dev.throughput.world.Volume;
import it.unimi.dsi.fastutil.ints.IntOpenHashSet;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.stream.IntStream;
import net.fabricmc.fabric.api.client.rendering.v1.level.LevelSubmitContext;
import net.minecraft.client.Minecraft;
import net.minecraft.client.renderer.SubmitNodeCollector;
import net.minecraft.util.Util;
import net.minecraft.world.phys.Vec3;
import org.jspecify.annotations.Nullable;

/**
 * What reaches beyond a machine's own ground, shown while one has it in hand and while one looks at one that stands: where an arm
 * takes from and puts down, what goes on under the ground and where it comes up, and the ground that a pole supplies, that a roboport,
 * a beacon or a drill works on and that a turret can shoot at. It reads only what the client knows anyway, and with nothing of ours in
 * hand or under the crosshair it does nothing at all. Client thread.
 */
final class Beyond {
	/** The colour of what is done all round something, by {@code Layout.AREA_*}: 0xRRGGBB. */
	private static final int[] COLOURS = {0x58B0FF, 0x46D8B4, 0xC09CFF, 0xFFE27A, 0xFF7A5C, 0xF0F0F0};
	private static final int COLOUR_UNDER = 0x4EA6FF;
	/** How much of it, of 255: of the ground, and of a line at its edge, which is this wide in tiles. */
	private static final int SHEET = 0x26;
	private static final int EDGE = 0xB0;
	private static final float WIDTH = 0.08f;
	/** Above the ground, in blocks, each kind a little higher than the last, and what is in hand above those that stand. */
	private static final double UP = 0.03;
	private static final double LAYER = 0.006;
	/** Sim chunks each way in which those that stand are looked for. */
	private static final int NEAR = 3;
	private static final int SIDE = (2 * NEAR + 1) * Layout.CHUNK;
	/** Ticks one has to look at something that stands before the ground it works on is shown: not at all one's glance passes over. */
	private static final int LOOK = 6;

	/** Ground that those standing round here work on, as rectangles: where just these {@code kinds} do, or along the edge of all where one does. */
	private record Ground(int kinds, float[] rects) {
	}

	private record Ring(double x, double z, int kind, float reach, float least) {
	}

	/** What was gathered of those that stand, for things in hand that care for such kinds, and round which sim chunk. */
	private record Found(int hand, int surface, int cx, int cz, List<Ground> sheets, List<Ground> edges, List<Ring> rings) {
	}

	private static final Found NONE = new Found(-1, 0, 0, 0, List.of(), List.of(), List.of());

	/** What the ground of those that stand is wanted for; what was gathered stays as long as this does. */
	private static int hand = -1;
	private static int surface;
	private static int cx;
	private static int cz;
	private static final SimClient.@Nullable Statics[] seen = new SimClient.Statics[(2 * NEAR + 1) * (2 * NEAR + 1)];
	/** Of the last that was gathered. That is done aside: in a large factory it takes milliseconds, and no tick waits for it. */
	private static volatile Found found = NONE;
	private static volatile boolean gathering;
	/** Something is different since the last gathering began. */
	private static boolean stale;
	/** What is looked at, and for how long. */
	private static int looked = -1;
	private static int since;

	private Beyond() {
	}

	/** Which grounds of others matter for something in hand. */
	private static int wanted(Protos.EntityProto p) {
		int kinds = p.is(Layout.PF_WIRED) ? 1 << Layout.AREA_POWER : 0;

		for (Protos.Area a : p.around().areas()) {
			// Where other drills dig says nothing about where this one is to stand.
			kinds |= a.kind() == Layout.AREA_DIG ? 0 : 1 << a.kind();
		}

		return kinds;
	}

	/** For tests: whether what is shown is what is there. */
	static boolean settled() {
		return !stale && !gathering;
	}

	/** For tests: gathers all round once more, and waits for it. */
	static void again(Protos protos) {
		if (hand >= 0) {
			gather(seen, protos, hand, surface, cx, cz);
		}
	}

	/** After {@link Placing} and what is looked at are known. */
	static void tick(Minecraft mc, @Nullable EntityDetail target) {
		int at = target == null ? -1 : target.entity().id();
		since = at == looked ? since + 1 : 0;
		looked = at;
		Protos.EntityProto p = Placing.inHand(mc);
		int kinds = p == null || Placing.presence() <= 0 ? 0 : wanted(p);
		Placing.Ghost g = kinds == 0 ? null : Placing.ghost(mc);
		ThroughputClient.View view = kinds == 0 ? null : g == null ? ThroughputClient.view(mc.level) : ThroughputClient.view(mc.level, g.y());

		if (view == null || view.sim().protos() == null) {
			if (hand >= 0) {
				hand = -1;
				found = NONE;
				stale = false;
				Arrays.fill(seen, null);
			}

			return;
		}

		look(view, kinds, Scale.chunk(mc.player.getBlockX()), Scale.chunk(mc.player.getBlockZ()));

		if (stale && !gathering) {
			stale = false;
			gathering = true;
			SimClient.Statics[] of = seen.clone();
			Protos protos = view.sim().protos();
			int s = surface;
			int x = cx;
			int z = cz;
			Util.backgroundExecutor().execute(() -> {
				try {
					found = gather(of, protos, kinds, s, x, z);
				} finally {
					gathering = false;
				}
			});
		}
	}

	/** Whether what lies round here is still what was gathered. */
	private static void look(ThroughputClient.View view, int kinds, int x, int z) {
		boolean stays = hand == kinds && surface == view.surface() && cx == x && cz == z;
		boolean same = stays;

		for (int i = 0; i < seen.length; i++) {
			SimClient.Statics s = view.statics().peek(view.surface(), x - NEAR + i % (2 * NEAR + 1), z - NEAR + i / (2 * NEAR + 1));

			// One that is being read again stays as it was until then, or all of it would flicker.
			if (s != null || !stays) {
				same &= s == seen[i];
				seen[i] = s;
			}
		}

		stale |= !same;
		hand = kinds;
		surface = view.surface();
		cx = x;
		cz = z;
	}

	/** On any thread. */
	private static Found gather(SimClient.@Nullable Statics[] of, Protos protos, int kinds, int surface, int x, int z) {
		Cells[] cells = new Cells[COLOURS.length];
		List<Ring> rings = new ArrayList<>();
		IntOpenHashSet known = new IntOpenHashSet();
		int west = x - NEAR << 5;
		int north = z - NEAR << 5;

		for (SimClient.Statics s : of) {
			for (ChunkData.Entity e : s == null ? new ChunkData.Entity[0] : s.entities()) {
				Protos.EntityProto p = protos.entity(e.proto());

				for (Protos.Area a : p == null ? List.<Protos.Area>of() : p.around().areas()) {
					if ((kinds >> a.kind() & 1) == 0) {
						continue;
					}

					if (a.kind() == Layout.AREA_RANGE) {
						// A chunk lists what reaches into it from its neighbours too.
						if (known.add(e.id())) {
							rings.add(new Ring(e.x() / 256.0, e.z() / 256.0, a.kind(), a.reach() / 256f, a.least() / 256f));
						}
					} else {
						Cells c = cells[a.kind()] == null ? cells[a.kind()] = new Cells(SIDE) : cells[a.kind()];
						int reach = a.reach(protos.qualities.get(e.quality()));
						c.add((e.x() - reach) / 256.0 - west, (e.z() - reach) / 256.0 - north, (e.x() + reach) / 256.0 - west, (e.z() + reach) / 256.0 - north);
					}
				}
			}
		}

		// Where several kinds lie over one another there is one sheet, in the colour that all of them would have. In the middle of a factory
		// they fill the picture, and each that does costs a tenth of a millisecond.
		int[] kind = IntStream.range(0, cells.length).filter(k -> cells[k] != null).toArray();
		Cells[] there = Arrays.stream(kind).mapToObj(k -> cells[k]).toArray(Cells[]::new);
		List<Ground> sheets = new ArrayList<>();
		List<Ground> edges = new ArrayList<>();

		for (int i = 0; i < there.length; i++) {
			edges.add(new Ground(1 << kind[i], there[i].edges(WIDTH)));
		}

		for (int which = 1; which < 1 << there.length; which++) {
			Cells just = Cells.just(there, which);

			if (just != null) {
				int all = 0;

				for (int i = 0; i < there.length; i++) {
					all |= (which >> i & 1) << kind[i];
				}

				sheets.add(new Ground(all, just.sheets()));
			}
		}

		return new Found(kinds, surface, x, z, sheets, edges, rings);
	}

	/** What is to be shown of it now: not what was gathered for something else that was in hand. */
	private static Found now() {
		Found f = found;
		return f.hand == hand && f.surface == surface ? f : NONE;
	}

	private static int argb(int kind, float share, float seen) {
		return COLOURS[kind] | (int) (share * seen) << 24;
	}

	/** The colour of the sheets of several kinds lying over one another, each higher than the last. */
	static int sheet(int kinds, float seen) {
		float a = (int) (SHEET * seen) / 255f;
		float through = 1;
		float r = 0;
		float g = 0;
		float b = 0;

		for (int k = 0; k < COLOURS.length; k++) {
			if ((kinds >> k & 1) != 0) {
				through *= 1 - a;
				r = r * (1 - a) + (COLOURS[k] >> 16 & 0xFF) * a;
				g = g * (1 - a) + (COLOURS[k] >> 8 & 0xFF) * a;
				b = b * (1 - a) + (COLOURS[k] & 0xFF) * a;
			}
		}

		float all = 1 - through;
		return all <= 0 ? 0 : Math.round(all * 255) << 24 | Math.round(r / all) << 16 | Math.round(g / all) << 8 | Math.round(b / all);
	}

	/** Once for every picture. */
	static void draw(Minecraft mc, LevelSubmitContext context, Placing.@Nullable Ghost ghost, @Nullable EntityDetail target) {
		if (ghost == null && target == null && hand < 0) {
			return;
		}

		float share = Placing.presence();
		ThroughputClient.View view = ghost != null ? ThroughputClient.view(mc.level, ghost.y()) : ThroughputClient.view(mc.level);
		SubmitNodeCollector out = context.submitNodeCollector();
		PoseStack pose = context.poseStack();
		Vec3 cam = context.levelState().cameraRenderState.pos;

		if (view != null && hand >= 0 && share > 0) {
			Found f = now();
			double x = Scale.blocks(f.cx - NEAR << 5) - cam.x;
			double z = Scale.blocks(f.cz - NEAR << 5) - cam.z;

			for (Ground g : f.sheets) {
				Hologram.sheets(out, pose, x, view.y() + UP - cam.y, z, g.rects, sheet(g.kinds, share), false);
			}

			for (Ground g : f.edges) {
				int kind = Integer.numberOfTrailingZeros(g.kinds);
				Hologram.sheets(out, pose, x, view.y() + UP + (kind + 0.5) * LAYER - cam.y, z, g.rects, argb(kind, EDGE, share), true);
			}

			for (Ring r : f.rings) {
				ring(out, pose, r.x, view.y() + UP, r.z, cam, r.kind, r.reach, r.least, share, false);
			}
		}

		if (ghost != null) {
			SimClient sim = ThroughputClient.any();
			Protos.EntityProto p = sim == null ? null : sim.entity(ghost.proto());

			if (p != null && share > 0) {
				ChunkData.Entity e = new ChunkData.Entity(-1, ghost.proto(), ghost.x(), ghost.z(), ghost.dir(), ghost.quality(), 0);
				arm(out, pose, cam, view, ghost.y(), e, p, ghost.clear() ? Hologram.Tone.CLEAR : Hologram.Tone.BLOCKED, share);
				under(out, pose, cam, view, e, p, false, share);
				areas(out, pose, cam, sim.protos(), ghost.y(), e, p, share);
			}
		} else if (target != null && view != null) {
			looked(mc, out, pose, cam, view, target.entity());
		}
	}

	/** The same for one that stands and is looked at. */
	private static void looked(Minecraft mc, SubmitNodeCollector out, PoseStack pose, Vec3 cam, ThroughputClient.View near, ChunkData.Entity e) {
		Protos.EntityProto p = near.sim().entity(e.proto());

		if (p == null || p.around() == Protos.Around.NONE) {
			return;
		}

		ThroughputClient.View view = mc.hitResult == null ? near : at(mc, near, e);
		arm(out, pose, cam, view, view.y(), e, p, Hologram.Tone.CLEAR, 0.8f);
		under(out, pose, cam, view, e, p, true, 1);

		if (since >= LOOK) {
			areas(out, pose, cam, near.sim().protos(), view.y(), e, p, 1);
		}
	}

	/** In an ordinary world machines stand on several heights: the one on which this is. */
	private static ThroughputClient.View at(Minecraft mc, ThroughputClient.View near, ChunkData.Entity e) {
		int y = (int) Math.floor(mc.hitResult.getLocation().y);

		for (int down = 0; down <= 12; down++) {
			ThroughputClient.View v = ThroughputClient.view(mc.level, y - down);

			if (v != null) {
				ChunkData.Entity there = v.statics().peekAt(v.surface(), e.x() >> 8, e.z() >> 8);

				if (there != null && there.id() == e.id()) {
					return v;
				}
			}
		}

		return near;
	}

	/** How high what stands on a tile is, in blocks. */
	private static float top(ThroughputClient.@Nullable View view, int tx, int tz) {
		ChunkData.Entity e = view == null ? null : view.statics().peekAt(view.surface(), tx, tz);
		Protos.EntityProto p = e == null ? null : view.sim().entity(e.proto());
		return p == null ? 0 : Volume.of(p).natural() ? (float) Volume.of(p).top(e) : Math.max((float) Volume.of(p).top(e), Hologram.top(p));
	}

	private static void arm(SubmitNodeCollector out, PoseStack pose, Vec3 cam, ThroughputClient.@Nullable View view, int y, ChunkData.Entity e, Protos.EntityProto p,
			Hologram.Tone tone, float share) {
		Protos.Around a = p.around();

		if (a.arm() && p.arrow(e.dir()) >= 0) {
			mark(out, pose, cam, view, y, e, a.fromX(), a.fromZ(), Hologram.Mark.LINE, p.arrow(e.dir()), tone, share);
			mark(out, pose, cam, view, y, e, a.toX(), a.toZ(), Hologram.Mark.ARROW, p.arrow(e.dir()), tone, share);
		}
	}

	/** In the middle of the tile, wherever on it the hand goes. */
	private static void mark(SubmitNodeCollector out, PoseStack pose, Vec3 cam, ThroughputClient.@Nullable View view, int y, ChunkData.Entity e, int dx, int dz,
			Hologram.Mark mark, int dir, Hologram.Tone tone, float share) {
		for (int i = e.turns(); i > 0; i--) {
			int was = dx;
			dx = -dz;
			dz = was;
		}

		int tx = e.x() + dx >> 8;
		int tz = e.z() + dz >> 8;
		Hologram.mark(out, pose, Scale.blocks(tx + 0.5) - cam.x, y - cam.y, Scale.blocks(tz + 0.5) - cam.z, top(view, tx, tz), mark, dir, tone, share);
	}

	/** Round all that lies between two ends of one thing, both of them too. */
	private static void under(SubmitNodeCollector out, PoseStack pose, Vec3 cam, ThroughputClient.@Nullable View view, ChunkData.Entity e, Protos.EntityProto p, boolean built,
			float share) {
		if (view == null || !Dive.dives(p)) {
			return;
		}

		ChunkData.Entity o = Dive.other(e, p, built, (tx, tz) -> view.statics().peekAt(view.surface(), tx, tz), view.sim()::entity);

		if (o == null) {
			return;
		}

		float w = Math.abs(o.x() - e.x()) / 256f + 1;
		float d = Math.abs(o.z() - e.z()) / 256f + 1;
		double x = Scale.blocks(Math.min(o.x(), e.x()) >> 8) - cam.x;
		double z = Scale.blocks(Math.min(o.z(), e.z()) >> 8) - cam.z;
		double y = view.y() + UP + LAYER * COLOURS.length - cam.y;
		Hologram.sheets(out, pose, x, y, z, new float[] {0, 0, w, d}, COLOUR_UNDER | (int) (0x40 * share) << 24, true);
		Hologram.sheets(out, pose, x, y + LAYER, z, frame(w, d, 0.1f), COLOUR_UNDER | (int) (0xF0 * share) << 24, true);
	}

	/** Along the inside of the edges of a rectangle. */
	private static float[] frame(float w, float d, float width) {
		return new float[] {0, 0, w, width, 0, d - width, w, d, 0, width, width, d - width, w - width, width, w, d - width};
	}

	/** The tiles an area takes up. */
	record Square(int x0, int z0, int x1, int z1) {
		/** What of it lies round another, or all of it, as rectangles from its corner. */
		float[] around(@Nullable Square in) {
			float w = this.x1 - this.x0;
			float d = this.z1 - this.z0;

			if (in == null) {
				return new float[] {0, 0, w, d};
			}

			float x0 = in.x0 - this.x0;
			float z0 = in.z0 - this.z0;
			float x1 = in.x1 - this.x0;
			float z1 = in.z1 - this.z0;
			return new float[] {0, 0, w, z0, 0, z1, w, d, 0, z0, x0, z1, x1, z0, w, z1};
		}
	}

	private static Square square(Protos protos, ChunkData.Entity e, Protos.Area a) {
		int reach = a.reach(protos.qualities.get(e.quality()));
		// The core goes by whole tiles.
		return new Square(Math.floorDiv(e.x() - reach, 256), Math.floorDiv(e.z() - reach, 256), -Math.floorDiv(-e.x() - reach, 256), -Math.floorDiv(-e.z() - reach, 256));
	}

	/** All that one machine works on. */
	private static void areas(SubmitNodeCollector out, PoseStack pose, Vec3 cam, Protos protos, int y, ChunkData.Entity e, Protos.EntityProto p, float share) {
		List<Protos.Area> all = p.around().areas();
		int kinds = 0;

		for (Protos.Area a : all) {
			double up = y + UP + LAYER * (COLOURS.length + 1.5 + a.kind());

			if (a.kind() == Layout.AREA_RANGE) {
				ring(out, pose, e.x() / 256.0, up - LAYER / 2, e.z() / 256.0, cam, a.kind(), a.reach() / 256f, a.least() / 256f, share, true);
				continue;
			}

			kinds |= 1 << a.kind();
			Square s = square(protos, e, a);
			Hologram.sheets(out, pose, Scale.block(s.x0) - cam.x, up - cam.y, Scale.block(s.z0) - cam.z, frame(s.x1 - s.x0, s.z1 - s.z0, WIDTH), argb(a.kind(), EDGE, share), true);
		}

		// All have the same middle, so each lies inside the next larger one. From the smallest outwards, no two sheets over one another.
		Square in = null;

		while (kinds != 0) {
			Square next = null;
			int kind = 0;

			for (Protos.Area a : all) {
				if ((kinds >> a.kind() & 1) != 0) {
					Square s = square(protos, e, a);

					if (next == null || s.x1 - s.x0 < next.x1 - next.x0) {
						next = s;
						kind = a.kind();
					}
				}
			}

			Hologram.sheets(out, pose, Scale.block(next.x0) - cam.x, y + UP + LAYER * (COLOURS.length + 1) - cam.y, Scale.block(next.z0) - cam.z, next.around(in), sheet(kinds, share), false);
			kinds &= ~(1 << kind);
			in = next;
		}
	}

	private static void ring(SubmitNodeCollector out, PoseStack pose, double tx, double y, double tz, Vec3 cam, int kind, float reach, float least, float share, boolean filled) {
		double x = Scale.blocks(tx) - cam.x;
		double z = Scale.blocks(tz) - cam.z;

		if (filled) {
			Hologram.ring(out, pose, x, y - cam.y, z, least, reach, argb(kind, SHEET, share), false);
		}

		Hologram.ring(out, pose, x, y + LAYER / 2 - cam.y, z, reach - WIDTH, reach, argb(kind, EDGE, share), true);

		if (least > 0) {
			Hologram.ring(out, pose, x, y + LAYER / 2 - cam.y, z, least, least + WIDTH, argb(kind, EDGE, share), true);
		}
	}

	/** For tests: what is shown now of the ground that others work on, as kind and number of tiles, and how many rings. */
	static int[] shown() {
		int[] out = new int[COLOURS.length];
		Found f = now();

		for (Ground g : f.sheets) {
			for (int k = 0; k < out.length; k++) {
				for (int i = 0; i < g.rects.length && (g.kinds >> k & 1) != 0; i += 4) {
					out[k] += (int) ((g.rects[i + 2] - g.rects[i]) * (g.rects[i + 3] - g.rects[i + 1]));
				}
			}
		}

		out[Layout.AREA_RANGE] += f.rings.size();
		return out;
	}
}
