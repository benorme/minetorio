package dev.throughput.client;

import dev.throughput.Throughput;
import dev.throughput.client.render.Distance;
import dev.throughput.client.render.DynamicRenderer;
import dev.throughput.client.render.GalleryLabels;
import dev.throughput.client.render.Models;
import dev.throughput.client.render.PartModel;
import dev.throughput.client.render.SimItemModel;
import dev.throughput.client.screen.SimScreens;
import dev.throughput.nat.ChunkData;
import dev.throughput.nat.Layout;
import dev.throughput.nat.Protos;
import dev.throughput.sim.SimEvent;
import dev.throughput.sim.SimHost;
import dev.throughput.world.Gallery;
import dev.throughput.world.Scale;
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

	/** What the current level shows, and where it is in that sim. */
	public record View(SimClient sim, StaticCache statics, int surface, ResourceKey<Level> dimension) {
	}

	/** Ticks between looks at how much ore is left in a chunk, one chunk at a time. */
	private static final int LOOK_AT_ORE = 5;

	private static volatile @Nullable View view;
	/** Kept while the player is elsewhere, so its event listener stays the only one. */
	private static @Nullable LocalSimClient local;
	private static @Nullable StaticCache localStatics;

	/** The sim shown in the level the client is in, or null. Client thread. */
	public static @Nullable SimClient sim() {
		View v = view;
		return v == null ? null : v.sim;
	}

	/** Any thread. Null unless {@code level} shows a sim. */
	public static @Nullable View view(@Nullable Level level) {
		View v = view;
		return v == null || level == null || level.dimension() != v.dimension ? null : v;
	}

	@Override
	public void onInitializeClient() {
		Models.register();
		Registry.register(BuiltInClientRegistries.ITEM_MODEL_TYPE, Throughput.id("sim_item"), SimItemModel.Unbaked.CODEC);
		Registry.register(BuiltInClientRegistries.DEBUG_SCREEN_ENTRY, DEBUG_LINE, new DebugLine());
		ClientTickEvents.END_CLIENT_TICK.register(ThroughputClient::follow);
		ClientTickEvents.END_CLIENT_TICK.register(Distance::follow);
		LevelRenderEvents.COLLECT_SUBMITS.register(DynamicRenderer.INSTANCE::submit);
		LevelRenderEvents.AFTER_SOLID_FEATURES.register(DynamicRenderer.INSTANCE::drawKept);
		LevelRenderEvents.COLLECT_SUBMITS.register(GalleryLabels::submit);
		Interaction.register();
		SimScreens.register();
	}

	/** Picks up a sim being opened, replaced or closed, and changes of level. */
	private static void follow(Minecraft mc) {
		SimHost host = mc.level != null && mc.hasSingleplayerServer() ? SimHost.active() : null;

		if (local == null ? host != null : local.host != host) {
			if (local != null) {
				local.close();
			}

			local = host == null ? null : new LocalSimClient(host);
			StaticCache cache = local == null ? null : new StaticCache(local);
			localStatics = cache;

			if (local != null) {
				local.onEvent(e -> {
					if (localStatics == cache && e instanceof SimEvent.CreatureDied d) {
						DynamicRenderer.INSTANCE.died(d);
					} else if (localStatics == cache && e instanceof SimEvent.EntityEvent entity) {
						onEntity(local, cache, entity);
					} else if (localStatics == cache && e instanceof SimEvent.OreGone o) {
						cache.invalidate(o.surface(), o.x(), o.z(), o.x(), o.z());
						// The tiles round it are the edge of the patch now.
						redraw(o.surface(), Surfaces.PART_Y, o.x() - 1, o.z() - 1, o.x() + 1, o.z() + 1);
					} else if (localStatics == cache && e instanceof SimEvent.TilesChanged t) {
						int x = t.cx() * Layout.CHUNK;
						int z = t.cz() * Layout.CHUNK;
						cache.invalidate(t.surface(), x, z, x, z);
						// Floors are laid by what is beside them, corners too.
						redraw(t.surface(), Surfaces.GROUND_Y, x - 1, z - 1, x + Layout.CHUNK, z + Layout.CHUNK);
					}
				});
			}
		}

		if (localStatics != null && mc.level != null && !mc.isPaused() && mc.level.getGameTime() % LOOK_AT_ORE == 0) {
			localStatics.dwindle((surface, x, z) -> {
				if (mc.level != null && Surfaces.of(mc.level) == surface) {
					mc.level.setSectionRangeDirty(x, Surfaces.PART_Y >> 4, z, x, Surfaces.PART_Y >> 4, z);
				}
			});
		}

		ClientLevel level = mc.level;
		View old = view;
		View now = null;

		if (level != null && level.dimension() == Gallery.DIMENSION) {
			boolean same = old != null && old.sim instanceof GallerySimClient;
			SimClient gallery = same ? old.sim : new GallerySimClient();
			now = same ? old : new View(gallery, new StaticCache(gallery), 0, Gallery.DIMENSION);
		} else if (level != null && local != null && Surfaces.of(level) >= 0) {
			boolean same = old != null && old.sim == local && old.dimension == level.dimension();
			now = same ? old : new View(local, localStatics, Surfaces.of(level), level.dimension());
		}

		if (now != old) {
			view = now;

			// Sections meshed before the sim appeared drew no parts.
			if (now != null) {
				mc.levelExtractor.allChanged();
			}
		}
	}

	private static void onEntity(SimClient sim, StaticCache cache, SimEvent.EntityEvent event) {
		ChunkData.Entity e = event.entity();
		Protos.EntityProto p = sim.entity(e.proto());

		if (p == null) {
			return;
		}

		int x0 = e.minX(p);
		int z0 = e.minZ(p);
		int x1 = x0 + e.width(p) - 1;
		int z1 = z0 + e.depth(p) - 1;
		cache.invalidate(event.surface(), x0, z0, x1, z1);

		// What stands next to it may show a side now that it hid before.
		int by = PartModel.joins(p) && Models.current().get(p).touches() ? 1 : 0;
		redraw(event.surface(), Surfaces.PART_Y, x0 - by, z0 - by, x1 + by, z1 + by);
	}

	/** Meshes the game's chunks under these tiles again: a block packet may have been meshed against the old cache already. */
	private static void redraw(int surface, int y, int x0, int z0, int x1, int z1) {
		ClientLevel level = Minecraft.getInstance().level;

		if (level != null && Surfaces.of(level) == surface) {
			level.setSectionRangeDirty(Scale.gameChunk(x0), y >> 4, Scale.gameChunk(z0), Scale.gameChunk(x1), y >> 4, Scale.gameChunk(z1));
		}
	}

	private static final class DebugLine implements DebugScreenEntry {
		@Override
		public void display(DebugScreenDisplayer out, @Nullable Level level, @Nullable LevelChunk clientChunk,
				@Nullable LevelChunk serverChunk) {
			SimClient sim = sim();

			if (sim != null) {
				DynamicRenderer r = DynamicRenderer.INSTANCE;
				out.addPriorityLine(String.format(Locale.ROOT, "Throughput: %d + %d verts, %.3f ms cpu | sim %.3f ms/tick", r.vertices(),
						r.kept(), r.millis(), sim.stats().avgTickNanos() / 1e6));
			}
		}
	}
}
