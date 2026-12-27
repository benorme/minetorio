package dev.throughput;

import com.mojang.brigadier.CommandDispatcher;
import com.mojang.brigadier.exceptions.CommandSyntaxException;
import dev.throughput.nat.NativeWorld;
import dev.throughput.nat.Protos;
import dev.throughput.sim.SimHost;
import dev.throughput.world.Gallery;
import dev.throughput.world.Surfaces;
import java.io.IOException;
import java.util.Locale;
import net.minecraft.commands.CommandSourceStack;
import net.minecraft.commands.CommandPermissionLevels;
import net.minecraft.commands.Commands;
import net.minecraft.commands.arguments.IntegerArgument;
import net.minecraft.commands.arguments.StringArgument;
import net.minecraft.network.chat.Component;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.level.portal.TeleportTransition;
import net.minecraft.world.phys.Vec3;

/** {@code /throughput open|goto|gallery|stats}. */
final class TpCommands {
	private TpCommands() {
	}

	static void register(CommandDispatcher<CommandSourceStack> dispatcher) {
		dispatcher.register(Commands.literal("throughput")
				.requires(Commands.hasPermission(CommandPermissionLevels.LEVEL_GAMEMASTERS))
				.then(Commands.literal("open").then(Commands.argument("bundle", StringArgument.greedyString())
						.executes(c -> open(c.getSource(), StringArgument.getString(c, "bundle")))))
				.then(Commands.literal("goto").then(Commands.argument("surface", IntegerArgument.integer(0, Surfaces.POOL - 1))
						.executes(c -> goTo(c.getSource(), IntegerArgument.getInteger(c, "surface")))))
				.then(Commands.literal("gallery").executes(c -> gallery(c.getSource())))
				.then(Commands.literal("stats").executes(c -> stats(c.getSource()))));
	}

	private static void send(ServerPlayer player, ServerLevel level, double x, double z) {
		player.teleport(new TeleportTransition(level, new Vec3(x, Surfaces.PART_Y + 1, z), Vec3.ZERO, 180, 20, TeleportTransition.DO_NOTHING));
	}

	private static int gallery(CommandSourceStack source) throws CommandSyntaxException {
		ServerPlayer player = source.getPlayerOrException();
		ServerLevel level = source.getServer().getLevel(Gallery.DIMENSION);

		if (level == null) {
			source.sendFailure(Component.literal("The gallery dimension is missing from this world"));
			return 0;
		}

		send(player, level, 0.5, 14.5);
		return 1;
	}

	private static int open(CommandSourceStack source, String bundle) {
		try {
			SimHost host = SimHost.open(source.getServer(), bundle);
			NativeWorld.Stats s = host.stats();
			source.sendSuccess(() -> Component.literal("Opened: " + s.entities() + " entities, " + s.beltItems() + " items on belts"), true);
			return 1;
		} catch (IOException e) {
			source.sendFailure(Component.literal(e.getMessage()));
			return 0;
		}
	}

	private static int goTo(CommandSourceStack source, int surface) throws CommandSyntaxException {
		SimHost host = SimHost.active();
		ServerPlayer player = source.getPlayerOrException();
		ServerLevel level = source.getServer().getLevel(Surfaces.dimension(surface));

		if (host == null || level == null || surface >= host.protos().surfaces.size()) {
			source.sendFailure(Component.literal(host == null ? "No factory is open; use /throughput open <bundle> first" : "No such surface"));
			return 0;
		}

		Protos.SurfaceProto s = host.protos().surfaces.get(surface);
		send(player, level, s.spawnX() + 0.5, s.spawnZ() + 0.5);
		source.sendSuccess(() -> Component.literal("Arrived at " + s.name()), false);
		return 1;
	}

	private static int stats(CommandSourceStack source) {
		SimHost host = SimHost.active();

		if (host == null) {
			source.sendFailure(Component.literal("No factory is open"));
			return 0;
		}

		NativeWorld.Stats s = host.stats();
		source.sendSuccess(() -> Component.literal(String.format(Locale.ROOT,
				"tick %d, %d entities, %d belt items, sim %.3f ms/tick (last %.3f), frame %d KB, checksum %016x", s.tick(), s.entities(),
				s.beltItems(), s.avgTickNanos() / 1e6, s.lastTickNanos() / 1e6, s.frameBytes() / 1024, host.checksum())), false);
		return 1;
	}
}
