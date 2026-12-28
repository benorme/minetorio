package dev.throughput.client.render;

import com.mojang.blaze3d.platform.Transparency;
import dev.throughput.client.SimClient;
import dev.throughput.client.ThroughputClient;
import dev.throughput.nat.ChunkData;
import dev.throughput.nat.Layout;
import dev.throughput.nat.Protos;
import dev.throughput.world.Scale;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.function.Supplier;
import net.minecraft.client.Minecraft;
import net.minecraft.client.model.geom.builders.UVPair;
import net.minecraft.client.renderer.item.ItemStackRenderState;
import net.minecraft.client.renderer.texture.TextureAtlasSprite;
import net.minecraft.client.resources.model.cuboid.ItemTransform;
import net.minecraft.client.resources.model.geometry.BakedQuad;
import net.minecraft.client.resources.model.geometry.ItemQuads;
import net.minecraft.client.resources.model.sprite.Material;
import net.minecraft.core.Direction;
import net.minecraft.world.entity.ItemOwner;
import net.minecraft.world.item.ItemDisplayContext;
import org.joml.Vector3f;
import org.joml.Vector3fc;
import org.jspecify.annotations.Nullable;

/**
 * An item that can be put down, as a small one of what it becomes: in the hand, on the ground, in a frame. Its
 * faces go through the game's own drawing of items, as those of its blocks do, so that shader packs have them too.
 * Made once for each item and then only handed on. Render thread.
 */
public final class HeldModel {
	/** The longest side of something long, where the game's blocks have 1. */
	private static final float LONGEST = 1.4f;
	/** This much longer than wide is long, and this much lower than wide is flat. */
	private static final float LONG = 1.6f;
	private static final float FLAT = 0.4f;
	/** What is lower than this shows its upper side in a frame. */
	private static final float LOW = 0.6f;
	/** On the ground a face shorter than this is left out, of the whole; it would be a pixel or two. */
	private static final float TINY = 0.09f;
	/**
	 * So many faces at most lie there, the largest: before the feet, where one sees what is missing, and further off. A heap has five
	 * things, and there may be many heaps. With the second number one of the largest machines costs what one of stone does.
	 */
	private static final int BEFORE_THE_FEET = 120;
	private static final int LYING = 60;
	/** So many blocks off begins the one; and from here on, what lies there is its picture, and a frame has what lies before the feet. */
	private static final double NEAR = 4;
	private static final double AWAY = 16;

	private static final Map<String, HeldModel> MADE = new HashMap<>();
	private static final HeldModel NONE = new HeldModel(List.of(), List.of(), List.of(), new float[] {0, 0, 0, 1, 1, 1}, new int[0], false);
	private static @Nullable Models madeOf;
	private static @Nullable Protos madeFor;

	private final ItemQuads whole;
	private final ItemQuads less;
	private final ItemQuads least;
	private final Supplier<Vector3fc[]> extents;
	private final int[] tints;
	private final Map<ItemDisplayContext, ItemTransform> placed = new HashMap<>();

	/** A face as it stands in the world: twelve numbers of place, eight of the atlas. */
	private record Face(float[] pos, float[] uv, int color, boolean glass, boolean near, boolean far) {
	}

	/** How far off the one who looks is. */
	enum Distance {
		NEAR, FURTHER, AWAY
	}

	private HeldModel(List<BakedQuad> whole, List<BakedQuad> less, List<BakedQuad> least, float[] box, int[] tints, boolean behind) {
		this.whole = ItemQuads.split(whole);
		this.less = ItemQuads.split(less);
		this.least = ItemQuads.split(least);
		this.tints = tints;
		Vector3fc[] corners = new Vector3fc[8];

		for (int i = 0; i < 8; i++) {
			corners[i] = new Vector3f(box[(i & 1) * 3], box[(i >> 1 & 1) * 3 + 1], box[(i >> 2) * 3 + 2]);
		}

		this.extents = () -> corners;
		float wide = box[3] - box[0];
		float high = box[4] - box[1];
		float deep = box[5] - box[2];
		boolean flat = high < FLAT * Math.min(wide, deep);
		boolean low = high < LOW * Math.min(wide, deep);
		int round = behind ? 180 : 0;
		// Its front to the one who looks, half to the side; of what is long its long side.
		int turn = deep > LONG * wide ? 105 : wide > LONG * deep ? 165 : 135;
		turn += round;
		int side = (deep > LONG * wide ? 90 : 0) + round;
		// Raised, so that one sees it whole where of the game's blocks one sees the upper half, and smaller for it.
		ItemTransform first = transform(flat ? 30 : 12, turn, 0, 2.5f, 0.32f);
		ItemTransform third = transform(75, turn, 0, 2.5f, 0.375f);
		this.placed.put(ItemDisplayContext.FIRST_PERSON_RIGHT_HAND, first);
		this.placed.put(ItemDisplayContext.FIRST_PERSON_LEFT_HAND, first);
		this.placed.put(ItemDisplayContext.THIRD_PERSON_RIGHT_HAND, third);
		this.placed.put(ItemDisplayContext.THIRD_PERSON_LEFT_HAND, third);
		this.placed.put(ItemDisplayContext.GROUND, transform(0, 0, 0, 3, 0.25f));
		this.placed.put(ItemDisplayContext.FIXED, transform(low ? -90 : 0, side, 0, 0, 0.5f));
		this.placed.put(ItemDisplayContext.ON_SHELF, transform(flat ? 60 : 0, 180 + side, 0, 0, 1));
	}

