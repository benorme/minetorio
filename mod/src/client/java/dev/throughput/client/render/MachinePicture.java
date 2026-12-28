package dev.throughput.client.render;

import com.mojang.blaze3d.vertex.PoseStack;
import com.mojang.blaze3d.vertex.VertexConsumer;
import dev.throughput.mixin.client.GuiGraphicsAccessor;
import dev.throughput.nat.ChunkData;
import dev.throughput.nat.Protos;
import net.fabricmc.fabric.api.client.rendering.v1.PictureInPictureRendererRegistry;
import net.minecraft.client.gui.GuiGraphicsExtractor;
import net.minecraft.client.gui.navigation.ScreenRectangle;
import net.minecraft.client.gui.render.pip.PictureInPictureRenderer;
import net.minecraft.client.renderer.SubmitNodeCollector;
import net.minecraft.client.renderer.rendertype.RenderTypes;
import net.minecraft.client.renderer.state.gui.pip.PictureInPictureRenderState;
import org.joml.Matrix4f;
import org.joml.Quaternionf;
import org.joml.Vector3f;
import org.jspecify.annotations.Nullable;

/** A machine on a screen, moving as it does in the world, always seen from the same side. */
public final class MachinePicture extends PictureInPictureRenderer<MachinePicture.State> {
	/** From above, and a little from the left. */
	private static final Quaternionf VIEW = new Quaternionf().rotateZ((float) Math.PI).rotateX((float) Math.toRadians(-32)).rotateY((float) Math.toRadians(32));
	private static final int FULL_LIGHT = 0xF000F0;
	/** Of the picture, left free around the machine. */
	private static final float MARGIN = 0.08f;

	/** Bounds of a machine as it is seen, which only grow, so that an arm's swing does not shake the picture. */
	private static final class Extent {
		final int entity;
		final int dir;
		final BakedTpModel model;
		final float[] from = {Float.MAX_VALUE, Float.MAX_VALUE, Float.MAX_VALUE};
		final float[] to = {-Float.MAX_VALUE, -Float.MAX_VALUE, -Float.MAX_VALUE};

		Extent(int entity, int dir, BakedTpModel model) {
			this.entity = entity;
			this.dir = dir;
			this.model = model;
		}

		void add(Vector3f p) {
			for (int i = 0; i < 3; i++) {
				this.from[i] = Math.min(this.from[i], p.get(i));
				this.to[i] = Math.max(this.to[i], p.get(i));
			}
		}

		float middle(int i) {
			return (this.from[i] + this.to[i]) / 2;
		}
	}

	private static @Nullable Extent extent;

	record State(int x0, int y0, int x1, int y1, float scale, float midX, float midY, float midZ, DynamicRenderer.Look look, @Nullable ScreenRectangle bounds)
			implements PictureInPictureRenderState {
		@Override
		public @Nullable ScreenRectangle scissorArea() {
			return null;
		}
	}

	public static void register() {
		PictureInPictureRendererRegistry.register(c -> new MachinePicture());
	}

	/** Shows it in the middle of a part of the screen, as large as it fits. */
	public static void show(GuiGraphicsExtractor g, int x, int y, int w, int h, Protos p, ChunkData.Entity e) {
		Protos.EntityProto proto = p.entity(e.proto());
		BakedTpModel model = proto == null ? null : Models.current().get(proto);

		if (model == null) {
			return;
		}

		DynamicRenderer.Look look = DynamicRenderer.INSTANCE.look(e, model);

		if (extent == null || extent.entity != e.id() || extent.dir != e.dir() || extent.model != model) {
			extent = new Extent(e.id(), e.dir(), model);
		}

		Extent all = extent;
		each(look, (piece, part) -> {
			Vector3f v = new Vector3f();

			for (BakedTpModel.BakedQuad q : piece.quads()) {
				for (int k = 0; k < 12; k += 3) {
					all.add(VIEW.transform(part.transformPosition(q.pos()[k], q.pos()[k + 1], q.pos()[k + 2], v)));
				}
			}
		});

		if (all.from[0] > all.to[0]) {
			return;
		}

		float scale = Math.min(w / (all.to[0] - all.from[0]), h / (all.to[1] - all.from[1])) * (1 - 2 * MARGIN);
		((GuiGraphicsAccessor) g).throughput$state().addPicturesInPictureState(new State(x, y, x + w, y + h, scale, all.middle(0), all.middle(1), all.middle(2), look,
				new ScreenRectangle(x, y, w, h)));
	}

	private interface Each {
		void of(BakedTpModel.Piece piece, Matrix4f part);
	}

	private static void each(DynamicRenderer.Look look, Each each) {
		for (BakedTpModel.Piece piece : look.model().pieces()) {
			if (TpModel.visible(piece.of().shapes(), look.shape())) {
				float[] m = look.parts();
				int o = piece.part() * 12;
				each.of(piece, new Matrix4f(m[o], m[o + 4], m[o + 8], 0, m[o + 1], m[o + 5], m[o + 9], 0, m[o + 2], m[o + 6], m[o + 10], 0, m[o + 3], m[o + 7], m[o + 11], 1));
			}
		}
	}

	@Override
	public Class<State> getRenderStateClass() {
		return State.class;
	}

	@Override
	protected float getTranslateY(int height, int guiScale) {
		return height / 2.0F;
	}

	@Override
	protected String getTextureLabel() {
		return "machine";
	}

	@Override
	protected void renderToTexture(State s, PoseStack pose, SubmitNodeCollector out) {
		pose.translate(-s.midX, -s.midY, -s.midZ);
		pose.rotate(VIEW);
		out.submitCustomGeometry(pose, RenderTypes.cutoutMovingBlock(), (at, buffer) -> draw(s.look, at, buffer, false));
		out.submitCustomGeometry(pose, RenderTypes.translucentMovingBlock(), (at, buffer) -> draw(s.look, at, buffer, true));
	}

	private static void draw(DynamicRenderer.Look look, PoseStack.Pose at, VertexConsumer out, boolean glass) {
		Vector3f v = new Vector3f();
		Vector3f n = new Vector3f();
		each(look, (piece, part) -> {
			float bright = Math.min(look.works() ? 1 : piece.of().idle(), look.powered() ? 1 : piece.of().unpowered());

			for (BakedTpModel.BakedQuad q : piece.quads()) {
				if (q.glass() != glass || bright <= 0) {
					continue;
				}

				float shade = bright * (q.glow() ? 1 : shade(part.transformDirection(normal(q.pos(), n))));

				for (int k = 0; k < 4; k++) {
					part.transformPosition(q.pos()[k * 3], q.pos()[k * 3 + 1], q.pos()[k * 3 + 2], v);
					out.addVertex(at, v.x, v.y, v.z).setColor(q.color(k, shade)).setUv(q.uv()[k * 2], q.uv()[k * 2 + 1]).setLight(FULL_LIGHT);
				}
			}
		});
	}

	private static Vector3f normal(float[] p, Vector3f to) {
		Vector3f down = new Vector3f(p[3] - p[0], p[4] - p[1], p[5] - p[2]);
		return down.cross(p[9] - p[0], p[10] - p[1], p[11] - p[2], to).normalize();
	}

	/** What the game gives a face that looks this way: full from above, less from the side. */
	private static float shade(Vector3f n) {
		return n.y > 0 ? 0.7f + 0.3f * n.y - 0.1f * Math.abs(n.x) : 0.7f + 0.2f * n.y - 0.1f * Math.abs(n.x);
	}
}
