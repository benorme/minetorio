package dev.throughput.client.render;

import com.mojang.blaze3d.vertex.PoseStack;
import com.mojang.blaze3d.vertex.VertexConsumer;
import dev.throughput.client.CopySettings;
import dev.throughput.client.SimClient;
import dev.throughput.client.ThroughputClient;
import dev.throughput.client.Wiring;
import dev.throughput.nat.ChunkData;
import dev.throughput.nat.Layout;
import dev.throughput.nat.Protos;
import dev.throughput.nat.WirePlaces;
import dev.throughput.world.Scale;
import dev.throughput.world.Surfaces;
import java.util.ArrayList;
import java.util.List;
import net.fabricmc.fabric.api.client.rendering.v1.level.LevelSubmitContext;
import net.minecraft.client.Minecraft;
import net.minecraft.client.renderer.SubmitNodeCollector;
import net.minecraft.client.renderer.rendertype.RenderTypes;
import net.minecraft.client.renderer.texture.OverlayTexture;
import net.minecraft.client.renderer.texture.TextureAtlas;
import net.minecraft.client.renderer.texture.TextureAtlasSprite;
import net.minecraft.util.LightCoordsUtil;
import net.minecraft.world.phys.HitResult;
import net.minecraft.world.phys.Vec3;
import net.minecraft.world.phys.shapes.Shapes;
import org.joml.Matrix4f;
import org.joml.Vector3f;
import org.jspecify.annotations.Nullable;

/**
 * What one sees while settings are copied ({@link CopySettings}), and while a wire is in hand ({@link Wiring}): the end pointed at and the one chosen, the wires of this kind that hang at
 * them, the new one from the one end to the crosshair, broken where it cannot be or is to be cut, and on the ground how far it goes. What stands
 * in the way hides none of it, only makes it fainter. A handful of lines each frame, whatever the factory. Render thread.
 */
public final class WireGuide {
	private static final int PIECES = 16;
	/** Half as wide as it is drawn: in blocks, and no less than this share of its distance, or it would be lost far off. */
	private static final double HALF = 0.03;
	private static final double LEAST = 0.0022;
	/** Where the wire ends that has no end yet, along the look, in blocks. */
	private static final double BEFORE = 4;
	/** Wires of one kind at one machine that are shown bright. */
	private static final int MOST = 64;
	private static final int FAINT = 0x60;
	private static final int THROUGH = 2;
	private static final int SOURCE = 0xFFFFD24A;
	private static final int GIVEN = 0xFF58F070;

	private WireGuide() {
	}

	private static int color(Wiring.Kind kind) {
		return switch (kind) {
		case COPPER -> 0xFFB066;
		case RED -> 0xFF5040;
		case GREEN -> 0x58F070;
		};
	}

	/** A line to draw: its points in the world, colour with alpha, and whether it is broken. */
	private record Line(double[][] at, int argb, boolean broken) {
	}

	/** The machine settings are taken from, those they have been given to, and what the one pointed at would do with them. */
	private static void copying(LevelSubmitContext context, SimClient sim, Vec3 cam) {
		CopySettings.Mark from = CopySettings.from();
		CopySettings.Mark at = CopySettings.at();
		boolean has = false;

		for (CopySettings.Mark m : CopySettings.given()) {
			whole(context, cam, sim, m, GIVEN);
			has |= at != null && at.entity().id() == m.entity().id();
		}

		if (from != null) {
			whole(context, cam, sim, from, SOURCE);
		}

		if (at != null && !has && CopySettings.takes() != null && (from == null || from.entity().id() != at.entity().id())) {
			whole(context, cam, sim, at, CopySettings.takes() == SimClient.Copies.SOMETHING ? 0xFFFFFFFF : 0xB0909090);
		}
	}

	private static void whole(LevelSubmitContext context, Vec3 cam, SimClient sim, CopySettings.Mark m, int argb) {
		Protos.EntityProto p = sim.entity(m.entity().proto());

		if (p != null) {
			int w = m.entity().width(p) * Layout.FX;
			int d = m.entity().depth(p) * Layout.FX;
			box(context, cam, sim, m.entity(), new WirePlaces.Place(0, 0, 0, m.entity().x() - w / 2, m.entity().z() - d / 2, w, d), m.y(), argb);
		}
	}