	/** As the game's block models say it: degrees, sixteenths of a block, and the size. */
	private static ItemTransform transform(float pitch, float yaw, float x, float y, float scale) {
		return new ItemTransform(new Vector3f(pitch, yaw, 0), new Vector3f(x / 16, y / 16, 0), new Vector3f(scale));
	}

	static Distance distance(@Nullable ItemOwner owner) {
		double d = owner == null ? 0 : owner.position().distanceToSqr(Minecraft.getInstance().gameRenderer.mainCamera().position());
		return d > AWAY * AWAY ? Distance.AWAY : d > NEAR * NEAR ? Distance.FURTHER : Distance.NEAR;
	}

	/** What an item looks like where it is not a picture in a menu; null if it stays one. */
	static @Nullable HeldModel of(String item, ItemDisplayContext context, Distance distance) {
		if (context == ItemDisplayContext.GUI || context == ItemDisplayContext.NONE || distance == Distance.AWAY && context == ItemDisplayContext.GROUND) {
			return null;
		}

		SimClient sim = ThroughputClient.any();
		Protos protos = sim == null ? null : sim.protos();
		Models models = Models.current();

		if (madeOf != models || madeFor != protos) {
			madeOf = models;
			madeFor = protos;
			MADE.clear();
		}

		HeldModel m = MADE.computeIfAbsent(item, k -> make(protos, models, k));
		return m == NONE ? null : m;
	}

	void show(ItemStackRenderState out, ItemDisplayContext context, Distance distance, Material.Baked particle) {
		boolean lies = context == ItemDisplayContext.GROUND;
		boolean away = context == ItemDisplayContext.FIXED && distance == Distance.AWAY;
		ItemStackRenderState.LayerRenderState layer = out.newLayer();
		layer.setExtents(this.extents);
		layer.setItemTransform(this.placed.getOrDefault(context, ItemTransform.NO_TRANSFORM));
		layer.setUsesBlockLight(true);
		layer.setParticleMaterial(particle);
		layer.setQuads(lies && distance == Distance.FURTHER ? this.least : lies || away ? this.less : this.whole);

		for (int c : this.tints) {
			layer.tintLayers().add(c);
		}
	}

	/** @param protos null in the game of a guest, which knows of no factory: there the name alone says what it becomes */
	private static HeldModel make(@Nullable Protos protos, Models models, String item) {
		// A seed is no tree yet.
		if (item.endsWith("-seed")) {
			return NONE;
		}

		Protos.EntityProto p = protos == null ? null
				: protos.items.stream().filter(i -> i.name().equals(item)).findFirst().map(i -> protos.entity(i.places())).orElse(null);
		List<Face> faces;

		if (protos == null) {
			TpModel own = models.own(item);
			faces = item.equals("rail") || item.equals("rail-ramp") ? track(models, item) : own == null ? List.of() : faces(models, own);
		} else if (p == null || p.entityClass() == Layout.CLASS_TREE) {
			faces = List.of();
		} else {
			faces = p.entityClass() == Layout.CLASS_TRACK ? track(models, p.name()) : faces(models, models.get(p).model);
		}

		return faces.isEmpty() ? NONE : fit(models, faces, behind(item));
	}

	/** What one looks into or reads from the side its direction points away from. */
	private static boolean behind(String item) {
		return item.endsWith("underground-belt") || item.endsWith("loader") || item.equals("display-panel");
	}

	/** All of a model as it is pictured, its moving parts too, and at rest. */
	private static List<Face> faces(Models models, TpModel m) {
		List<Face> out = new ArrayList<>();
		m.pictured((part, q, pos) -> {
			boolean near = part.lod() != TpModel.Part.FAR;
			boolean far = part.lod() != TpModel.Part.NEAR;
			out.add(new Face(pos, uv(models.sprite(q.texture()), q.uv()), q.color(), false, near, far));

			if (q.glass() != null) {
				out.add(new Face(pos, uv(models.sprite(q.glass()), q.uv()), -1, true, near, far));
			}
		});
		return out;
	}

	private static float[] uv(TextureAtlasSprite sprite, float[] uv) {
		float[] out = new float[8];

		for (int i = 0; i < 8; i += 2) {
			out[i] = sprite.getU(uv[i]);
			out[i + 1] = sprite.getV(uv[i + 1]);
		}

		return out;
	}

