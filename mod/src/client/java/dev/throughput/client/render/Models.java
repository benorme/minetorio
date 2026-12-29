package dev.throughput.client.render;

import com.google.gson.JsonObject;
import com.google.gson.JsonParseException;
import dev.throughput.Throughput;
import dev.throughput.client.SimClient;
import dev.throughput.nat.ChunkData;
import dev.throughput.nat.Layout;
import dev.throughput.nat.Protos;
import dev.throughput.nat.SectionFrame;
import dev.throughput.world.FieldBlock;
import dev.throughput.world.Look;
import dev.throughput.world.PartBlock;
import dev.throughput.world.Scale;
import java.io.IOException;
import java.io.Reader;
import java.util.Collections;
import java.util.HashMap;
import java.util.Map;
import java.util.WeakHashMap;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ConcurrentHashMap;
import java.util.Collection;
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
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.state.BlockState;
import org.jspecify.annotations.Nullable;

/** Loads every {@code tpmodels/<prototype>.json} and binds it to the atlas. */
public final class Models {
	/** Untextured surfaces of fallback shapes: the host game's plainest block. */
	static final Identifier PLAIN = Identifier.withDefaultNamespace("block/white_concrete");
	private static final FileToIdConverter FILES = FileToIdConverter.json("tpmodels");

	private static volatile Models current = new Models(new Source(Map.of(), Map.of(), Map.of(), null, null, Map.of(), null), id -> {
		throw new IllegalStateException("Models are not baked yet");
	});

	/** Another prototype's model, drawn {@code scale} times as big. */
	private record Alias(String model, float scale) {
	}

	/** Everything read from {@code tpmodels/}, how track and floors are laid, and where the pictures of creatures are. */
	private record Source(Map<String, TpModel> models, Map<String, Alias> aliases, Map<String, String> skipped, @Nullable JsonObject track, @Nullable Laying laying,
			Map<String, Plumes.Gift[]> gifts, @Nullable Function<Identifier, TextureAtlasSprite> creatures) {
		Source with(Function<Identifier, TextureAtlasSprite> creatures) {
			return new Source(this.models, this.aliases, this.skipped, this.track, this.laying, this.gifts, creatures);
		}
	}

	private static final BakedTpModel.BakedQuad[] NO_QUADS = {};
	/** By the chunk's own list of track, for as long as that is in use. */
	private final Map<ChunkData.Rail[], Map<Integer, BakedTpModel.BakedQuad[]>> tracks = Collections.synchronizedMap(new WeakHashMap<>());
	private final Source source;
	/** By prototype; footprints are fixed per prototype within a world. */
	private final Map<String, BakedTpModel> byName = new ConcurrentHashMap<>();
	/** What other things are made from. Apart from the above, since track has a prototype of the same name that draws nothing where it stands. */
	private final Map<String, BakedTpModel> kit = new ConcurrentHashMap<>();
	private final Map<String, WildModel> lumps = new ConcurrentHashMap<>();
	private final Function<Identifier, TextureAtlasSprite> sprites;
	private final @Nullable TrackKit rails;
	private final Map<String, HerdMesh.Kind> herds = new HashMap<>();

	private Models(Source source, Function<Identifier, TextureAtlasSprite> sprites) {
		this.source = source;
		this.sprites = sprites;
		this.rails = source.track == null ? null : new TrackKit(source.track, sprites);

		// Here, aside, and not in the frame in which the first of them comes into view.
		source.models.forEach((name, m) -> {
			if (m.walks() || m.behind() != 0) {
				this.herds.put(name, HerdMesh.Kind.of(m, source.creatures));
			}
		});
		Map.copyOf(this.herds).forEach((name, kind) -> {
			TpModel tail = source.models.get(name + "-tail");
			kind.ring = this.herds.get(name + "-segment");
			kind.tail = kind.ring == null || tail == null ? null : HerdMesh.Kind.of(tail, source.creatures);

			if (kind.tail != null) {
				this.herds.put(name + "-tail", kind.tail);
			}
		});
	}

	public static Models current() {
		return current;
	}

	public int count() {
		return this.source.models.size();
	}

	/** The model of a prototype: its own, one it borrows, a plain box, or nothing at all. */
	public BakedTpModel get(Protos.EntityProto p) {
		BakedTpModel m = this.byName.get(p.name());
		return m != null ? m : this.byName.computeIfAbsent(p.name(), n -> new BakedTpModel(choose(p), this.sprites));
	}

	/** A model by the name of the thing itself, or null if there is none. */
	public @Nullable BakedTpModel named(String name, int w, int h) {
		TpModel own = this.source.models.get(name);
		return own == null ? null : this.kit.computeIfAbsent(name, n -> new BakedTpModel(own.fitted(w, h, 1), this.sprites));
	}