	public static void submit(LevelSubmitContext context) {
		Minecraft mc = Minecraft.getInstance();

		if (CopySettings.holding() && ThroughputClient.any() != null) {
			copying(context, ThroughputClient.any(), context.levelState().cameraRenderState.pos);
		}

		Wiring.Kind kind = Wiring.kind();
		ThroughputClient.View near = ThroughputClient.view(mc.level);

		if (kind == null || near == null || mc.player == null) {
			return;
		}

		int color = color(kind);
		Vec3 cam = context.levelState().cameraRenderState.pos;
		Wiring.End from = Wiring.from();
		Wiring.At at = Wiring.at();
		WirePlaces.Place place = Wiring.place();
		Wiring.Deed deed = Wiring.deed();
		List<Line> lines = new ArrayList<>();

		if (from != null) {
			WirePlaces span = Wiring.span();
			hanging(lines, near, from.entity(), from.surface(), from.y(), kind, color);

			if (span != null) {
				box(context, cam, near.sim(), from.entity(), span.side(from.side()), from.y(), color | 0xFF000000);
				reach(lines, near.sim(), from, kind, span, color);
			}
		}

		if (at != null && at.entity() != null && place != null) {
			if (from == null || from.entity().id() != at.entity().id()) {
				hanging(lines, near, at.entity(), at.surface(), at.y(), kind, color);
			}

			box(context, cam, near.sim(), at.entity(), place, at.y(), deed == Wiring.Deed.TOO_FAR || deed == Wiring.Deed.REFUSED ? 0xB0909090 : color | 0xFF000000);
		}

		if (from != null) {
			boolean ends = place != null && deed != Wiring.Deed.SAME && deed != Wiring.Deed.REFUSED;
			double[] b = ends ? meets(near.sim(), at.entity(), place.side(), kind, at.y(), from.entity().x() * Scale.FX, from.entity().z() * Scale.FX) : loose(mc, context, cam);
			double[] a = b == null ? null : meets(near.sim(), from.entity(), from.side(), kind, from.y(), ends ? at.entity().x() * Scale.FX : b[0], ends ? at.entity().z() * Scale.FX : b[2]);

			if (a != null && b != null) {
				boolean broken = deed == Wiring.Deed.TOO_FAR || deed == Wiring.Deed.CUT;
				int argb = deed == Wiring.Deed.TOO_FAR ? 0xFF909090 : deed == Wiring.Deed.CUT ? 0xFFFFFFFF : color | 0xFF000000;
				lines.add(new Line(sag(a, b, kind, from.y()), argb, broken));
			}
		}

		if (!lines.isEmpty()) {
			draw(context.submitNodeCollector(), context.poseStack(), cam, lines);
		}
	}

	private static double @Nullable [] meets(SimClient sim, ChunkData.Entity e, int side, Wiring.Kind kind, int y, double tx, double tz) {
		Protos.EntityProto p = sim.entity(e.proto());
		return p == null ? null : Wires.meets(e, p, side, kind.code, Models.current(), y, tx, tz);
	}

	/** The end in the player's hand: where they look, if there is something near, or else before them. */
	private static double[] loose(Minecraft mc, LevelSubmitContext context, Vec3 cam) {
		Vec3 look = mc.player.getViewVector(mc.getDeltaTracker().getGameTimeDeltaPartialTick(true));
		HitResult hit = mc.hitResult;
		double far = hit == null || hit.getType() == HitResult.Type.MISS ? BEFORE : Math.max(1, hit.getLocation().distanceTo(cam));
		return new double[] {cam.x + look.x * far, cam.y + look.y * far, cam.z + look.z * far};
	}

	private static void box(LevelSubmitContext context, Vec3 cam, SimClient sim, ChunkData.Entity e, WirePlaces.@Nullable Place p, int y, int argb) {
		Protos.EntityProto proto = sim.entity(e.proto());

		if (p == null || proto == null) {
			return;
		}

		PoseStack pose = context.poseStack();
		pose.pushPose();
		pose.translate(p.x() * Scale.FX - cam.x, y - cam.y, p.z() * Scale.FX - cam.z);
		context.submitNodeCollector().submitShapeOutline(pose, Shapes.box(0, 0.02, 0, p.w() * Scale.FX, Hologram.top(proto) + 0.05, p.d() * Scale.FX),
				RenderTypes.lines(), argb, 3, true);
		pose.popPose();
	}

	/** The wires of this kind that a machine has already. */
	private static void hanging(List<Line> out, ThroughputClient.View near, ChunkData.Entity e, int surface, int y, Wiring.Kind kind, int color) {
		Protos.EntityProto p = near.sim().entity(e.proto());
		SimClient.Statics s = p == null ? null : near.statics().peek(surface, e.x() >> 13, e.z() >> 13);
		int n = 0;

		for (ChunkData.Wire w : s == null ? new ChunkData.Wire[0] : s.wires()) {
			if (w.colour() == kind.code && (w.a() == e.id() || w.b() == e.id()) && n++ < MOST) {
				ChunkData.Entity a = near.statics().peekAt(surface, w.ax() >> 8, w.az() >> 8);
				ChunkData.Entity b = near.statics().peekAt(surface, w.bx() >> 8, w.bz() >> 8);
				double[] from = a == null || a.id() != w.a() ? null : meets(near.sim(), a, w.aSide(), kind, y, w.bx() * Scale.FX, w.bz() * Scale.FX);
				double[] to = b == null || b.id() != w.b() ? null : meets(near.sim(), b, w.bSide(), kind, y, w.ax() * Scale.FX, w.az() * Scale.FX);

				if (from != null && to != null) {
					out.add(new Line(sag(from, to, kind, y), color | 0xD0000000, false));
				}
			}
		}
	}

