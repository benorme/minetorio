package dev.throughput;

import com.mojang.serialization.Codec;
import dev.throughput.bar.Toolbar;
import dev.throughput.nat.ChunkData;
import dev.throughput.nat.Land;
import dev.throughput.nat.NativeWorld;
import dev.throughput.nat.Protos;
import dev.throughput.sim.GatherPayload;
import dev.throughput.sim.GoodsPayload;
import dev.throughput.sim.HandPayload;
import dev.throughput.sim.HandsPayload;
import dev.throughput.sim.Action;
import dev.throughput.sim.ActionPayload;
import dev.throughput.sim.AnswerPayload;
import dev.throughput.sim.AskPayload;
import dev.throughput.sim.OpenPayload;
import dev.throughput.sim.PickPayload;
import dev.throughput.sim.PlacePayload;
import dev.throughput.sim.Service;
import dev.throughput.sim.SimHost;
import dev.throughput.sim.Statistics;
import dev.throughput.sim.VersionPayload;
import dev.throughput.world.Dig;
import dev.throughput.world.FactoryLand;
import dev.throughput.world.FieldBlock;
import dev.throughput.world.FieldFeature;
import dev.throughput.world.Gallery;
import dev.throughput.world.GalleryGenerator;
import dev.throughput.world.GroundBlock;
import dev.throughput.world.OreBlock;
import dev.throughput.world.PartBlock;
import dev.throughput.world.Reach;
import dev.throughput.world.Scale;
import dev.throughput.world.SimChunkGenerator;
import dev.throughput.world.SimMenu;
import dev.throughput.world.Sites;
import dev.throughput.world.Surfaces;
import dev.throughput.world.WorldKind;
import java.io.IOException;
import java.io.UncheckedIOException;
import java.util.EnumMap;
import java.util.List;
import java.util.Map;
import java.util.function.BiPredicate;
import java.util.function.Function;
import net.fabricmc.api.ModInitializer;
import net.fabricmc.fabric.api.biome.v1.BiomeModifications;
import net.fabricmc.fabric.api.biome.v1.BiomeSelectors;
import net.fabricmc.fabric.api.command.v2.CommandRegistrationCallback;
import net.fabricmc.fabric.api.entity.event.v1.ServerPlayerEvents;
import net.fabricmc.fabric.api.event.lifecycle.v1.ServerChunkEvents;
import net.fabricmc.fabric.api.event.lifecycle.v1.ServerLifecycleEvents;
import net.fabricmc.fabric.api.event.lifecycle.v1.ServerTickEvents;
import net.fabricmc.fabric.api.event.player.PlayerBlockBreakEvents;
import net.fabricmc.fabric.api.event.player.UseBlockCallback;
import net.fabricmc.fabric.api.menu.v1.ExtendedMenuType;
import net.fabricmc.fabric.api.networking.v1.PayloadTypeRegistry;
import net.fabricmc.fabric.api.networking.v1.ServerPlayNetworking;
import net.fabricmc.loader.api.FabricLoader;
import net.minecraft.ChatFormatting;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Registry;
import net.minecraft.core.component.DataComponentType;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.core.registries.Registries;
import net.minecraft.network.chat.Component;
import net.minecraft.network.codec.ByteBufCodecs;
import net.minecraft.resources.Identifier;
import net.minecraft.resources.ResourceKey;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.stats.Stats;
import net.minecraft.util.Prediction;
import net.minecraft.world.InteractionHand;
import net.minecraft.world.InteractionResult;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.inventory.MenuType;
import net.minecraft.world.item.Item;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.context.UseOnContext;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.block.state.BlockBehaviour;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.levelgen.GenerationStep;
import net.minecraft.world.level.material.MapColor;
import net.minecraft.world.level.material.PushReaction;
import net.minecraft.world.level.storage.LevelResource;
import org.jspecify.annotations.Nullable;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public final class Throughput implements ModInitializer {
	public static final String MOD_ID = "throughput";
	public static final Logger LOG = LoggerFactory.getLogger("Throughput");

	/** Which sim item a {@link #ITEM} stack is, by prototype name. */
	public static final DataComponentType<String> SIM_ITEM = Registry.register(BuiltInRegistries.DATA_COMPONENT_TYPE, id("sim_item"),
			DataComponentType.<String>builder().persistent(Codec.string(1, 200)).networkSynchronized(ByteBufCodecs.stringUtf8(200)).build());

	/** Its quality by name; absent on ordinary items. */
	public static final DataComponentType<String> SIM_QUALITY = Registry.register(BuiltInRegistries.DATA_COMPONENT_TYPE, id("sim_quality"),
			DataComponentType.<String>builder().persistent(Codec.string(1, 200)).networkSynchronized(ByteBufCodecs.stringUtf8(200)).build());

	public static final MenuType<SimMenu> MENU = Registry.register(BuiltInRegistries.MENU, id("machine"),
			new ExtendedMenuType<>(SimMenu::new, SimMenu.Target.CODEC));

	/** The client's part of using an item that builds something; tells whether there was somewhere to build. */
	public static BiPredicate<Player, InteractionHand> placer = (player, hand) -> false;

	public static final Block PART = block("part", PartBlock::new, 0.4f,
			BlockBehaviour.Properties.of().noOcclusion().isSuffocating((s, l, p) -> false).isViewBlocking((s, l, p, e) -> false).pushReaction(PushReaction.IMMOVEABLE).mapColor(s -> s.getValue(PartBlock.LOOK).map));
	public static final Block ORE = block("ore", OreBlock::new, -1,
			BlockBehaviour.Properties.of().noOcclusion().noCollision().replaceable().pushReaction(PushReaction.POPPED).mapColor(s -> s.getValue(PartBlock.LOOK).map));
	/** The ground of the fields of ore in ordinary worlds. */
	public static final Map<Land.Ore, FieldBlock> FIELDS = fields();
	/** Indexed by the {@code GROUND_*} codes of the C ABI. */
	public static final List<Block> GROUND = List.of(
			ground("soil", MapColor.DIRT),
			ground("turf", MapColor.PODZOL),
			ground("sand", MapColor.SAND),
			ground("rock", MapColor.COLOR_GRAY),
			ground("paved", MapColor.STONE),
			ground("water", MapColor.WATER),
			ground("path", MapColor.DEEPSLATE),
			ground("lava", MapColor.NETHER));
	/** Everything put down on or in place of the ground: see {@link dev.throughput.world.Laid}. */
	public static final Block LAID = ground("laid", MapColor.STONE);
	public static final Item ITEM = item();

	public static Identifier id(String path) {
		return Identifier.fromNamespaceAndPath(MOD_ID, path);
	}

	private static Block ground(String name, MapColor color) {
		return block("ground_" + name, GroundBlock::new, -1, BlockBehaviour.Properties.of().pushReaction(PushReaction.IMMOVEABLE).mapColor(color));
	}

	private static Map<Land.Ore, FieldBlock> fields() {
		Map<Land.Ore, FieldBlock> out = new EnumMap<>(Land.Ore.class);

		for (Land.Ore ore : Land.Ore.values()) {
			// A pickaxe gets out of one what it would out of this block of Minecraft's. For the others it takes a drill.
			Block like = switch (ore) {
				case IRON -> Blocks.IRON_ORE;
				case COPPER -> Blocks.COPPER_ORE;
				case COAL -> Blocks.COAL_ORE;
				case STONE -> Blocks.STONE;
				case URANIUM, OIL -> null;
			};
			MapColor map = switch (ore) {
				case IRON -> MapColor.RAW_IRON;
				case COPPER -> MapColor.COLOR_ORANGE;
				case COAL -> MapColor.COLOR_BLACK;
				case STONE -> MapColor.STONE;
				case URANIUM -> MapColor.GLOW_LICHEN;
				case OIL -> MapColor.TERRACOTTA_BLACK;
			};
			ResourceKey<Block> key = ResourceKey.create(Registries.BLOCK, id(ore.resource + "_field"));
			BlockBehaviour.Properties props = BlockBehaviour.Properties.of().strength(like == null ? -1 : 3, 3_600_000).requiresCorrectToolForDrops()
					.pushReaction(PushReaction.IMMOVEABLE).mapColor(map).setId(key);
			out.put(ore, Registry.register(BuiltInRegistries.BLOCK, key, new FieldBlock(like == null ? props.noLootTable() : props.overrideLootTable(like.getLootTable()), ore)));
		}

		return out;
	}

	private static Block block(String name, Function<BlockBehaviour.Properties, Block> make, float hardness, BlockBehaviour.Properties props) {
		ResourceKey<Block> key = ResourceKey.create(Registries.BLOCK, id(name));
		return Registry.register(BuiltInRegistries.BLOCK, key, make.apply(props.strength(hardness, 3_600_000).noLootTable().setId(key)));
	}

	private static boolean holds(ServerPlayer player, InteractionHand hand) {
		return player.getItemInHand(hand).has(SIM_ITEM);
	}

	private static Item item() {
		ResourceKey<Item> key = ResourceKey.create(Registries.ITEM, id("item"));
		return Registry.register(BuiltInRegistries.ITEM, key, new Item(new Item.Properties().setId(key)) {
			@Override
			public Component getName(ItemStack stack) {
				String name = stack.get(SIM_ITEM);
				String quality = stack.get(SIM_QUALITY);
				return name == null ? super.getName(stack) : quality == null ? Names.of(Names.Kind.ITEM, name)
						: Component.empty().append(Names.of(Names.Kind.ITEM, name)).append(" (").append(Names.of(Names.Kind.QUALITY, quality)).append(")");
			}

			/** Building is asked for by the client, which knows what its outline showed. */
			@Override
			public InteractionResult useOn(UseOnContext context) {
				return use(context.getLevel(), context.getPlayer(), context.getHand());
			}

			/** Over deep water the game finds no block to use it on. */
			@Override
			public InteractionResult use(Level level, Player player, InteractionHand hand) {
				if (SimHost.active() == null && player instanceof ServerPlayer p && holds(p, hand)) {
					p.sendOverlayMessage(Component.literal("There are no machines in this world yet: /throughput says how to get them"));
				}

				return SimHost.active() != null && (!level.isClientSide() || placer.test(player, hand)) ? InteractionResult.SUCCESS : InteractionResult.PASS;
			}
		});
	}

	/** The Minecraft form of a sim item. Equal items always stack. */
	public static ItemStack stack(Protos protos, int item, int quality, int count) {
		return stack(protos.item(item).name(), quality != protos.baseQuality && quality < protos.qualities.size() ? protos.qualities.get(quality).name() : null, count);
	}

	/** {@code quality} is null for the ordinary one. */
	public static ItemStack stack(String item, @Nullable String quality, int count) {
		ItemStack stack = new ItemStack(ITEM, count);
		stack.set(SIM_ITEM, item);

		if (quality != null) {
			stack.set(SIM_QUALITY, quality);
		}

		return stack;
	}


	/** Hands out copies of {@code one} in stacks Minecraft accepts; overflow is dropped at the feet. */
	public static void give(ServerPlayer player, ItemStack one, int count) {
		while (count > 0) {
			int n = Math.min(count, one.getMaxStackSize());
			player.getInventory().placeItemBackInInventory(one.copyWithCount(n), Prediction.SERVER_ONLY);
			count -= n;
		}
	}

	/** Breaking a machine asks the sim to take it down; the block goes when it has. */
	private static boolean onBreak(Level level, Player player, BlockPos pos, BlockState state) {
		SimHost host = SimHost.active();

		if (state.getBlock() instanceof FieldBlock && level instanceof ServerLevel server && player instanceof ServerPlayer who && !who.preventsBlockDrops()) {
			Dig.piece(server, who, pos, state);
			return false;
		}

		if (level instanceof ServerLevel server && player instanceof ServerPlayer who && !who.preventsBlockDrops() && Dig.lying(server, who, pos)) {
			return false;
		}

		if (state.is(PART) && host != null && player instanceof ServerPlayer server) {
			ChunkData.Entity e = host.at(level, pos);

			if (e != null) {
				host.push(server, Action.mine(e.id()), false);
				return false;
			}
		}

		// Outside a world of the sim's own, one that no machine answers for is left over: from a factory that was closed.
		return Surfaces.of(level) < 0 && level.dimension() != Gallery.DIMENSION || !state.is(PART) && !state.is(LAID) && !GROUND.contains(state.getBlock());
	}

	@Override
	public void onInitialize() {
		OldName.computer(FabricLoader.getInstance().getGameDir(), FabricLoader.getInstance().getConfigDir());

		try {
			NativeWorld.loadLibrary(FabricLoader.getInstance().getGameDir().resolve(".cache").resolve(MOD_ID));
		} catch (IOException | RuntimeException | UnsatisfiedLinkError e) {
			// The game still runs; `/throughput open` then explains what is missing.
			LOG.error("The native core could not be loaded", e);
		}

		Registry.register(BuiltInRegistries.CHUNK_GENERATOR, id("sim"), SimChunkGenerator.CODEC);
		Registry.register(BuiltInRegistries.CHUNK_GENERATOR, id("gallery"), GalleryGenerator.CODEC);
		Registry.register(BuiltInRegistries.FEATURE_TYPE, id("ore_field"), FieldFeature.CODEC);
		// In a step that Minecraft has nothing in, or everything it does in that would come out in other places.
		BiomeModifications.addFeature(BiomeSelectors.foundInOverworld(), GenerationStep.Decoration.STRONGHOLDS, ResourceKey.create(Registries.PLACED_FEATURE, id("ore_field")));
		CommandRegistrationCallback.EVENT.register((dispatcher, context, selection) -> TpCommands.register(dispatcher));

		PayloadTypeRegistry.serverboundPlay().register(ActionPayload.TYPE, ActionPayload.CODEC);
		ServerPlayNetworking.registerGlobalReceiver(ActionPayload.TYPE, (payload, context) -> {
			SimHost host = SimHost.active();

			if (host != null && Surfaces.shown(context.player().level())) {
				host.push(context.player(), payload.action(), payload.cursor());
			}
		});

		PayloadTypeRegistry.serverboundPlay().register(PlacePayload.TYPE, PlacePayload.CODEC);
		ServerPlayNetworking.registerGlobalReceiver(PlacePayload.TYPE, (payload, context) -> {
			SimHost host = SimHost.active();

			if (host != null) {
				host.place(context.player(), payload);
			}
		});

		PayloadTypeRegistry.serverboundPlay().register(OpenPayload.TYPE, OpenPayload.CODEC);
		ServerPlayNetworking.registerGlobalReceiver(OpenPayload.TYPE, (payload, context) -> OpenPayload.handle(payload, context.player()));
		PayloadTypeRegistry.serverboundPlay().register(PickPayload.TYPE, PickPayload.CODEC);
		ServerPlayNetworking.registerGlobalReceiver(PickPayload.TYPE, (payload, context) -> PickPayload.handle(payload, context.player()));

		PayloadTypeRegistry.clientboundPlay().register(GoodsPayload.TYPE, GoodsPayload.CODEC);

		PayloadTypeRegistry.serverboundPlay().register(GatherPayload.TYPE, GatherPayload.CODEC);
		ServerPlayNetworking.registerGlobalReceiver(GatherPayload.TYPE, (payload, context) -> {
			SimHost host = SimHost.active();

			if (host != null) {
				host.gather(context.player());
			}
		});

		PayloadTypeRegistry.clientboundPlay().register(HandsPayload.TYPE, HandsPayload.CODEC);
		PayloadTypeRegistry.serverboundPlay().register(HandPayload.TYPE, HandPayload.CODEC);
		ServerPlayNetworking.registerGlobalReceiver(HandPayload.TYPE, (payload, context) -> {
			SimHost host = SimHost.active();

			if (host != null) {
				host.hand(context.player(), payload);
			}
		});

		PayloadTypeRegistry.serverboundPlay().register(AskPayload.TYPE, AskPayload.CODEC);
		PayloadTypeRegistry.clientboundPlay().register(AnswerPayload.TYPE, AnswerPayload.CODEC);
		ServerPlayNetworking.registerGlobalReceiver(AskPayload.TYPE, (payload, context) -> Statistics.asked(context.player(), payload));

		VersionPayload.register();
		Toolbar.register();
		CreativeTab.register();
		UseBlockCallback.EVENT.register((player, level, hand, hit) -> Reach.tooFar(player, level, hand, hit) ? InteractionResult.FAIL : InteractionResult.PASS);
		PlayerBlockBreakEvents.BEFORE.register((level, player, pos, state, blockEntity) -> onBreak(level, player, pos, state));
		// Not when the connection is made: the server does not list the player yet then, and what is owed found nobody.
		ServerPlayerEvents.AFTER_RESPAWN.register((old, player, alive) -> {
			SimHost host = SimHost.active();

			if (host != null) {
				host.joined(player);
			}
		});
		ServerPlayerEvents.JOIN.register(player -> {
			SimHost host = SimHost.active();

			if (host != null) {
				host.joined(player);
				host.news().forEach(line -> player.sendSystemMessage(Component.literal(line).withStyle(ChatFormatting.GOLD)));

				// Who has never left has never been here before.
				if (player.gameMode().isSurvival() && player.getStats().getValue(Stats.CUSTOM.get(Stats.LEAVE_GAME)) == 0
						&& (WorldKind.now().kind() == WorldKind.Kind.FLAT || Sites.grows(player.level()))) {
					// Of ore nobody says anything: it is found with one's eyes and the map, as in the original. The owner's word.
					player.sendSystemMessage(Component.literal("Press ").append(Component.keybind("key.throughput.hands")).append(" to make machines by hand").withStyle(ChatFormatting.GRAY));
				}
			} else if (SimHost.unopened() != null) {
				player.sendSystemMessage(Component.literal(SimHost.unopened()).withStyle(ChatFormatting.RED));
			} else if (SimHost.unread() != null) {
				player.sendSystemMessage(SimHost.unread());
			} else if (SimHost.unheard()) {
				TpCommands.about(player.level().getServer().isDedicatedServer()).forEach(player::sendSystemMessage);
			}
		});
		ServerPlayerEvents.LEAVE.register(player -> {
			SimHost host = SimHost.active();

			if (host != null) {
				host.left(player);
			}
		});
		ServerLifecycleEvents.SERVER_STOPPING.register(server -> {
			SimHost host = SimHost.active();

			if (host != null) {
				host.quiesce();
			}
		});
		ServerLifecycleEvents.SERVER_STARTING.register(server -> {
			try {
				OldName.world(server.getWorldPath(LevelResource.ROOT).toAbsolutePath().normalize());
			} catch (IOException e) {
				// Who plays alone has been told before the server was made. A server says it in its log and does not start.
				throw new UncheckedIOException(e.getMessage(), e);
			}
		});
		ServerLifecycleEvents.SERVER_STARTING.register(WorldKind::starting);
		ServerLifecycleEvents.SERVER_STARTED.register(SimHost::resume);
		ServerLifecycleEvents.SERVER_STARTED.register(WorldKind::started);
		ServerLifecycleEvents.SERVER_STARTED.register(server -> Service.begin(FabricLoader.getInstance().getConfigDir()));
		ServerLifecycleEvents.SERVER_STOPPING.register(server -> Service.end());
		ServerLifecycleEvents.AFTER_SAVE.register((server, flush, force) -> {
			SimHost host = SimHost.active();

			if (host != null) {
				host.save(flush);
			}
		});
		ServerLifecycleEvents.SERVER_STOPPED.register(server -> SimHost.shutdown());
		ServerTickEvents.END_SERVER_TICK.register(server -> {
			SimHost host = SimHost.active();

			if (host != null) {
				host.serverTick();
			}

			if (server.getTickCount() % 20 == 0) {
				FactoryLand.feed(server);
			}
		});
		ServerChunkEvents.CHUNK_LOAD.register((level, chunk, generated) -> {
			SimHost host = SimHost.active();

			if (host != null) {
				host.sync().loaded(level, chunk.getPos());
			}
		});
	}
}
