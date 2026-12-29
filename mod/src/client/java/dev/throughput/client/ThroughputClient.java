package dev.throughput.client;

import dev.throughput.Goods;
import dev.throughput.Names;
import dev.throughput.Throughput;
import dev.throughput.client.bar.Bar;
import dev.throughput.client.map.SmallMap;
import dev.throughput.client.render.Distance;
import dev.throughput.client.render.DynamicRenderer;
import dev.throughput.client.render.GalleryLabels;
import dev.throughput.client.render.MachinePicture;
import dev.throughput.client.render.Models;
import dev.throughput.client.render.PartModel;
import dev.throughput.client.render.SimItemModel;
import dev.throughput.client.saves.Saves;
import dev.throughput.client.screen.ResearchScreen;
import dev.throughput.client.screen.Shelf;
import dev.throughput.client.screen.SimScreens;
import dev.throughput.mixin.CreativeModeTabsAccessor;
import dev.throughput.nat.ChunkData;
import dev.throughput.nat.Layout;
import dev.throughput.nat.Protos;
import dev.throughput.sim.GoodsPayload;
import dev.throughput.sim.SimEvent;
import dev.throughput.sim.SimHost;
import dev.throughput.world.Gallery;
import dev.throughput.world.PartBlock;
import dev.throughput.world.Scale;
import dev.throughput.world.Surfaces;
import dev.throughput.world.TrackPath;
import dev.throughput.world.Volume;
import java.util.Locale;
import java.util.Map;
import net.fabricmc.api.ClientModInitializer;
import net.fabricmc.fabric.api.client.event.lifecycle.v1.ClientLifecycleEvents;
import net.fabricmc.fabric.api.client.event.lifecycle.v1.ClientTickEvents;
import net.fabricmc.fabric.api.client.networking.v1.ClientPlayNetworking;
import net.fabricmc.fabric.api.client.rendering.v1.level.LevelRenderEvents;
import net.minecraft.client.Minecraft;
import net.minecraft.client.gui.components.toasts.SystemToast;
import net.minecraft.network.chat.Component;
import net.minecraft.client.core.registries.BuiltInClientRegistries;
import net.minecraft.client.core.registries.ClientRegistries;
import net.minecraft.client.gui.components.debug.DebugScreenDisplayer;
import net.minecraft.client.gui.components.debug.DebugScreenEntry;
import net.minecraft.client.multiplayer.ClientLevel;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Registry;
import net.minecraft.resources.ResourceKey;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.chunk.LevelChunk;
import org.jspecify.annotations.Nullable;

public final class ThroughputClient implements ClientModInitializer {
	/** Toggled in the F3 options screen like any vanilla line. */
	public static final ResourceKey<DebugScreenEntry> DEBUG_LINE = ResourceKey.create(ClientRegistries.DEBUG_SCREEN_ENTRY,
			Throughput.id("dynamic_layer"));

	/** What the current level shows, and where it is in that sim: which surface, whose machines stand on {@code y}. */
	public record View(SimClient sim, StaticCache statics, int surface, ResourceKey<Level> dimension, int y) implements PartBlock.Finder {
		@Override
		public ChunkData.@Nullable Entity at(int surface, BlockPos block) {
			return this.sim.protos() == null ? null : this.statics.peekAt(surface, block);
		}

		@Override
		public Protos protos() {
			return this.sim.protos();
		}
	}

	/** Ticks between looks at how much ore is left in a chunk, one chunk at a time. */
	private static final int LOOK_AT_ORE = 5;

	private static volatile @Nullable View view;
	/** The level this has seen before, even if it shows no sim. */
	private static @Nullable ClientLevel followed;
	/** Kept while the player is elsewhere, so its event listener stays the only one. */
	private static @Nullable LocalSimClient local;
	private static @Nullable StaticCache localStatics;

	/** The sim shown in the level the client is in, or null. Client thread. */
	public static @Nullable SimClient sim() {
		View v = view;
		return v == null ? null : v.sim;
	}

	/** The sim there is, whether or not the level shows any of it; null if none. Client thread. */
	public static @Nullable SimClient any() {
		return local;
	}

	/** Any thread. Null unless {@code level} shows a sim. In an ordinary world this is the sheet nearest to the player. */
	public static @Nullable View view(@Nullable Level level) {
		View v = view;
		return v == null || level == null || level.dimension() != v.dimension ? null : v;
	}

	/** Any thread. What has machines standing on a height, or null. */
	public static @Nullable View view(@Nullable Level level, int y) {
		View v = view(level);

		if (v == null || v.y == y) {
			return v;
		}

		for (Surfaces.Sheet s : Surfaces.in(level)) {
			if (s.y() == y) {
				return new View(v.sim, v.statics, s.surface(), v.dimension, y);
			}
		}

		return null;
	}

