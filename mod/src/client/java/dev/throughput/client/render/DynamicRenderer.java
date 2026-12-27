package dev.throughput.client.render;

import com.mojang.blaze3d.vertex.PoseStack;
import com.mojang.blaze3d.vertex.VertexConsumer;
import dev.throughput.client.SimClient;
import dev.throughput.client.StaticCache;
import dev.throughput.client.ThroughputClient;
import dev.throughput.nat.ChunkData;
import dev.throughput.nat.Frame;
import dev.throughput.nat.Protos;
import dev.throughput.world.Surfaces;
import it.unimi.dsi.fastutil.ints.Int2ObjectOpenHashMap;
import net.fabricmc.fabric.api.client.rendering.v1.level.LevelSubmitContext;
import net.minecraft.client.Minecraft;
import net.minecraft.client.multiplayer.ClientLevel;
import net.minecraft.client.renderer.Sheets;
import net.minecraft.client.renderer.texture.OverlayTexture;
import net.minecraft.client.renderer.texture.TextureAtlasSprite;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.util.LightCoordsUtil;
import net.minecraft.world.phys.Vec3;
import org.joml.Matrix4f;
import org.joml.Vector3f;

/**
 * Everything that moves, written afresh each frame from the core's frame
 * buffer. Two batches in all: item sprites and moving machine parts.
 */
public final class DynamicRenderer {
	public static final DynamicRenderer INSTANCE = new DynamicRenderer();

	/** Sim chunks around the camera's own, so 64 to 96 tiles of reach. */
	private static final int NEAR = 2;
	private static final float FX = 1f / 256;
	private static final float ITEM_HALF = 0.19f;
	private static final int FULL_BRIGHT = LightCoordsUtil.pack(15, 15);

	/** Interpolation state of one arm or machine; dropped once unseen. */
	private static final class Motion {
		long tick;
		int value;
		int delta;
		float work;

		/** Feeds a wrapping counter and remembers its last step per tick. */
		void feed(long now, int next, int mask) {
			if (now != this.tick) {
				int step = (next - this.value) & mask;
				step = step > mask / 2 ? step - mask - 1 : step;
				long ticks = now - this.tick;
				// A gap means it was out of view: start again without a jump.
				this.delta = ticks > 0 && ticks < 8 ? (int) (step / ticks) : 0;
				this.value = next;
				this.tick = now;
			}
		}
	}

	private final Frame frame = new Frame();
	private final Int2ObjectOpenHashMap<Motion> motions = new Int2ObjectOpenHashMap<>();
	private final Int2ObjectOpenHashMap<ChunkData.Entity> entities = new Int2ObjectOpenHashMap<>();
	private final BlockPos.MutableBlockPos lightPos = new BlockPos.MutableBlockPos();
	private final Vector3f corner = new Vector3f();
	private final Vector3f normal = new Vector3f();
	private Matrix4f[] world = new Matrix4f[0];

	private int lightX = Integer.MIN_VALUE;
	private int lightZ;
	private int light;
	private double lastTime;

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

	/** Render-thread time per frame, smoothed. */
	public double millis() {
		return this.avgNanos / 1e6;
	}

	public void submit(LevelSubmitContext context) {
		SimClient sim = ThroughputClient.sim();
		StaticCache statics = ThroughputClient.statics();
		ClientLevel level = Minecraft.getInstance().level;
		int surface = level == null ? -1 : Surfaces.of(level);

		if (sim == null || statics == null || surface < 0) {
			this.vertices = 0;
			return;
		}

		// Close out the previous frame's measurement.
		this.vertices = this.frameVertices;
		this.avgNanos += (this.frameNanos - this.avgNanos) * 0.05;
		this.frameVertices = 0;

		long start = System.nanoTime();
		Vec3 cam = context.levelState().cameraRenderState.pos;
		int cx = (int) Math.floor(cam.x) >> 5;
		int cz = (int) Math.floor(cam.z) >> 5;
		sim.setView(surface, cx, cz, NEAR, NEAR);
		sim.copyFrame(this.frame);
		// Never run ahead by more than two ticks: a stalled sim should look stalled.
		float ahead = (float) Math.clamp(sim.simTime() - this.frame.tick, 0, 2);
		this.lightX = Integer.MIN_VALUE;
		this.frameNanos = System.nanoTime() - start;

		if (this.frame.items > 0 || this.frame.arms > 0) {
			context.submitNodeCollector().submitCustomGeometry(context.poseStack(), Sheets.cutoutItemSheet(),
					(pose, out) -> timed(() -> {
						items(pose, out, level, sim.protos(), cam, ahead);
						heldItems(pose, out, level, statics, cam, ahead);
					}));
		}

		if (this.frame.arms > 0 || this.frame.anims > 0) {
			index(statics, surface, cx, cz);
			context.submitNodeCollector().submitCustomGeometry(context.poseStack(), Sheets.cutoutBlockItemSheet(),
					(pose, out) -> timed(() -> parts(pose, out, level, sim, statics, cam, ahead)));
		}
	}

