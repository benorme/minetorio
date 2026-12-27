package dev.throughput.client;

import dev.throughput.Throughput;
import dev.throughput.client.render.DynamicRenderer;
import dev.throughput.client.render.Models;
import dev.throughput.client.render.SimItemModel;
import dev.throughput.nat.ChunkData;
import dev.throughput.nat.Protos;
import dev.throughput.sim.SimEvent;
import dev.throughput.sim.SimHost;
import dev.throughput.world.Surfaces;
import java.util.Locale;
import net.fabricmc.api.ClientModInitializer;
import net.fabricmc.fabric.api.client.event.lifecycle.v1.ClientTickEvents;
import net.fabricmc.fabric.api.client.rendering.v1.level.LevelRenderEvents;
import net.minecraft.client.Minecraft;
import net.minecraft.client.core.registries.BuiltInClientRegistries;
import net.minecraft.client.core.registries.ClientRegistries;
import net.minecraft.client.gui.components.debug.DebugScreenDisplayer;
import net.minecraft.client.gui.components.debug.DebugScreenEntry;
import net.minecraft.client.multiplayer.ClientLevel;
import net.minecraft.core.Registry;
import net.minecraft.resources.ResourceKey;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.chunk.LevelChunk;
import org.jspecify.annotations.Nullable;

public final class ThroughputClient implements ClientModInitializer {
	/** Toggled in the F3 options screen like any vanilla line. */
	public static final ResourceKey<DebugScreenEntry> DEBUG_LINE = ResourceKey.create(ClientRegistries.DEBUG_SCREEN_ENTRY,
			Throughput.id("dynamic_layer"));

	private static volatile @Nullable StaticCache statics;
	private static @Nullable LocalSimClient sim;

	/** The sim this client is looking at, or null. Client thread. */
	public static @Nullable SimClient sim() {
		return sim;
	}

	/** Any thread; null when no sim is open. */
	public static @Nullable StaticCache statics() {
		return statics;
	}

	@Override
	public void onInitializeClient() {
		Models.register();
		Registry.register(BuiltInClientRegistries.ITEM_MODEL_TYPE, Throughput.id("sim_item"), SimItemModel.Unbaked.CODEC);
		Registry.register(BuiltInClientRegistries.DEBUG_SCREEN_ENTRY, DEBUG_LINE, new DebugLine());
		ClientTickEvents.END_CLIENT_TICK.register(ThroughputClient::follow);
		LevelRenderEvents.COLLECT_SUBMITS.register(DynamicRenderer.INSTANCE::submit);
	}

	/** Picks up a sim being opened, replaced or closed. */
	private static void follow(Minecraft mc) {
		SimHost host = mc.level != null && mc.hasSingleplayerServer() ? SimHost.active() : null;

		if (sim == null ? host == null : sim.host == host) {
			return;
		}

		if (host == null) {
			sim = null;
			statics = null;
			return;
		}

		LocalSimClient client = new LocalSimClient(host);
		StaticCache cache = new StaticCache(client);
		client.onEvent(e -> {
			if (statics == cache && e instanceof SimEvent.EntityEvent entity) {
				onEntity(cache, entity);
			}
		});
		sim = client;
		statics = cache;

		// Sections meshed before the sim appeared drew no parts.
		if (mc.level != null && Surfaces.of(mc.level) >= 0) {
			mc.levelExtractor.allChanged();
		}
	}

	private static void onEntity(StaticCache cache, SimEvent.EntityEvent event) {
		ChunkData.Entity e = event.entity();
		Protos.EntityProto p = cache.protos().entity(e.proto());

		if (p == null) {
			return;
		}

		int x0 = e.minX(p);
		int z0 = e.minZ(p);
		int x1 = x0 + e.width(p) - 1;
		int z1 = z0 + e.depth(p) - 1;
		cache.invalidate(event.surface(), x0, z0, x1, z1);

		// The block packet may have been meshed against the old cache already.
		ClientLevel level = Minecraft.getInstance().level;

		if (level != null && Surfaces.of(level) == event.surface()) {
			int y = Surfaces.PART_Y >> 4;
			level.setSectionRangeDirty(x0 >> 4, y, z0 >> 4, x1 >> 4, y, z1 >> 4);
		}
	}

	private static final class DebugLine implements DebugScreenEntry {
		@Override
		public void display(DebugScreenDisplayer out, @Nullable Level level, @Nullable LevelChunk clientChunk,
				@Nullable LevelChunk serverChunk) {
			if (sim != null) {
				DynamicRenderer r = DynamicRenderer.INSTANCE;
				out.addPriorityLine(String.format(Locale.ROOT, "Throughput: %d verts, %.3f ms cpu | sim %.3f ms/tick", r.vertices(),
						r.millis(), sim.stats().avgTickNanos() / 1e6));
			}
		}
	}
}
