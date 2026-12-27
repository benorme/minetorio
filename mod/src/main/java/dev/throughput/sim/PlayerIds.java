package dev.throughput.sim;

import java.util.ArrayList;
import java.util.List;
import java.util.UUID;
import net.minecraft.server.MinecraftServer;
import net.minecraft.server.level.ServerPlayer;
import org.jspecify.annotations.Nullable;

/** Small ids for players, stable while a sim runs. Server thread only. */
final class PlayerIds {
	private final MinecraftServer server;
	private final List<UUID> ids = new ArrayList<>();

	PlayerIds(MinecraftServer server) {
		this.server = server;
	}

	int id(ServerPlayer player) {
		int i = this.ids.indexOf(player.getUUID());

		if (i < 0) {
			i = this.ids.size();
			this.ids.add(player.getUUID());
		}

		return i;
	}

	@Nullable ServerPlayer player(int id) {
		return id < this.ids.size() ? this.server.getPlayerList().getPlayer(this.ids.get(id)) : null;
	}
}
