package dev.throughput.client.render;

import com.mojang.blaze3d.vertex.PoseStack;
import com.mojang.blaze3d.vertex.VertexConsumer;
import dev.throughput.client.SimClient;
import dev.throughput.client.SimFrame;
import dev.throughput.client.ThroughputClient;
import dev.throughput.nat.ChunkData;
import dev.throughput.nat.Layout;
import dev.throughput.nat.Protos;
import dev.throughput.world.Surfaces;
import it.unimi.dsi.fastutil.ints.Int2ObjectOpenHashMap;
import java.util.ArrayList;
import java.util.List;
import net.fabricmc.fabric.api.client.rendering.v1.level.LevelSubmitContext;
import net.minecraft.client.Minecraft;
import net.minecraft.client.multiplayer.ClientLevel;
import net.minecraft.client.renderer.Sheets;
import net.minecraft.client.renderer.culling.Frustum;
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
 * Everything that moves, written afresh each frame from the core's frame
 * buffer. Two batches in all: item sprites and moving machine parts.
 */
public final class DynamicRenderer {
	public static final DynamicRenderer INSTANCE = new DynamicRenderer();

	private static final ChunkData.Entity[] NONE = {};
	private static final float FX = 1f / 256;
	private static final float ITEM_HALF = 0.19f;
	/** Belt decks of all our models, and a hair, so items do not share their plane. */
	private static final double DECK = Surfaces.PART_Y + 4 / 16.0 + 0.01;

