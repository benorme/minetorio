package dev.throughput.world;

import dev.throughput.Throughput;
import dev.throughput.sim.SimHost;
import net.minecraft.network.protocol.Packet;
import net.minecraft.network.protocol.game.ClientboundGameEventPacket;
import net.minecraft.resources.ResourceKey;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.server.players.PlayerList;
import net.minecraft.world.level.Level;

/**
 * What falls from the sky of our worlds. The game keeps one weather for the whole server,
 * and every level under a sky moves it on by a tick: with all of ours it ran 34 times too
 * fast. Ours follow it instead, each planet in its own way, and never thunder.
 */
public final class Weather {
	/** What the rain gains or loses in a tick, as in the game's own worlds. */
	private static final float STEP = 0.01f;

	private Weather() {
	}

	/** Whether a level is one of ours. */
	public static boolean own(ResourceKey<Level> dimension) {
		return dimension.identifier().getNamespace().equals(Throughput.MOD_ID) || Surfaces.of(dimension) >= 0;
	}

	/** How hard it rains at most, from 0 to 1. Full rain takes a third of the light, and a storm nearly all of it. */
	static float most(Planet planet) {
		return switch (planet) {
		case GREEN -> 0.4f;
		case SPORES -> 0.6f;
		// Too hot, too dry or too cold for it, or no air at all.
		case VOLCANIC, STORMY, FROZEN, SPACE -> 0;
		};
	}

	/** The rain a tick later. What the game has given a level that has just been loaded may be too much. */
	static float next(float rain, boolean raining, float most) {
		return Math.clamp(raining ? rain + STEP : rain - STEP, 0, most);
	}

	/** In place of the game's own work on the weather of a level of ours. */
	public static void follow(ServerLevel level) {
		SimHost host = SimHost.active();
		int surface = host == null ? -1 : Surfaces.of(level);
		float now = level.getRainLevel(1);
		float next = next(now, level.getWeatherData().isRaining(), surface < 0 ? 0 : most(host.rules().planet(surface)));
		level.setThunderLevel(0);

		if (next != now) {
			level.setRainLevel(next);
			level.getServer().getPlayerList().broadcastAll(new ClientboundGameEventPacket(ClientboundGameEventPacket.RAIN_LEVEL_CHANGE, next), level.dimension());
		}
	}

	/** Tells of the weather of another level, as the game does, but not to players in ours. False if there are none, and the game can do it. */
	public static boolean tellOthers(PlayerList players, Packet<?> packet) {
		boolean any = false;

		for (ServerPlayer p : players.getPlayers()) {
			any |= own(p.level().dimension());
		}

		for (ServerPlayer p : players.getPlayers()) {
			if (any && !own(p.level().dimension())) {
				p.connection.send(packet);
			}
		}

		return any;
	}
}