	/** On the ground, how far a wire goes: a circle round the middle of a pole for other poles, and a line round the edges for all else. */
	private static void reach(List<Line> out, SimClient sim, Wiring.End from, Wiring.Kind kind, WirePlaces span, int color) {
		ChunkData.Entity e = from.entity();
		Protos.EntityProto p = sim.entity(e.proto());

		if (p == null) {
			return;
		}

		double x = e.x() * Scale.FX;
		double z = e.z() * Scale.FX;
		double y = from.y() + 0.04;
		boolean pole = p.entityClass() == Layout.CLASS_POLE;
		double to = span.toRest() * Scale.FX;

		if (pole) {
			out.add(new Line(round(x, y, z, 0, 0, span.toPoles() * Scale.FX), color | 0x90000000, false));
		} else if (kind == Wiring.Kind.COPPER) {
			to = span.toPoles() * Scale.FX;
		}

		if (to > 0 && (!pole || kind != Wiring.Kind.COPPER)) {
			out.add(new Line(round(x, y, z, Scale.blocks(e.width(p)) / 2, Scale.blocks(e.depth(p)) / 2, to), color | 0x90000000, false));
		}
	}

	/** All that is as far as {@code far} from a rectangle, which may be a point: straight along its sides and round at its corners. */
	static double[][] round(double x, double y, double z, double w, double d, double far) {
		int quarter = 16;
		double[][] out = new double[4 * (quarter + 1) + 1][];

		for (int i = 0; i < out.length - 1; i++) {
			int k = i / (quarter + 1);
			double turn = (k + i % (quarter + 1) / (double) quarter) * Math.PI / 2;
			out[i] = new double[] {x + (k == 0 || k == 3 ? w : -w) + Math.cos(turn) * far, y, z + (k < 2 ? d : -d) + Math.sin(turn) * far};
		}

		out[out.length - 1] = out[0];
		return out;
	}

	private static double[][] sag(double[] a, double[] b, Wiring.Kind kind, int y) {
		double sag = Wires.sag(a, b, kind.code, y);
		double[][] out = new double[PIECES + 1][];

		for (int i = 0; i <= PIECES; i++) {
			out[i] = Wires.point(a, b, sag, i / (double) PIECES);
		}

		return out;
	}

	private static void draw(SubmitNodeCollector out, PoseStack pose, Vec3 cam, List<Line> lines) {
		TextureAtlasSprite plain = Models.current().plain();
		out.submitCustomGeometry(pose, RenderTypes.entityTranslucentEmissive(TextureAtlas.LOCATION_BLOCKS), (at, to) -> put(at.pose(), to, plain, cam, lines, 0xFF));
		// Over what stands before them they show through, as a name does.
		out.order(THROUGH).submitCustomGeometry(pose, RenderTypes.textSeeThrough(TextureAtlas.LOCATION_BLOCKS), (at, to) -> put(at.pose(), to, plain, cam, lines, FAINT));
	}

	/** Flat bands that face the eye. */
	private static void put(Matrix4f pose, VertexConsumer to, TextureAtlasSprite plain, Vec3 cam, List<Line> lines, int share) {
		Vector3f v = new Vector3f();
		float u = (plain.getU0() + plain.getU1()) / 2;
		float t = (plain.getV0() + plain.getV1()) / 2;

		for (Line l : lines) {
			int argb = l.argb & 0xFFFFFF | (l.argb >>> 24) * share / 255 << 24;

			for (int i = 0; i + 1 < l.at.length; i++) {
				if (l.broken && (i & 1) == 1) {
					continue;
				}

				Vec3 a = new Vec3(l.at[i][0], l.at[i][1], l.at[i][2]).subtract(cam);
				Vec3 b = new Vec3(l.at[i + 1][0], l.at[i + 1][1], l.at[i + 1][2]).subtract(cam);
				Vec3 across = b.subtract(a).cross(a.add(b)).normalize();
				Vec3 wa = across.scale(Math.max(HALF, a.length() * LEAST));
				Vec3 wb = across.scale(Math.max(HALF, b.length() * LEAST));

				for (Vec3 c : new Vec3[] {a.subtract(wa), b.subtract(wb), b.add(wb), a.add(wa)}) {
					pose.transformPosition((float) c.x, (float) c.y, (float) c.z, v);
					to.addVertex(v.x, v.y, v.z, argb, u, t, OverlayTexture.NO_OVERLAY, LightCoordsUtil.FULL_BRIGHT, 0, 1, 0);
				}
			}
		}
	}
}