	private void timed(Runnable r) {
		long start = System.nanoTime();
		r.run();
		this.frameNanos += System.nanoTime() - start;
	}

	/** Items come in belt order, so remembering one tile saves most lookups. */
	private int light(ClientLevel level, float x, float z) {
		int bx = (int) Math.floor(x);
		int bz = (int) Math.floor(z);

		if (bx != this.lightX || bz != this.lightZ) {
			this.lightX = bx;
			this.lightZ = bz;
			this.light = LightCoordsUtil.getLightCoords(level, this.lightPos.set(bx, Surfaces.PART_Y, bz));
		}

		return this.light;
	}

	private void sprite(PoseStack.Pose pose, VertexConsumer out, ItemIcons.Icon icon, float x, float y, float z, int light) {
		TextureAtlasSprite s = icon.sprite();
		float x0 = x - ITEM_HALF;
		float x1 = x + ITEM_HALF;
		float z0 = z - ITEM_HALF;
		float z1 = z + ITEM_HALF;
		vertex(pose, out, x0, y, z0, icon.color(), s.getU0(), s.getV0(), light);
		vertex(pose, out, x0, y, z1, icon.color(), s.getU0(), s.getV1(), light);
		vertex(pose, out, x1, y, z1, icon.color(), s.getU1(), s.getV1(), light);
		vertex(pose, out, x1, y, z0, icon.color(), s.getU1(), s.getV0(), light);
		this.frameVertices += 4;
	}

	private void vertex(PoseStack.Pose pose, VertexConsumer out, float x, float y, float z, int color, float u, float v, int light) {
		pose.pose().transformPosition(x, y, z, this.corner);
		out.addVertex(this.corner.x, this.corner.y, this.corner.z, color, u, v, OverlayTexture.NO_OVERLAY, light, 0, 1, 0);
	}

	private void items(PoseStack.Pose pose, VertexConsumer out, ClientLevel level, Protos protos, Vec3 cam, float ahead) {
		ItemIcons.Icon[] icons = ItemIcons.of(protos);
		Frame f = this.frame;

		for (int i = 0; i < f.items; i++) {
			int id = f.itemId(i);

			if (id >= icons.length) {
				continue;
			}

			// Subtract in double: far from the origin a float loses sub-pixels.
			double x = (f.itemX(i) + f.itemVx(i) * ahead) * (double) FX;
			double z = (f.itemZ(i) + f.itemVz(i) * ahead) * (double) FX;
			double y = Surfaces.PART_Y + f.itemY(i) / 16.0;
			sprite(pose, out, icons[id], (float) (x - cam.x), (float) (y - cam.y), (float) (z - cam.z), light(level, (float) x, (float) z));
		}
	}

	private void heldItems(PoseStack.Pose pose, VertexConsumer out, ClientLevel level, StaticCache statics, Vec3 cam, float ahead) {
		ItemIcons.Icon[] icons = ItemIcons.of(statics.protos());
		Frame f = this.frame;

		for (int i = 0; i < f.arms; i++) {
			ChunkData.Entity e = this.entities.get(f.armEntity(i));
			int id = f.armItem(i);

			if (e == null || id >= icons.length) {
				continue;
			}

			BakedTpModel m = Models.current().get(statics.protos().entity(e.proto()));
			TpModel.Hand hand = m.model.hand();

			if (hand != null) {
				pose(m, e, statics.protos(), cam, 0, 0, armTurn(i, e, ahead), f.armExt(i) * FX);
				Vector3f p = this.world[hand.part()].transformPosition(hand.pos()[0] / 16, hand.pos()[1] / 16, hand.pos()[2] / 16,
						new Vector3f());
				sprite(pose, out, icons[id], p.x, p.y, p.z, light(level, e.x() * FX, e.z() * FX));
			}
		}
	}

	/** Moving entities near the camera by id, from the static cache. */
	private void index(StaticCache statics, int surface, int cx, int cz) {
		this.entities.clear();

		for (int z = cz - NEAR; z <= cz + NEAR; z++) {
			for (int x = cx - NEAR; x <= cx + NEAR; x++) {
				for (ChunkData.Entity e : statics.entities(surface, x, z)) {
					if (Models.current().get(statics.protos().entity(e.proto())).hasDynamic) {
						this.entities.put(e.id(), e);
					}
				}
			}
		}
	}

