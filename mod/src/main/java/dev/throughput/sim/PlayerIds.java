package dev.throughput.sim;

import com.google.gson.Gson;
import com.google.gson.JsonParseException;
import dev.throughput.Throughput;
import dev.throughput.world.Scale;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.UUID;
import net.minecraft.server.MinecraftServer;
import net.minecraft.server.level.ServerPlayer;
import org.jspecify.annotations.Nullable;

/**
 * What the mod remembers about players beside a core save: the small ids that
 * actions carry, items still owed, and where each last stood. Server thread.
 */
final class PlayerIds {
	private static final Gson GSON = new Gson();

	/** Where a player last stood on a surface: across it in tiles, up in blocks. */
	record Place(double x, double y, double z, float yaw, float pitch) {
	}

	/** The saved form. */
	private static final class Data {
		List<UUID> ids = new ArrayList<>();
		List<Ledger.Debt> owed = new ArrayList<>();
		/** By player id, then surface. */
		Map<Integer, Map<Integer, Place>> places = new HashMap<>();
		/** Players who have had what one begins with. Older files do not have it. */
		Set<Integer> outfitted = new HashSet<>();
	}

	private final MinecraftServer server;
	private final Data data;

	PlayerIds(MinecraftServer server) {
		this(server, new Data());
	}

	private PlayerIds(MinecraftServer server, Data data) {
		this.server = server;
		this.data = data;
	}

	/** Null if the file is there but cannot be read. */
	static @Nullable PlayerIds load(MinecraftServer server, Path file) {
		if (!Files.notExists(file)) {
			try {
				Data d = GSON.fromJson(Files.readString(file), Data.class);

				if (d != null && d.ids != null && d.owed != null && d.places != null && d.outfitted != null) {
					return new PlayerIds(server, d);
				}
			} catch (IOException | JsonParseException e) {
				Throughput.LOG.error("Could not read {}; players start afresh", file, e);
			}

			return null;
		}

		return new PlayerIds(server);
	}

	/** All of it as it is now, for the file that {@link #load} reads. */
	String saved(List<Ledger.Debt> owed) {
		this.data.owed = new ArrayList<>(owed);
		return GSON.toJson(this.data);
	}

	List<Ledger.Debt> owed() {
		return this.data.owed;
	}

	int id(ServerPlayer player) {
		int i = this.data.ids.indexOf(player.getUUID());

		if (i < 0) {
			i = this.data.ids.size();
			this.data.ids.add(player.getUUID());
		}

		return i;
	}

	@Nullable ServerPlayer player(int id) {
		return id < this.data.ids.size() ? this.server.getPlayerList().getPlayer(this.data.ids.get(id)) : null;
	}

	/** True the first time only. */
	boolean outfit(int id) {
		return this.data.outfitted.add(id);
	}

	void remember(ServerPlayer player, int surface) {
		this.data.places.computeIfAbsent(id(player), k -> new HashMap<>()).put(surface,
				new Place(Scale.tiles(player.getX()), player.getY(), Scale.tiles(player.getZ()), player.getYRot(), player.getXRot()));
	}

	@Nullable Place place(ServerPlayer player, int surface) {
		return this.data.places.getOrDefault(id(player), Map.of()).get(surface);
	}
}