	/** The entity a block belongs to, or null; null too while its chunk is not at hand. */
	public static ChunkData.@Nullable Entity entity(@Nullable Level level, BlockPos pos) {
		View v = view(level);

		if (v == null) {
			return null;
		}

		int surface = v.sim instanceof GallerySimClient ? v.surface : Surfaces.at(level, pos.getY(), s -> v.statics.peekAt(s, pos) != null);
		return surface < 0 ? null : v.statics.peekAt(surface, pos);
	}

	/** The entity a block belongs to, or -1. Bent track lies outside its footprint, and is found by its course. */
	public static int id(@Nullable Level level, BlockPos pos) {
		ChunkData.Entity e = entity(level, pos);

		if (e != null) {
			return e.id();
		}

		View v = view(level);
		ChunkData.Rail r = null;

		if (v != null && v.sim instanceof GallerySimClient) {
			return -1;
		} else if (v != null && Surfaces.of(level) >= 0) {
			r = rail(v, v.surface, pos);
		} else if (v != null) {
			for (Surfaces.Sheet s : Surfaces.in(level)) {
				r = r == null && pos.getY() >= s.y() && pos.getY() < s.y() + Volume.LEVELS ? rail(v, s.surface(), pos) : r;
			}
		}

		return r == null ? -1 : r.entity();
	}

	private static ChunkData.@Nullable Rail rail(View v, int surface, BlockPos pos) {
		int x = Scale.tile(pos.getX());
		int z = Scale.tile(pos.getZ());
		SimClient.Statics s = v.statics.peek(surface, x >> 5, z >> 5);
		return s == null ? null : TrackPath.on(s.rails(), x, z);
	}

	/** The sheet whose machines stand nearest to the player's feet. */
	private static View nearest(Minecraft mc, View old, Level level) {
		Surfaces.Sheet best = null;
		double feet = mc.player == null ? 0 : mc.player.getY();

		for (Surfaces.Sheet s : Surfaces.in(level)) {
			// The one shown stays until another is clearly nearer.
			double far = Math.abs(s.y() - feet) - (old != null && old.surface == s.surface() ? 0.75 : 0);

			if (best == null || far < Math.abs(best.y() - feet) - (old != null && old.surface == best.surface() ? 0.75 : 0)) {
				best = s;
			}
		}

		return old != null && old.sim == local && old.dimension == level.dimension() && old.surface == best.surface() ? old
				: new View(local, localStatics, best.surface(), level.dimension(), best.y());
	}

	/** Longer than others: whoever has just left the world should see it. */
	public static final SystemToast.SystemToastId UNSAVED = new SystemToast.SystemToastId(15_000);

	@Override
	public void onInitializeClient() {
		// A Factorio that we started does not outlive the game.
		ClientLifecycleEvents.CLIENT_STOPPING.register(mc -> Saves.stopping());
		PartBlock.client = ThroughputClient::view;
		Models.register();
		Registry.register(BuiltInClientRegistries.ITEM_MODEL_TYPE, Throughput.id("sim_item"), SimItemModel.Unbaked.CODEC);
		Registry.register(BuiltInClientRegistries.DEBUG_SCREEN_ENTRY, DEBUG_LINE, new DebugLine());
		ClientTickEvents.END_CLIENT_TICK.register(ThroughputClient::follow);
		ClientTickEvents.END_CLIENT_TICK.register(Distance::follow);
		LevelRenderEvents.COLLECT_SUBMITS.register(DynamicRenderer.INSTANCE::submit);
		LevelRenderEvents.AFTER_SOLID_FEATURES.register(DynamicRenderer.INSTANCE::drawKept);
		LevelRenderEvents.END_MAIN.register(DynamicRenderer.INSTANCE::drawLoose);
		LevelRenderEvents.COLLECT_SUBMITS.register(GalleryLabels::submit);
		Meeting.register();
		Interaction.register();
		SmallMap.register();
		ResearchScreen.register();
		Hands.register();
		// Only whoever plays on another computer is told.
		ClientPlayNetworking.registerGlobalReceiver(GoodsPayload.TYPE, (payload, context) -> goods(payload.goods(), payload.names()));
		Bar.register();
		Shelf.register();
		AltView.register();
		Plans.register();
		SimScreens.register();
		MachinePicture.register();
		SimHost.onUnsaved(why -> Minecraft.getInstance().execute(() -> SystemToast.addOrUpdate(Minecraft.getInstance().gui.toastManager(), UNSAVED,
				Component.literal("The factory was not saved"), Component.literal("Reason: " + why + ". Its last good save is kept."))));
	}

	private static void goods(@Nullable Goods goods, Map<String, Map<String, String>> names) {
		Goods.tell(goods);
		Names.lend(names);
		CreativeModeTabsAccessor.throughput$setFilledFor(null);
	}