	private Motion motion(int entity) {
		return this.motions.computeIfAbsent(entity, k -> new Motion());
	}

	/** Turns clockwise from the model's north. */
	private float armTurn(int i, ChunkData.Entity e, float ahead) {
		Motion m = motion(this.frame.armEntity(i));
		m.feed(this.frame.tick, this.frame.armRot(i), 0xFFFF);
		return (m.value + m.delta * ahead - e.dir() * 4096) / 65536f;
	}

	private void parts(PoseStack.Pose pose, VertexConsumer out, ClientLevel level, SimClient sim, StaticCache statics, Vec3 cam, float ahead) {
		Frame f = this.frame;
		double now = f.tick + ahead;
		float seconds = (float) Math.clamp((now - this.lastTime) / 60, 0, 0.25);
		this.lastTime = now;

		for (int i = 0; i < f.arms; i++) {
			ChunkData.Entity e = this.entities.get(f.armEntity(i));

			if (e != null) {
				draw(pose, out, level, statics, e, cam, 0, 0, armTurn(i, e, ahead), f.armExt(i) * FX);
			}
		}

		for (int i = 0; i < f.anims; i++) {
			ChunkData.Entity e = this.entities.get(f.animEntity(i));

			if (e != null) {
				Motion m = motion(e.id());
				m.feed(f.tick, f.animProgress(i), 0xFF);
				m.work += f.animState(i) != 0 ? seconds : 0;
				draw(pose, out, level, statics, e, cam, m.work, (m.value + m.delta * ahead) / 256f, 0, 1);
			}
		}

		if (this.motions.size() > 4 * (f.arms + f.anims) + 256) {
			this.motions.values().removeIf(m -> m.tick != f.tick);
		}
	}

	/** Fills {@link #world} with each part's transform, camera-relative, in blocks. */
	private void pose(BakedTpModel m, ChunkData.Entity e, Protos protos, Vec3 cam, float work, float progress, float turn, float ext) {
		var parts = m.model.parts();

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
				t.translation((float) (e.x() * (double) FX - cam.x), (float) (Surfaces.PART_Y - cam.y), (float) (e.z() * (double) FX - cam.z))
						.rotateY((float) (-Math.PI / 2) * e.turns()).translate(-m.model.w() / 2f, 0, -m.model.h() / 2f);
			}

			TpModel.Anim a = p.anim();

			if (a != null) {
				float v = a.value(switch (a.driver()) {
				case WORK -> work;
				case PROGRESS -> progress;
				case ARM_ROT -> turn;
				case ARM_EXT -> ext;
				});
				float[] axis = a.axis();

				if (a.slide()) {
					t.translate(axis[0] * v / 16, axis[1] * v / 16, axis[2] * v / 16);
				} else {
					float[] c = a.pivot();
					t.translate(c[0] / 16, c[1] / 16, c[2] / 16).rotate((float) Math.toRadians(v), axis[0], axis[1], axis[2])
							.translate(-c[0] / 16, -c[1] / 16, -c[2] / 16);
				}
			}
		}
	}

	private void draw(PoseStack.Pose pose, VertexConsumer out, ClientLevel level, StaticCache statics, ChunkData.Entity e, Vec3 cam,
			float work, float progress, float turn, float ext) {
		BakedTpModel m = Models.current().get(statics.protos().entity(e.proto()));
		pose(m, e, statics.protos(), cam, work, progress, turn, ext);
		int light = light(level, e.x() * FX, e.z() * FX);
		var parts = m.model.parts();

		for (int i = 0; i < parts.size(); i++) {
			BakedTpModel.BakedQuad[] quads = m.dynamicQuads(i);

			if (quads.length == 0 || !parts.get(i).visible(e.shape())) {
				continue;
			}

			Matrix4f t = this.world[i];

			for (BakedTpModel.BakedQuad q : quads) {
				Direction d = q.face();
				t.transformDirection(d.getStepX(), d.getStepY(), d.getStepZ(), this.normal);
				int lit = q.glow() ? FULL_BRIGHT : light;

				for (int k = 0; k < 4; k++) {
					t.transformPosition(q.pos()[k * 3], q.pos()[k * 3 + 1], q.pos()[k * 3 + 2], this.corner);
					pose.pose().transformPosition(this.corner);
					out.addVertex(this.corner.x, this.corner.y, this.corner.z, q.color(), q.uv()[k * 2], q.uv()[k * 2 + 1],
							OverlayTexture.NO_OVERLAY, lit, this.normal.x, this.normal.y, this.normal.z);
				}
			}

			this.frameVertices += quads.length * 4;
		}
	}
}