	/** The drawing by the name of the thing itself, in its own size, or null if there is none. */
	@Nullable TpModel own(String name) {
		TpModel own = this.source.models.get(name);
		return own == null ? null : own.fitted(own.w(), own.h(), 1);
	}

	/** A creature that is drawn as one of a herd, or null if there is no model of it. */
	HerdMesh.@Nullable Kind herd(String name) {
		return this.herds.get(name);
	}

	/** All that may be drawn so. */
	Collection<HerdMesh.Kind> herds() {
		return this.herds.values();
	}

	/** What a machine gives off while it works, or null if nothing. */
	Plumes.Gift @Nullable [] gifts(String name) {
		return this.source.gifts.get(name);
	}

	/** What stands on a tile of an ore near by, or null if nothing does. */
	@Nullable WildModel lumps(String ore) {
		TpModel own = this.source.models.get(ore);
		return own == null ? null : this.lumps.computeIfAbsent(ore, n -> new WildModel(own, this.sprites, true));
	}

	/** How floors and made ground are laid, or null if that could not be read. */
	@Nullable Laying laying() {
		return this.source.laying;
	}

	TextureAtlasSprite sprite(Identifier id) {
		return this.sprites.apply(id);
	}

	/** A plain light sprite of the block atlas, for things that bring their own colour. */
	TextureAtlasSprite plain() {
		return this.sprites.apply(PLAIN);
	}

	/** What track, if any, lies on a tile, relative to that tile. */
	public BakedTpModel.BakedQuad[] track(SimClient.Statics statics, int x, int z) {
		if (statics.rails().length == 0 || this.rails == null) {
			return NO_QUADS;
		}

		return this.tracks.computeIfAbsent(statics.rails(), r -> this.rails.tiles(r, named("rail-ramp", TrackKit.RAMP_WIDTH, TrackKit.RAMP_LENGTH), x >> 5, z >> 5))
				.getOrDefault(ChunkData.index(x, z), NO_QUADS);
	}

	/** Whether it is a creature, or a part of one: those are drawn by {@link Herd} alone, and from a sheet of their own. */
	private boolean creature(String name) {
		return this.herds.containsKey(name);
	}

	/** One that stands there to be looked at, in the middle of the place it is given, or null if that is no creature. */
	public SectionFrame.@Nullable Creature shown(int id, Protos.EntityProto p, ChunkData.Entity e) {
		HerdMesh.Kind kind = this.herds.get(p.name());

		if (kind == null) {
			return null;
		}

		// Others have their place under their mouths.
		float facing = e.dir() / 16f;
		float in = Layout.FX / (float) Scale.BLOCKS_PER_TILE;
		return new SectionFrame.Creature(id, -1, e.proto(), 0, e.x() - Math.round(kind.backX(facing) * in), e.z() - Math.round(kind.backZ(facing) * in), 0, 0, e.dir() * 4096,
				Layout.CREATURE_REST, 255, 0, 0);
	}

	private TpModel choose(Protos.EntityProto p) {
		if (creature(p.name())) {
			return TpModel.nothing(p.w(), p.h());
		}

		TpModel own = this.source.models.get(p.name());
		Alias alias = this.source.aliases.get(p.name());
		String none = this.source.skipped.get(p.name());

		if (own == null && alias != null) {
			own = this.source.models.get(alias.model);
		}

		// Track and trains are drawn where they are, not as blocks of a footprint.
		if (p.entityClass() == Layout.CLASS_TRACK) {
			return TpModel.nothing(p.w(), p.h());
		} else if (own != null) {
			return own.fitted(p.w(), p.h(), alias == null ? 1 : alias.scale);
		} else if (none != null && !none.startsWith("track")) {
			// Shadows, sparks and the like: bodiless by intent.
			return TpModel.nothing(p.w(), p.h());
		}

		return TpModel.fallback(p.name(), p.w(), p.h(), p.height(), p.is(Layout.PF_BELT), p.is(Layout.PF_ARM));
	}

	public static void register() {
		CreatureSheet.register();
		FieldModel.colour(Throughput.FIELDS.values().toArray(Block[]::new));
		PreparableModelLoadingPlugin.register((shared, executor) -> CompletableFuture.supplyAsync(() -> load(shared.resourceManager()), executor).thenCombine(CreatureSheet.laidOut(shared), Source::with),
				(source, context) -> {
					Root root = new Root(source);

					context.registerBlockStateResolver(Throughput.LAID, resolver -> resolver.setModel(Throughput.LAID.defaultBlockState(), new Floor()));

					for (FieldBlock block : Throughput.FIELDS.values()) {
						context.registerBlockStateResolver(block, resolver -> block.getStateDefinition().getPossibleStates().forEach(s -> resolver.setModel(s, new Field())));
					}

					for (Block block : new Block[] {Throughput.PART, Throughput.ORE}) {
						context.registerBlockStateResolver(block,
								resolver -> block.getStateDefinition().getPossibleStates().forEach(s -> resolver.setModel(s, root)));
					}
				});
	}