	/** An entity near the camera that has moving parts, and its pose. */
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
		int item = -1;
		float aim;
		float travel;
		boolean visible;
		boolean spins;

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
				this.work = before.work;
			}

			// Arms and rods reach past the footprint, by up to their extension.
			double r = Math.max(model.model.w(), model.model.h()) / 2.0 + model.model.restExt();
			double x = entity.x() * (double) FX;
			double z = entity.z() * (double) FX;
			this.bounds = new AABB(x - r, Surfaces.PART_Y, z - r, x + r, Surfaces.PART_Y + 5, z + r);
		}

		/** Like {@link #feed}, for the arm's length. Call it first: that one moves the tick on. */
		void reach(long now, float next, float ahead) {
			if (now != this.tick) {
				long ticks = now - this.tick;
				this.extDelta = this.tick >= 0 && ticks > 0 && ticks < 8 ? (next - this.extValue) / ticks : 0;
				this.extValue = next;
			}

			this.ext = this.extValue + this.extDelta * ahead;
		}

		/** Follows a wrapping counter and remembers its last step per tick. */
		float feed(long now, int next, int mask, float ahead) {
			if (now != this.tick) {
				int step = (next - this.value) & mask;
				step = step > mask / 2 ? step - mask - 1 : step;
				long ticks = now - this.tick;
				// A gap means it was out of view: start again without a jump.
				this.delta = this.tick >= 0 && ticks > 0 && ticks < 8 ? (int) (step / ticks) : 0;
				this.value = next;
				this.tick = now;
			}

			return this.value + this.delta * ahead;
		}
	}

	private final Int2ObjectOpenHashMap<Live> byId = new Int2ObjectOpenHashMap<>();
	private List<Live> live = List.of();
	private ThroughputClient.@Nullable View indexedView;
	private @Nullable Models indexedModels;
	private int indexedVersion;
	private int indexedX;
	private int indexedZ;

	private final BlockPos.MutableBlockPos lightPos = new BlockPos.MutableBlockPos();
	private final Vector3f corner = new Vector3f();
	private final Vector3f normal = new Vector3f();
	private Matrix4f[] world = new Matrix4f[0];

	private int lightX = Integer.MIN_VALUE;
	private int lightZ;
	private int light;
	private double lastTime;

	/** Longest spent since last asked: finding entities, reading the frame, drawing. For measurements. */
	private final long[] worst = new long[3];
	private long frameNanos;
	private int frameVertices;
	private double avgNanos;
	private int vertices;

	private DynamicRenderer() {
	}

	/** Vertices written last frame. */
	public int vertices() {
		return this.vertices;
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

	public void submit(LevelSubmitContext context) {
		ClientLevel level = Minecraft.getInstance().level;
		ThroughputClient.View view = ThroughputClient.view(level);

		if (view == null) {
			this.vertices = 0;
			return;
		}

		// Close out the previous frame's measurement.
		this.vertices = this.frameVertices;
		this.avgNanos += (this.frameNanos - this.avgNanos) * 0.05;
		this.frameVertices = 0;

		long start = System.nanoTime();
		Vec3 cam = context.levelState().cameraRenderState.pos;
		Frustum frustum = context.levelState().cameraRenderState.cullFrustum;
		int cx = (int) Math.floor(cam.x) >> 5;
		int cz = (int) Math.floor(cam.z) >> 5;
		int near = near(cam.y);
		view.sim().setView(view.surface(), cx, cz, near, near);
		index(view, cx, cz);
		long indexed = System.nanoTime();
		SimFrame frame = view.sim().frame();
		this.worst[0] = Math.max(this.worst[0], indexed - start);
		this.worst[1] = Math.max(this.worst[1], System.nanoTime() - indexed);
		// Never run ahead by more than two ticks: a stalled sim should look stalled.
		float ahead = (float) Math.clamp(view.sim().simTime() - frame.tick(), 0, 2);
		boolean holding = pose(frame, ahead);
		boolean moving = false;

		for (Live l : this.live) {
			l.visible = frustum.isVisible(l.bounds) && level.hasChunk(l.entity.x() >> 12, l.entity.z() >> 12);
			l.spins = l.bounds.distanceToSqr(cam) < RenderConfig.SPIN_DISTANCE * RenderConfig.SPIN_DISTANCE;
			moving |= l.visible;

			if (l.visible) {
				l.aim = frame.aim(l.entity.id()) - l.entity.dir() / 16f;
				l.travel = frame.travel(l.entity.id());
			}
		}

		this.lightX = Integer.MIN_VALUE;
		this.frameNanos = System.nanoTime() - start;

		if (frame.items() > 0 || holding) {
			TextureAtlasSprite[] icons = ItemIcons.of(view.sim().items());
			context.submitNodeCollector().submitCustomGeometry(context.poseStack(), Sheets.cutoutItemSheet(), (pose, out) -> timed(() -> {
				items(pose, out, level, frame, icons, frustum, cam, ahead);
				heldItems(pose, out, level, icons, cam);
			}));
		}

		if (moving) {
			context.submitNodeCollector().submitCustomGeometry(context.poseStack(), Sheets.cutoutBlockItemSheet(), (pose, out) -> timed(() -> {
				for (Live l : this.live) {
					if (l.visible) {
						draw(pose, out, level, l, cam);
					}
				}
			}));
		}
	}

	/** No more chunks than the camera can be within drawing distance of, so the core prepares nothing in vain. */
	private static int near(double y) {
		double up = Math.max(0, y - DECK);
		double reach = Math.sqrt(Math.max(0, RenderConfig.ITEM_DISTANCE * RenderConfig.ITEM_DISTANCE - up * up));
		return Math.min(RenderConfig.NEAR_CHUNKS, (int) Math.ceil(reach / 32));
	}

	private void timed(Runnable r) {
		long start = System.nanoTime();
		r.run();
		long spent = System.nanoTime() - start;
		this.frameNanos += spent;
		this.worst[2] = Math.max(this.worst[2], spent);
	}

	/** Finds the entities with moving parts again, when any of them may have changed. */
	private void index(ThroughputClient.View view, int cx, int cz) {
		Models models = Models.current();
		int version = view.statics().version();

		if (this.indexedView == view && this.indexedModels == models && this.indexedVersion == version && this.indexedX == cx
				&& this.indexedZ == cz) {
			return;
		}

		Int2ObjectOpenHashMap<Live> before = this.indexedView == view ? this.byId.clone() : new Int2ObjectOpenHashMap<>();
		this.byId.clear();
		this.live = new ArrayList<>();

		for (int z = cz - RenderConfig.NEAR_CHUNKS; z <= cz + RenderConfig.NEAR_CHUNKS; z++) {
			for (int x = cx - RenderConfig.NEAR_CHUNKS; x <= cx + RenderConfig.NEAR_CHUNKS; x++) {
				SimClient.Statics statics = view.statics().peek(view.surface(), x, z);

				// Those still being fetched change the version when they arrive.
				for (ChunkData.Entity e : statics == null ? NONE : statics.entities()) {
					Protos.EntityProto p = view.sim().entity(e.proto());

					if (p != null && models.get(p).hasDynamic && !this.byId.containsKey(e.id())) {
						Live l = new Live(e, models.get(p), before.get(e.id()));
						this.byId.put(e.id(), l);
						this.live.add(l);
					}
				}
			}
		}

		this.indexedView = view;
		this.indexedModels = models;
		this.indexedVersion = version;
		this.indexedX = cx;
		this.indexedZ = cz;
	}

	/**
	 * Takes poses from the frame. Entities it says nothing of keep their last, so
	 * no machine is ever missing its moving parts. True if any arm holds an item.
	 */
	private boolean pose(SimFrame f, float ahead) {
		double now = f.tick() + ahead;
		float seconds = (float) Math.clamp((now - this.lastTime) / 60, 0, 0.25);
		boolean holding = false;
		this.lastTime = now;

		for (int i = 0, n = f.arms(); i < n; i++) {
			Live l = this.byId.get(f.armEntity(i));

			if (l != null) {
				// One that rests must not creep on with the speed it came in at.
				boolean rests = f.armState(i) == Layout.ARM_AT_PICKUP || f.armState(i) == Layout.ARM_AT_DROP;
				l.reach(f.tick(), f.armExt(i) * FX, rests ? 0 : ahead);
				l.turn = (l.feed(f.tick(), f.armRot(i), 0xFFFF, rests ? 0 : ahead) - l.entity.dir() * 4096) / 65536f;
				l.item = f.armItem(i);
				holding = true;
			}
		}

		for (int i = 0, n = f.anims(); i < n; i++) {
			Live l = this.byId.get(f.animEntity(i));

			if (l != null) {
				l.progress = Math.clamp(l.feed(f.tick(), f.animProgress(i), 0xFF, ahead) / 255f, 0, 1);
				l.work += f.animState(i) != 0 ? seconds * f.animPower(i) / 255 : 0;
			}
		}

		return holding;
	}

	/** Negative where no chunk is loaded. Items come in belt order, so remembering one tile saves most lookups. */
	private int light(ClientLevel level, double x, double z) {
		int bx = (int) Math.floor(x);
		int bz = (int) Math.floor(z);

		if (bx != this.lightX || bz != this.lightZ) {
			this.lightX = bx;
			this.lightZ = bz;
			// Nothing may hang in the air over ground that has not arrived.
			this.light = level.hasChunk(bx >> 4, bz >> 4) ? LightCoordsUtil.getLightCoords(level, this.lightPos.set(bx, Surfaces.PART_Y, bz)) : -1;
		}

		return this.light;
	}

	private void sprite(PoseStack.Pose pose, VertexConsumer out, TextureAtlasSprite s, float x, float y, float z, float half, int light) {
		float x0 = x - half;
		float x1 = x + half;
		float z0 = z - half;
		float z1 = z + half;
		vertex(pose, out, x0, y, z0, s.getU0(), s.getV0(), light);
		vertex(pose, out, x0, y, z1, s.getU0(), s.getV1(), light);
		vertex(pose, out, x1, y, z1, s.getU1(), s.getV1(), light);
		vertex(pose, out, x1, y, z0, s.getU1(), s.getV0(), light);
		this.frameVertices += 4;
	}

	/** Items dwindle to nothing over the last stretch instead of vanishing at once. */
	private static float shrunk(double d2) {
		return ITEM_HALF * (float) ((RenderConfig.ITEM_DISTANCE - Math.sqrt(d2)) / (RenderConfig.ITEM_DISTANCE - RenderConfig.ITEM_FULL));
	}

	private void vertex(PoseStack.Pose pose, VertexConsumer out, float x, float y, float z, float u, float v, int light) {
		pose.pose().transformPosition(x, y, z, this.corner);
		out.addVertex(this.corner.x, this.corner.y, this.corner.z, -1, u, v, OverlayTexture.NO_OVERLAY, light, 0, 1, 0);
	}

	private void items(PoseStack.Pose pose, VertexConsumer out, ClientLevel level, SimFrame f, TextureAtlasSprite[] icons, Frustum frustum,
			Vec3 cam, float ahead) {
		double dy = DECK - cam.y;
		double far = RenderConfig.ITEM_DISTANCE * RenderConfig.ITEM_DISTANCE;
		double close = RenderConfig.ITEM_FULL * RenderConfig.ITEM_FULL;

		for (int i = 0, n = f.items(); i < n; i++) {
			int id = f.itemId(i);

			if (id >= icons.length) {
				continue;
			}

			// Subtract in double: far from the origin a float loses sub-pixels.
			double x = (f.itemX(i) + f.itemVx(i) * ahead) * (double) FX;
			double z = (f.itemZ(i) + f.itemVz(i) * ahead) * (double) FX;

			double dx = x - cam.x;
			double dz = z - cam.z;

			double d2 = dx * dx + dy * dy + dz * dz;

			if (d2 < far && frustum.pointInFrustum(x, DECK, z) && light(level, x, z) >= 0) {
				sprite(pose, out, icons[id], (float) (x - cam.x), (float) (DECK - cam.y), (float) (z - cam.z), d2 < close ? ITEM_HALF : shrunk(d2), light(level, x, z));
			}
		}
	}

	private void heldItems(PoseStack.Pose pose, VertexConsumer out, ClientLevel level, TextureAtlasSprite[] icons, Vec3 cam) {
		for (Live l : this.live) {
			TpModel.Hand hand = l.model.model.hand();

			if (l.visible && hand != null && l.item >= 0 && l.item < icons.length) {
				transforms(l, cam);
				Vector3f p = this.world[hand.part()].transformPosition(hand.pos()[0] / 16, hand.pos()[1] / 16, hand.pos()[2] / 16,
						this.normal);
				sprite(pose, out, icons[l.item], p.x, p.y, p.z, ITEM_HALF, light(level, l.entity.x() * (double) FX, l.entity.z() * (double) FX));
			}
		}
	}

	/** Fills {@link #world} with each part's transform, camera-relative, in blocks. */
	private void transforms(Live l, Vec3 cam) {
		TpModel m = l.model.model;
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

			if (!p.dynamic()) {
				continue;
			}

			if (p.parent() >= 0 && parts.get(p.parent()).dynamic()) {
				t.set(this.world[p.parent()]);
			} else {
				t.translation((float) (l.entity.x() * (double) FX - cam.x), (float) (Surfaces.PART_Y - cam.y),
						(float) (l.entity.z() * (double) FX - cam.z)).rotateY((float) (-Math.PI / 8) * l.entity.dir())
						.translate(-m.w() / 2f, 0, -m.h() / 2f);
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
				float[] axis = a.axis();

				if (a.slide()) {
					t.translate(axis[0] * v / 16, axis[1] * v / 16, axis[2] * v / 16);
				} else {
					float[] c = a.pivot();
					t.translate(c[0] / 16, c[1] / 16, c[2] / 16).rotate((float) Math.toRadians(v % 360), axis[0], axis[1], axis[2])
							.translate(-c[0] / 16, -c[1] / 16, -c[2] / 16);
				}
			}
		}
	}

	private void draw(PoseStack.Pose pose, VertexConsumer out, ClientLevel level, Live l, Vec3 cam) {
		transforms(l, cam);
		int light = light(level, l.entity.x() * (double) FX, l.entity.z() * (double) FX);
		List<TpModel.Part> parts = l.model.model.parts();
		int shape = l.model.shape(l.entity);

		for (int i = 0; i < parts.size(); i++) {
			BakedTpModel.BakedQuad[] quads = l.model.dynamicQuads(i);
			TpModel.Part part = parts.get(i);

			if (quads.length == 0 || part.spins() && !l.spins || !part.visible(shape)) {
				continue;
			}

			Matrix4f t = this.world[i];

			for (BakedTpModel.BakedQuad q : quads) {
				Direction d = q.face();
				Vector3f n = t.transformDirection(d.getStepX(), d.getStepY(), d.getStepZ(), this.normal);
				int color = q.color();

				// Terrain shades faces by direction. Do the same, blended while turning,
				// and give the shader an upright normal so it adds nothing: moving
				// parts then match the still ones they are attached to.
				if (!q.glow()) {
					float shade = n.x * n.x * 0.6f + n.z * n.z * 0.8f + n.y * n.y * (n.y > 0 ? 1 : 0.5f);
					color = shade(color, shade);
				}

				int lit = q.glow() ? RenderConfig.FULL_BRIGHT : light;

				for (int k = 0; k < 4; k++) {
					t.transformPosition(q.pos()[k * 3], q.pos()[k * 3 + 1], q.pos()[k * 3 + 2], this.corner);
					pose.pose().transformPosition(this.corner);
					out.addVertex(this.corner.x, this.corner.y, this.corner.z, color, q.uv()[k * 2], q.uv()[k * 2 + 1],
							OverlayTexture.NO_OVERLAY, lit, 0, 1, 0);
				}
			}

			this.frameVertices += quads.length * 4;
		}
	}

	private static int shade(int argb, float by) {
		int k = Math.min(256, Math.round(by * 256));
		return argb & 0xFF000000 | (argb >> 16 & 255) * k >> 8 << 16 | (argb >> 8 & 255) * k >> 8 << 8 | (argb & 255) * k >> 8;
	}
}
