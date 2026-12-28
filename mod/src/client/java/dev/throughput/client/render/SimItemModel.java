package dev.throughput.client.render;

import com.mojang.serialization.MapCodec;
import dev.throughput.Throughput;
import java.util.function.Supplier;
import net.fabricmc.fabric.api.client.renderer.v1.mesh.QuadEmitter;
import net.minecraft.client.multiplayer.ClientLevel;
import net.minecraft.client.renderer.block.dispatch.BlockModelRotation;
import net.minecraft.client.renderer.item.ItemModel;
import net.minecraft.client.renderer.item.ItemModelResolver;
import net.minecraft.client.renderer.item.ItemStackRenderState;
import net.minecraft.client.renderer.item.ModelRenderProperties;
import net.minecraft.client.renderer.texture.TextureAtlasSprite;
import net.minecraft.client.resources.model.ResolvedModel;
import net.minecraft.client.resources.model.sprite.Material;
import net.minecraft.core.Direction;
import net.minecraft.resources.Identifier;
import net.minecraft.world.entity.ItemOwner;
import net.minecraft.world.item.ItemDisplayContext;
import net.minecraft.world.item.ItemStack;
import org.joml.Matrix4fc;
import org.joml.Vector3f;
import org.joml.Vector3fc;
import org.jspecify.annotations.Nullable;

/** Draws {@code throughput:item} as the icon its component names; outside of menus, what can be put down is a small one of itself. */
public final class SimItemModel implements ItemModel {
	private static final Supplier<Vector3fc[]> EXTENTS = () -> new Vector3fc[] {new Vector3f(0, 0, 0.5f), new Vector3f(1, 1, 0.5f)};

	private final ModelRenderProperties properties;
	private final Matrix4fc transformation;

	private SimItemModel(ModelRenderProperties properties, Matrix4fc transformation) {
		this.properties = properties;
		this.transformation = transformation;
	}

	@Override
	public void update(ItemStackRenderState out, ItemStack stack, ItemModelResolver resolver, ItemDisplayContext context,
			@Nullable ClientLevel level, @Nullable ItemOwner owner, int seed) {
		String name = stack.getOrDefault(Throughput.SIM_ITEM, "");
		TextureAtlasSprite icon = ItemIcons.byName(name);
		out.appendModelIdentityElement(this);
		out.appendModelIdentityElement(name);
		Material.Baked material = new Material.Baked(icon, false);
		HeldModel.Distance distance = HeldModel.distance(owner);
		HeldModel held = HeldModel.of(name, context, distance);

		if (held != null) {
			out.appendModelIdentityElement(held);
			out.appendModelIdentityElement(distance);
			held.show(out, context, distance, material);
			return;
		}

		ItemStackRenderState.LayerRenderState layer = out.newLayer();
		layer.setExtents(EXTENTS);
		layer.setLocalTransform(this.transformation);
		this.properties.applyToLayer(layer, context);
		layer.setParticleMaterial(material);
		QuadEmitter emitter = layer.emitter();

		for (Direction side : new Direction[] {Direction.SOUTH, Direction.NORTH}) {
			emitter.square(side, 0, 0, 1, 1, 7.5f / 16);
			emitter.uvUnitSquare();

			if (side == Direction.NORTH) {
				// The back shows the same picture mirrored, as if cut from card.
				emitter.uv(0, 1, 0).uv(1, 1, 1).uv(2, 0, 1).uv(3, 0, 0);
			}

			emitter.materialBake(material, QuadEmitter.BAKE_NORMALIZED);
			emitter.emit();
		}
	}

	public record Unbaked() implements ItemModel.Unbaked {
		public static final MapCodec<Unbaked> CODEC = MapCodec.unit(new Unbaked());
		/** Supplies the usual hand, ground and GUI placement of flat items. */
		private static final Identifier BASE = Identifier.withDefaultNamespace("item/generated");

		@Override
		public MapCodec<Unbaked> type() {
			return CODEC;
		}

		@Override
		public ItemModel bake(BakingContext context, Matrix4fc transformation) {
			ResolvedModel base = context.blockModelBaker().getModel(BASE);
			return new SimItemModel(ModelRenderProperties.fromResolvedModel(context.blockModelBaker(), base, base.getTopTextureSlots()),
					transformation);
		}

		@Override
		public void resolveDependencies(Resolver resolver) {
			resolver.markDependency(BASE);
		}
	}
}