	/** Picks up a sim being opened, replaced or closed, and changes of level. */
	private static void follow(Minecraft mc) {
		SimHost host = mc.level != null && mc.hasSingleplayerServer() ? SimHost.active() : null;

		// Not when the connection ends: the game drops whatever is still to be done then.
		if (mc.level == null && Goods.lent()) {
			goods(null, Map.of());
		}

		if (local == null ? host != null : local.host != host) {
			if (local != null) {
				local.close();
			}

			local = host == null ? null : new LocalSimClient(host);
			StaticCache cache = local == null ? null : new StaticCache(local);
			localStatics = cache;
			CreativeModeTabsAccessor.throughput$setFilledFor(null);

			if (local != null) {
				local.onEvent(e -> {
					if (localStatics == cache && e instanceof SimEvent.CreatureDied d) {
						DynamicRenderer.INSTANCE.died(d);
					} else if (localStatics == cache && e instanceof SimEvent.PlansChanged c) {
						Plans.changed(c.surface(), c.cx(), c.cz());
					} else if (localStatics == cache && e instanceof SimEvent.EntityEvent entity) {
						onEntity(local, cache, entity);
					} else if (localStatics == cache && e instanceof SimEvent.OreGone o) {
						cache.invalidate(o.surface(), o.x(), o.z(), o.x(), o.z());
						SmallMap.changed(o.surface(), o.x(), o.z(), o.x(), o.z());
						// The tiles round it are the edge of the patch now.
						redraw(o.surface(), Surfaces.partY(o.surface()), o.x() - 1, o.z() - 1, o.x() + 1, o.z() + 1);
					} else if (localStatics == cache && e instanceof SimEvent.TilesChanged t) {
						int x = t.cx() * Layout.CHUNK;
						int z = t.cz() * Layout.CHUNK;
						cache.invalidate(t.surface(), x, z, x, z);
						SmallMap.changed(t.surface(), x, z, x, z);
						// Floors are laid by what is beside them, corners too.
						redraw(t.surface(), Surfaces.GROUND_Y, x - 1, z - 1, x + Layout.CHUNK, z + Layout.CHUNK);
					}
				});
			}
		}

		if (localStatics != null && mc.level != null && !mc.isPaused() && mc.level.getGameTime() % LOOK_AT_ORE == 0) {
			localStatics.dwindle((surface, x, z) -> {
				if (mc.level != null && Surfaces.dimension(surface) == mc.level.dimension()) {
					// In an ordinary world it is the ground that has the ore.
					int y = Surfaces.partY(surface) - (Surfaces.sheet(surface) == null ? 0 : 1) >> 4;
					mc.level.setSectionRangeDirty(x, y, z, x, y, z);
				}
			});
		}

		ClientLevel level = mc.level;
		View old = view;
		View now = null;

		if (level != null && level.dimension() == Gallery.DIMENSION) {
			boolean same = old != null && old.sim instanceof GallerySimClient;
			SimClient gallery = same ? old.sim : new GallerySimClient();
			now = same ? old : new View(gallery, new StaticCache(gallery), 0, Gallery.DIMENSION, Surfaces.PART_Y);
		} else if (level != null && local != null && Surfaces.of(level) >= 0) {
			boolean same = old != null && old.sim == local && old.dimension == level.dimension();
			now = same ? old : new View(local, localStatics, Surfaces.of(level), level.dimension(), Surfaces.PART_Y);
		} else if (level != null && local != null && !Surfaces.in(level).isEmpty()) {
			now = nearest(mc, old, level);
		}

		if (now != old) {
			view = now;

			// Sections meshed before the sim appeared drew no parts. In an ordinary world there were none if this is
			// its first sheet, and the others are drawn already if it is not.
			if (now != null && (Surfaces.of(level) >= 0 || level.dimension() == Gallery.DIMENSION || level != followed)) {
				mc.levelExtractor.allChanged();
			}
		}

		followed = level;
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
		SmallMap.changed(event.surface(), x0, z0, x1, z1);
		AltView.changed(event.surface(), x0, z0);

		// What stands next to it may show a side now that it hid before.
		int by = PartModel.joins(p) && Models.current().get(p).touches() ? 1 : 0;
		redraw(event.surface(), Surfaces.partY(event.surface()), x0 - by, z0 - by, x1 + by, z1 + by);
	}

	/** Meshes the game's chunks under these tiles again: a block packet may have been meshed against the old cache already. */
	private static void redraw(int surface, int y, int x0, int z0, int x1, int z1) {
		ClientLevel level = Minecraft.getInstance().level;

		if (level != null && Surfaces.dimension(surface) == level.dimension()) {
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
