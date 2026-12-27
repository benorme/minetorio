package dev.throughput;

import dev.throughput.nat.NativeWorld;
import dev.throughput.nat.Protos;
import dev.throughput.sim.ActionPayload;
import dev.throughput.sim.SimHost;
import dev.throughput.world.GalleryGenerator;
import dev.throughput.world.PartBlock;
import dev.throughput.world.SimChunkGenerator;
import dev.throughput.world.Surfaces;
import java.io.IOException;
import java.util.List;
import java.util.function.Function;
import com.mojang.serialization.Codec;
import net.fabricmc.api.ModInitializer;
import net.fabricmc.fabric.api.command.v2.CommandRegistrationCallback;
import net.fabricmc.fabric.api.event.lifecycle.v1.ServerChunkEvents;
import net.fabricmc.fabric.api.event.lifecycle.v1.ServerLifecycleEvents;
import net.fabricmc.fabric.api.event.lifecycle.v1.ServerTickEvents;
import net.fabricmc.fabric.api.networking.v1.PayloadTypeRegistry;
import net.fabricmc.fabric.api.networking.v1.ServerPlayNetworking;
import net.fabricmc.loader.api.FabricLoader;
import net.minecraft.core.Registry;
import net.minecraft.core.component.DataComponentType;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.core.registries.Registries;
import net.minecraft.network.codec.ByteBufCodecs;
import net.minecraft.network.chat.Component;
import net.minecraft.resources.Identifier;
import net.minecraft.resources.ResourceKey;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.util.Prediction;
import net.minecraft.world.item.Item;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.state.BlockBehaviour;
import net.minecraft.world.level.material.MapColor;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public final class Throughput implements ModInitializer {
	public static final String MOD_ID = "throughput";
	public static final Logger LOG = LoggerFactory.getLogger("Throughput");

	/** Which sim item a {@link #ITEM} stack is, by prototype name. */
	public static final DataComponentType<String> SIM_ITEM = Registry.register(BuiltInRegistries.DATA_COMPONENT_TYPE, id("sim_item"),
			DataComponentType.<String>builder().persistent(Codec.string(1, 200)).networkSynchronized(ByteBufCodecs.stringUtf8(200)).build());

	public static final Block PART = block("part", PartBlock::new,
			BlockBehaviour.Properties.of().noOcclusion().mapColor(s -> s.getValue(PartBlock.LOOK).map));
	/** Indexed by the {@code GROUND_*} codes of the C ABI, then the mod's own. */
	public static final List<Block> GROUND = List.of(
			ground("soil", MapColor.DIRT),
			ground("turf", MapColor.COLOR_GREEN),
			ground("sand", MapColor.SAND),
			ground("rock", MapColor.STONE),
			ground("paved", MapColor.COLOR_LIGHT_GRAY),
			ground("water", MapColor.WATER),
			ground("path", MapColor.TERRACOTTA_WHITE));
	public static final Item ITEM = item();

	public static Identifier id(String path) {
		return Identifier.fromNamespaceAndPath(MOD_ID, path);
	}

	private static Block ground(String name, MapColor color) {
		return block("ground_" + name, Block::new, BlockBehaviour.Properties.of().mapColor(color));
	}

	private static Block block(String name, Function<BlockBehaviour.Properties, Block> make, BlockBehaviour.Properties props) {
		ResourceKey<Block> key = ResourceKey.create(Registries.BLOCK, id(name));
		// Players change the factory through actions, never by breaking blocks.
		return Registry.register(BuiltInRegistries.BLOCK, key, make.apply(props.strength(-1, 3_600_000).noLootTable().setId(key)));
	}

	private static Item item() {
		ResourceKey<Item> key = ResourceKey.create(Registries.ITEM, id("item"));
		return Registry.register(BuiltInRegistries.ITEM, key, new Item(new Item.Properties().setId(key)) {
			@Override
			public Component getName(ItemStack stack) {
				String name = stack.get(SIM_ITEM);
				return name == null ? super.getName(stack) : Names.of(name);
			}
		});
	}

	public static ItemStack stack(String simItem, int count) {
		ItemStack stack = new ItemStack(ITEM, count);
		stack.set(SIM_ITEM, simItem);
		return stack;
	}

	/** Hands out sim items in stacks Minecraft accepts; overflow is dropped. */
	public static void give(ServerPlayer player, Protos.ItemProto item, int count) {
		while (count > 0) {
			int n = Math.min(count, ITEM.getDefaultMaxStackSize());
			player.getInventory().placeItemBackInInventory(stack(item.name(), n), Prediction.SERVER_ONLY);
			count -= n;
		}
	}

	@Override
	public void onInitialize() {
		try {
			NativeWorld.loadLibrary(FabricLoader.getInstance().getGameDir().resolve(".cache").resolve(MOD_ID));
		} catch (IOException | RuntimeException | UnsatisfiedLinkError e) {
			// The game still runs; `/throughput open` then explains what is missing.
			LOG.error("The native core could not be loaded", e);
		}

		Registry.register(BuiltInRegistries.CHUNK_GENERATOR, id("sim"), SimChunkGenerator.CODEC);
		Registry.register(BuiltInRegistries.CHUNK_GENERATOR, id("gallery"), GalleryGenerator.CODEC);
		CommandRegistrationCallback.EVENT.register((dispatcher, context, selection) -> TpCommands.register(dispatcher));

		PayloadTypeRegistry.serverboundPlay().register(ActionPayload.TYPE, ActionPayload.CODEC);
		ServerPlayNetworking.registerGlobalReceiver(ActionPayload.TYPE, (payload, context) -> {
			SimHost host = SimHost.active();

			if (host != null && Surfaces.of(context.player().level()) >= 0) {
				host.push(context.player(), payload.action());
			}
		});

		ServerLifecycleEvents.SERVER_STARTED.register(SimHost::resume);
		ServerLifecycleEvents.AFTER_SAVE.register((server, flush, force) -> {
			SimHost host = SimHost.active();

			if (host != null) {
				host.save();
			}
		});
		ServerLifecycleEvents.SERVER_STOPPED.register(server -> SimHost.shutdown());
		ServerTickEvents.END_SERVER_TICK.register(server -> {
			SimHost host = SimHost.active();

			if (host != null) {
				host.serverTick();
			}
		});
		ServerChunkEvents.CHUNK_LOAD.register((level, chunk, generated) -> {
			SimHost host = SimHost.active();
			int surface = host == null ? -1 : Surfaces.of(level);

			if (surface >= 0) {
				host.sync().markLoaded(surface, chunk.getPos());
			}
		});
	}
}
