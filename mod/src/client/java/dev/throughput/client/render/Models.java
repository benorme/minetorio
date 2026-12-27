package dev.throughput.client.render;

import com.google.gson.JsonObject;
import com.google.gson.JsonParseException;
import dev.throughput.Throughput;
import dev.throughput.nat.Layout;
import dev.throughput.nat.Protos;
import dev.throughput.world.Look;
import dev.throughput.world.PartBlock;
import java.io.IOException;
import java.io.Reader;
import java.util.HashMap;
import java.util.Map;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ConcurrentHashMap;
import java.util.function.Function;
import net.fabricmc.fabric.api.client.model.loading.v1.PreparableModelLoadingPlugin;
import net.minecraft.client.renderer.block.dispatch.BlockStateModel;
import net.minecraft.client.renderer.texture.TextureAtlasSprite;
import net.minecraft.client.resources.model.ModelBaker;
import net.minecraft.client.resources.model.sprite.Material;
import net.minecraft.resources.FileToIdConverter;
import net.minecraft.resources.Identifier;
import net.minecraft.server.packs.resources.Resource;
import net.minecraft.server.packs.resources.ResourceManager;
import net.minecraft.util.GsonHelper;
import net.minecraft.world.level.block.state.BlockState;

/** Loads every {@code tpmodels/<prototype>.json} and binds it to the atlas. */
public final class Models {
	/** Untextured surfaces of fallback shapes: the host game's plainest block. */
	static final Identifier PLAIN = Identifier.withDefaultNamespace("block/white_concrete");
	private static final FileToIdConverter FILES = FileToIdConverter.json("tpmodels");

	private static volatile Models current = new Models(Map.of(), id -> {
		throw new IllegalStateException("Models are not baked yet");
	});

	private final Map<String, TpModel> source;
	private final Map<String, BakedTpModel> byName = new HashMap<>();
	private final Map<String, BakedTpModel> fallbacks = new ConcurrentHashMap<>();
	private final Function<Identifier, TextureAtlasSprite> sprites;

	private Models(Map<String, TpModel> models, Function<Identifier, TextureAtlasSprite> sprites) {
		this.source = models;
		this.sprites = sprites;
		models.forEach((name, m) -> this.byName.put(name, new BakedTpModel(m, sprites)));
	}

	public static Models current() {
		return current;
	}

	public int count() {
		return this.byName.size();
	}

	public BakedTpModel get(Protos.EntityProto p) {
		BakedTpModel m = this.byName.get(p.name());

		// A model of the wrong size would leave holes, so treat it as missing.
		return m != null && m.model.w() == p.w() && m.model.h() == p.h() ? m : this.fallbacks.computeIfAbsent(p.name(),
				n -> new BakedTpModel(TpModel.fallback(n, p.w(), p.h(), p.height(), p.is(Layout.PF_BELT), p.is(Layout.PF_ARM)), this.sprites));
	}

	public static void register() {
		PreparableModelLoadingPlugin.register((shared, executor) -> CompletableFuture.supplyAsync(() -> load(shared.resourceManager()), executor),
				(models, context) -> context.registerBlockStateResolver(Throughput.PART, resolver -> {
					Root root = new Root(models);
					Throughput.PART.getStateDefinition().getPossibleStates().forEach(s -> resolver.setModel(s, root));
				}));
	}

	private static Map<String, TpModel> load(ResourceManager resources) {
		Map<String, TpModel> out = new HashMap<>();

		for (Map.Entry<Identifier, Resource> e : FILES.listMatchingResources(resources).entrySet()) {
			String name = FILES.fileToId(e.getKey()).getPath();

			// The art generator's table of contents sits beside the models.
			if (!e.getKey().getNamespace().equals(Throughput.MOD_ID) || name.equals("index")) {
				continue;
			}

			try (Reader reader = e.getValue().openAsReader()) {
				JsonObject json = GsonHelper.parse(reader);
				out.put(name, TpModel.parse(json));
			} catch (IOException | JsonParseException | IllegalStateException | IndexOutOfBoundsException ex) {
				Throughput.LOG.error("Skipping tpmodel {}: {}", name, ex.toString());
			}
		}

		Throughput.LOG.info("Loaded {} tpmodels", out.size());
		return out;
	}

	private record Root(Map<String, TpModel> models) implements BlockStateModel.UnbakedRoot {
		@Override
		public BlockStateModel bake(BlockState state, ModelBaker baker) {
			return baker.compute(new Key(this.models, state.getValue(PartBlock.LOOK)));
		}

		@Override
		public Object visualEqualityGroup(BlockState state) {
			return state.getValue(PartBlock.LOOK);
		}

		@Override
		public void resolveDependencies(Resolver resolver) {
		}
	}

	/** Shares one bake between all states of one look. */
	private record Key(Map<String, TpModel> models, Look look) implements ModelBaker.SharedOperationKey<BlockStateModel> {
		@Override
		public BlockStateModel compute(ModelBaker baker) {
			Function<Identifier, TextureAtlasSprite> sprites = id -> baker.materials().get(new Material(id), () -> "tpmodel").sprite();
			Models now = current;

			// Every look shares the one set of baked models.
			if (now.source != this.models) {
				current = new Models(this.models, sprites);
			}

			return new PartModel(baker.materials().get(new Material(Identifier.withDefaultNamespace(this.look.sprite)), () -> "tpmodel"));
		}

		@Override
		public boolean equals(Object o) {
			return o instanceof Key k && k.models == this.models && k.look == this.look;
		}

		@Override
		public int hashCode() {
			return System.identityHashCode(this.models) + this.look.ordinal();
		}
	}
}
