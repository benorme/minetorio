package dev.throughput;

import com.mojang.brigadier.CommandDispatcher;
import com.mojang.brigadier.builder.LiteralArgumentBuilder;
import com.mojang.brigadier.exceptions.CommandSyntaxException;
import com.mojang.brigadier.tree.CommandNode;
import dev.throughput.nat.NativeWorld;
import dev.throughput.nat.Protos;
import dev.throughput.sim.SimHost;
import dev.throughput.world.Surfaces;
import java.io.IOException;
import java.util.List;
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

/** {@code open}, {@code goto} and {@code stats}. */
final class TpCommands {
	private TpCommands() {
	}

	static void register(CommandDispatcher<CommandSourceStack> dispatcher) {
		List<LiteralArgumentBuilder<CommandSourceStack>> subs = List.of(
				Commands.literal("open").then(Commands.argument("bundle", StringArgument.greedyString())
						.executes(c -> open(c.getSource(), StringArgument.getString(c, "bundle")))),
				Commands.literal("goto").then(Commands.argument("surface", IntegerArgument.integer(0, Surfaces.POOL - 1))
						.executes(c -> goTo(c.getSource(), IntegerArgument.getInteger(c, "surface")))),
				Commands.literal("stats").executes(c -> stats(c.getSource())));

		LiteralArgumentBuilder<CommandSourceStack> own = Commands.literal("throughput")
				.requires(Commands.hasPermission(CommandPermissionLevels.LEVEL_GAMEMASTERS));
		subs.forEach(own::then);
		dispatcher.register(own);

		// Vanilla's /tp is a redirect to /teleport, and Brigadier ignores the
		// children of a redirecting node, so ours have to hang off the target.
		CommandNode<CommandSourceStack> teleport = dispatcher.getRoot().getChild("teleport");

		if (teleport != null) {
			subs.forEach(s -> teleport.addChild(s.build()));
		}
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
			source.sendFailure(Component.literal(host == null ? "No factory is open; use /tp open <bundle> first" : "No such surface"));
			return 0;
		}

		Protos.SurfaceProto s = host.protos().surfaces.get(surface);
		Vec3 pos = new Vec3(s.spawnX() + 0.5, Surfaces.PART_Y + 1, s.spawnZ() + 0.5);
		player.teleport(new TeleportTransition(level, pos, Vec3.ZERO, 180, 20, TeleportTransition.DO_NOTHING));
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