	private static Source load(ResourceManager resources) {
		Map<String, TpModel> out = new HashMap<>();
		Map<String, Alias> aliases = new HashMap<>();
		Map<String, String> skipped = new HashMap<>();
		Map<String, Plumes.Gift[]> gifts = new HashMap<>();
		JsonObject wires = read(resources, "wires.json");

		for (Map.Entry<Identifier, Resource> e : FILES.listMatchingResources(resources).entrySet()) {
			String name = FILES.fileToId(e.getKey()).getPath();

			if (!e.getKey().getNamespace().equals(Throughput.MOD_ID)) {
				continue;
			}

			try (Reader reader = e.getValue().openAsReader()) {
				JsonObject json = GsonHelper.parse(reader);

				// The art generator's table of contents sits beside the models.
				if (name.equals("index")) {
					GsonHelper.getAsJsonObject(json, "aliases", new JsonObject()).asMap().forEach((k, v) -> aliases.put(k,
							new Alias(GsonHelper.getAsString(v.getAsJsonObject(), "model"), GsonHelper.getAsFloat(v.getAsJsonObject(), "scale", 1))));
					GsonHelper.getAsJsonObject(json, "skipped", new JsonObject()).asMap().forEach((k, v) -> skipped.put(k, v.getAsString()));
					gifts.putAll(Plumes.Gift.read(GsonHelper.getAsJsonObject(json, "gives_off", new JsonObject())));
					continue;
				}

				if (!name.startsWith("index")) {
					out.put(name, TpModel.parse(json, wires == null || !wires.has(name) ? null : GsonHelper.getAsJsonObject(wires, name)));
				}
			} catch (IOException | JsonParseException | IllegalStateException | IndexOutOfBoundsException ex) {
				Throughput.LOG.error("Skipping tpmodel {}: {}", name, ex.toString());
			}
		}

		JsonObject track = read(resources, "track.json");
		JsonObject laying = read(resources, "laying.json");

		Throughput.LOG.info("Loaded {} tpmodels, {} aliases", out.size(), aliases.size());
		return new Source(out, aliases, skipped, track, laying == null ? null : new Laying(laying), gifts, null);
	}

	private static @Nullable JsonObject read(ResourceManager resources, String name) {
		try (Reader reader = resources.openAsReader(Throughput.id(name))) {
			return GsonHelper.parse(reader);
		} catch (IOException | JsonParseException ex) {
			Throughput.LOG.error("Nothing will be as {} says: {}", name, ex.toString());
			return null;
		}
	}

	private record Floor() implements BlockStateModel.UnbakedRoot {
		@Override
		public BlockStateModel bake(BlockState state, ModelBaker baker) {
			return new FloorModel(baker.materials().get(new Material(Look.floor().sprite), () -> "tpmodel"));
		}

		@Override
		public Object visualEqualityGroup(BlockState state) {
			return this;
		}

		@Override
		public void resolveDependencies(Resolver resolver) {
		}
	}

	private record Field() implements BlockStateModel.UnbakedRoot {
		@Override
		public BlockStateModel bake(BlockState state, ModelBaker baker) {
			return new FieldModel(state);
		}

		@Override
		public Object visualEqualityGroup(BlockState state) {
			return state;
		}

		@Override
		public void resolveDependencies(Resolver resolver) {
		}
	}

	private record Root(Source source) implements BlockStateModel.UnbakedRoot {
		@Override
		public BlockStateModel bake(BlockState state, ModelBaker baker) {
			return baker.compute(new Key(this.source, state.getValue(PartBlock.LOOK)));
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
	private record Key(Source source, Look look) implements ModelBaker.SharedOperationKey<BlockStateModel> {
		@Override
		public BlockStateModel compute(ModelBaker baker) {
			Function<Identifier, TextureAtlasSprite> sprites = id -> baker.materials().get(new Material(id), () -> "tpmodel").sprite();
			Models now = current;

			// Every look shares the one set of baked models.
			if (now.source != this.source) {
				current = new Models(this.source, sprites);
			}

			return new PartModel(baker.materials().get(new Material(this.look.sprite), () -> "tpmodel"));
		}

		@Override
		public boolean equals(Object o) {
			return o instanceof Key k && k.source == this.source && k.look == this.look;
		}

		@Override
		public int hashCode() {
			return System.identityHashCode(this.source) + this.look.ordinal();
		}
	}
}