	/** One straight piece of it. */
	private static List<Face> track(Models models, String name) {
		BakedTpModel ramp = name.equals("rail-ramp") ? models.named("rail-ramp", TrackKit.RAMP_WIDTH, TrackKit.RAMP_LENGTH) : null;

		if (ramp != null) {
			return faces(models, ramp.model);
		}

		List<Face> out = new ArrayList<>();
		ChunkData.Rail rail = new ChunkData.Rail(0, Layout.FX, 0, Layout.FX, 2 * Layout.FX, 0, 8, false, false, Layout.RAIL_STRAIGHT);
		SimClient.Statics alone = new SimClient.Statics(new ChunkData.Entity[0], new short[0], new short[0], null, new ChunkData.Wire[0], new ChunkData.Rail[] {rail}, null);

		for (int i = 0; i < 4; i++) {
			for (BakedTpModel.BakedQuad q : models.track(alone, i & 1, i >> 1)) {
				float[] pos = q.pos().clone();

				for (int k = 0; k < 12; k += 3) {
					pos[k] += Scale.block(i & 1);
					pos[k + 2] += Scale.block(i >> 1);
				}

				out.add(new Face(pos, q.uv(), q.color(), false, true, true));
			}
		}

		return out;
	}

	/** Into the room of a block, about its middle: no larger to look at than one of those, but something long may reach beyond it. */
	private static HeldModel fit(Models models, List<Face> faces, boolean behind) {
		float[] box = {Float.MAX_VALUE, Float.MAX_VALUE, Float.MAX_VALUE, -Float.MAX_VALUE, -Float.MAX_VALUE, -Float.MAX_VALUE};

		for (Face f : faces) {
			for (int k = 0; k < 12; k++) {
				box[k % 3] = Math.min(box[k % 3], f.pos[k]);
				box[3 + k % 3] = Math.max(box[3 + k % 3], f.pos[k]);
			}
		}

		float wide = box[3] - box[0];
		float high = box[4] - box[1];
		float deep = box[5] - box[2];
		float most = Math.max(wide, Math.max(high, deep));
		// The two longer sides are what is seen of it.
		float least = Math.min(wide, Math.min(high, deep));
		float next = wide + high + deep - most - least;
		float scale = Math.min(LONGEST / most, 1 / (float) Math.sqrt(most * next));
		float[] middle = {(box[0] + box[3]) / 2, (box[1] + box[4]) / 2, (box[2] + box[5]) / 2};

		for (int k = 0; k < 6; k++) {
			box[k] = (box[k] - middle[k % 3]) * scale + 0.5f;
		}

		Material.Baked any = new Material.Baked(models.plain(), false);
		List<Integer> tints = new ArrayList<>();
		List<BakedQuad> near = new ArrayList<>();
		List<BakedQuad> far = new ArrayList<>();

		for (Face f : faces) {
			Vector3f[] at = new Vector3f[4];

			for (int k = 0; k < 4; k++) {
				at[k] = new Vector3f((f.pos[k * 3] - middle[0]) * scale + 0.5f, (f.pos[k * 3 + 1] - middle[1]) * scale + 0.5f, (f.pos[k * 3 + 2] - middle[2]) * scale + 0.5f);
			}

			int tint = -1;

			if (f.color != -1) {
				tint = tints.indexOf(f.color);

				if (tint < 0) {
					tint = tints.size();
					tints.add(f.color);
				}
			}

			float[] n = BakedTpModel.normal(f.pos);
			// All sheets are the block atlas; which picture of it does not matter to how it is drawn.
			BakedQuad.MaterialInfo how = BakedQuad.MaterialInfo.of(any, f.glass ? Transparency.TRANSLUCENT : Transparency.TRANSPARENT, tint, null, 0);
			BakedQuad q = new BakedQuad(at[0], at[1], at[2], at[3], UVPair.pack(f.uv[0], f.uv[1]), UVPair.pack(f.uv[2], f.uv[3]), UVPair.pack(f.uv[4], f.uv[5]),
					UVPair.pack(f.uv[6], f.uv[7]), Direction.getApproximateNearest(n[0], n[1], n[2]), how);

			if (f.near) {
				near.add(q);
			}

			if (f.far && !f.glass && length(q) >= TINY) {
				far.add(q);
			}
		}

		far.sort(Comparator.comparingDouble(q -> -area(q)));
		return new HeldModel(near, far.subList(0, Math.min(BEFORE_THE_FEET, far.size())), far.subList(0, Math.min(LYING, far.size())), box, tints.stream().mapToInt(i -> i).toArray(), behind);
	}

	private static float area(BakedQuad q) {
		return q.position0().distance(q.position1()) * q.position1().distance(q.position2());
	}

	private static float length(BakedQuad q) {
		return Math.max(q.position0().distance(q.position1()), q.position1().distance(q.position2()));
	}

	/** For tests: how many items have one by now. */
	public static int made() {
		return MADE.size();
	}

	/** For tests: how many faces an item has in the hand, on the ground and there further off, none if it is a picture there too. */
	public static int[] faces(String item) {
		HeldModel m = of(item, ItemDisplayContext.GROUND, Distance.NEAR);
		return m == null ? new int[3] : new int[] {m.whole.all().size(), m.less.all().size(), m.least.all().size()};
	}
}
