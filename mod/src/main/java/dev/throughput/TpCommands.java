package dev.throughput;

import com.mojang.brigadier.CommandDispatcher;
import com.mojang.brigadier.builder.LiteralArgumentBuilder;
import com.mojang.brigadier.exceptions.CommandSyntaxException;
import dev.throughput.nat.Land;
import dev.throughput.nat.NativeWorld;
import dev.throughput.nat.Protos;
import dev.throughput.sim.RuleBook;
import dev.throughput.sim.SimHost;
import dev.throughput.world.Gallery;
import dev.throughput.world.Scale;
import dev.throughput.world.Sites;
import dev.throughput.world.Surfaces;
import dev.throughput.world.WorldKind;
import java.io.IOException;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.Optional;
import java.util.concurrent.CompletableFuture;
import java.util.function.Predicate;
import net.fabricmc.loader.api.FabricLoader;
import net.minecraft.ChatFormatting;
import net.minecraft.commands.CommandSourceStack;
import net.minecraft.commands.CommandPermissionLevels;
import net.minecraft.commands.Commands;
import net.minecraft.commands.arguments.StringArgument;
import net.minecraft.commands.suggestions.SuggestionProviders;
import net.minecraft.core.BlockPos;
import net.minecraft.network.chat.Component;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.level.portal.TeleportTransition;
import net.minecraft.world.phys.Vec3;

/** {@code /throughput}, which says what one can do, and {@code /throughput open|start|goto|field|gallery|stats}. */
final class TpCommands {
	private TpCommands() {
	}

	private static final Predicate<CommandSourceStack> CHEATS = Commands.hasPermission(CommandPermissionLevels.LEVEL_GAMEMASTERS);

	static void register(CommandDispatcher<CommandSourceStack> dispatcher) {
		if (FabricLoader.getInstance().isDevelopmentEnvironment()) {
			dispatcher.register(Commands.literal("throughput").then(field()));
		}

		dispatcher.register(Commands.literal("throughput").executes(c -> {
			about(c.getSource().getServer().isDedicatedServer()).forEach(line -> c.getSource().sendSuccess(() -> line, false));
			return 1;
		})
				.then(Commands.literal("open").then(Commands.argument("file", StringArgument.greedyString())
						.executes(c -> open(c.getSource(), StringArgument.getString(c, "file")))))
				.then(Commands.literal("start").then(Commands.argument("file", StringArgument.greedyString())
						.executes(c -> begin(c.getSource(), StringArgument.getString(c, "file")))))
				.then(Commands.literal("goto").requires(CHEATS).then(Commands.argument("surface", StringArgument.greedyString())
						.suggests(SuggestionProviders.serverOnly((server, c, out) -> {
							surfaces().stream().filter(n -> n.startsWith(out.getRemaining())).forEach(out::suggest);
							return out.buildFuture();
						}))
						.executes(c -> goTo(c.getSource(), StringArgument.getString(c, "surface")))))
				.then(Commands.literal("gallery").requires(CHEATS).executes(c -> gallery(c.getSource())))
				.then(Commands.literal("stats").executes(c -> stats(c.getSource()))));
	}

	/** To begin with a file is no cheat, but it is for whoever the world belongs to, and changes all of it. Says so if it may not be. */
	private static boolean allowed(CommandSourceStack source) {
		SimHost host = SimHost.active();
		boolean own = source.getPlayer() != null && source.getServer().isSingleplayerOwner(source.getPlayer().nameAndId());

		if (CHEATS.test(source) || own && (host == null || host.stats().entities() == 0)) {
			return true;
		}

		source.sendFailure(Component.literal(own ? "Something is built in this world already, so this takes cheats. In a new world it does not"
				: "Only whoever this world belongs to can do that, or somebody who may use cheats"));
		return false;
	}

	private static Component line(String text) {
		return Component.literal(text).withStyle(ChatFormatting.GRAY);
	}

	private static final String ELSEWHERE = "Ore for drills lies open in two other kinds of new world: \"Minecraft with ore fields\" and \"Factorio flat\".";

	private static boolean plain() {
		return WorldKind.now().kind() == WorldKind.Kind.PLAIN;
	}

	/** For somebody without machines: which buttons bring them. */
	private static final Component NONE = Component.translatable("throughput.none", Component.translatable("throughput.saves.button"),
			Component.translatable("throughput.rules.get")).withStyle(ChatFormatting.GRAY);

	/** What one can do here, for somebody who knows nothing of it. {@code dedicated}: on a server that nobody plays at. */
	static List<Component> about(boolean dedicated) {
		SimHost host = SimHost.active();
		List<Component> out = new ArrayList<>();
		out.add(Component.literal("Throughput: machines, belts and trains that run by the rules of your own Factorio").withStyle(ChatFormatting.GOLD));

		if (host == null) {
			out.add(SimHost.unread() != null ? SimHost.unread() : NONE);

			if (dedicated) {
				// Nobody sees those buttons there.
				out.add(line("On a server whoever runs it gives a factory file: /throughput start <file> to begin with nothing, /throughput open <file> to go on with that factory."));
			}

			return out;
		}

		RuleBook.About a = host.about();

		if (a != null) {
			out.add(line("The rules of this world are from " + a.file() + (a.game().isEmpty() ? "" : ", Factorio " + a.game()) + ", kept on " + a.kept() + "."));
		}

		out.add(line("Creative: all of it is in the inventory, on the page with the belt. Survival: the first machines are made at a crafting table, the rest by hand ("
				+ "a key of its own, see Controls) or by machines."));
		out.add(line("Take one in hand and use it on level ground. R turns it. "
				+ (plain() ? "This world is Minecraft's own: machines take the raw iron, raw copper and coal you dig. " + ELSEWHERE : "Drills stand on the ore that lies open in the land.")));
		out.add(line("Commands: /throughput stats what the factory does, /throughput goto <place> leads to a place of an opened factory."));
		return out;
	}

	/** The way to the nearest ore, for our own tests: whoever plays finds it with their eyes and the map, and is not offered this. Oil and uranium take cheats there too. */
	private static LiteralArgumentBuilder<CommandSourceStack> field() {
		LiteralArgumentBuilder<CommandSourceStack> all = Commands.literal("field").executes(c -> way(c.getSource(), START));

		for (Land.Ore ore : Land.Ore.values()) {
			LiteralArgumentBuilder<CommandSourceStack> one = Commands.literal(ore.name().toLowerCase(Locale.ROOT)).executes(c -> way(c.getSource(), List.of(ore)));
			all.then(START.contains(ore) ? one : one.requires(CHEATS));
		}

		return all;
	}

	private static final List<Land.Ore> START = List.of(Land.Ore.IRON, Land.Ore.COPPER, Land.Ore.COAL, Land.Ore.STONE);

	private static int way(CommandSourceStack source, List<Land.Ore> ores) {
		if (!Sites.grows(source.getLevel())) {
			source.sendFailure(Component.literal(plain() ? "No ore lies open in this world, which is Minecraft's own. " + ELSEWHERE : "No ore lies open in this land"));
			return 0;
		}

		Vec3 at = source.getPosition();
		CompletableFuture<Void> before = CompletableFuture.completedFuture(null);

		for (Land.Ore ore : ores) {
			before = before.thenCombine(Sites.nearest(source.getLevel(), BlockPos.containing(at), ore), (x, found) -> {
				tell(source, at, ore, found);
				return null;
			});
		}

		before.exceptionally(e -> {
			Throughput.LOG.error("Looking for ore", e);
			return null;
		});
		return ores.size();
	}

	private static void tell(CommandSourceStack source, Vec3 at, Land.Ore ore, Optional<Sites.Site> found) {
		String name = ore.name().charAt(0) + ore.name().substring(1).toLowerCase(Locale.ROOT);

		if (found.isEmpty()) {
			source.sendFailure(Component.literal(name + ": none near here"));
			return;
		}

		double dx = Scale.block(found.get().x()) - at.x;
		double dz = Scale.block(found.get().z()) - at.z;
		int far = (int) Math.hypot(dx, dz);
		source.sendSuccess(() -> Component.literal(far < Scale.block(found.get().patch().reach()) / 2 ? name + ": here" : name + ": " + far + " blocks " + Sites.way(dx, dz)), false);
	}

	private static int gallery(CommandSourceStack source) throws CommandSyntaxException {
		ServerPlayer player = source.getPlayerOrException();
		ServerLevel level = source.getServer().getLevel(Gallery.DIMENSION);

		if (level == null) {
			source.sendFailure(Component.literal("The gallery dimension is missing from this world"));
			return 0;
		}

		player.teleport(new TeleportTransition(level, new Vec3(Scale.blocks(0.5), Surfaces.PART_Y + 1, Scale.blocks(14.5)), Vec3.ZERO, 180, 20, TeleportTransition.DO_NOTHING));
		return 1;
	}

	private static int open(CommandSourceStack source, String bundle) {
		if (!allowed(source)) {
			return 0;
		}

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

	/** An empty factory, for building in ordinary worlds. */
	private static int begin(CommandSourceStack source, String bundle) {
		if (!allowed(source)) {
			return 0;
		}

		SimHost old = SimHost.active();

		// Beginning anew would throw away what has been built.
		if (old != null && old.stats().entities() > 0) {
			source.sendFailure(Component.literal("There is a factory in this world already"));
			return 0;
		}

		try {
			SimHost.begin(source.getServer(), bundle, SimHost.researched(source.getServer()));
			source.sendSuccess(() -> Component.literal("Begun: build wherever you like"), true);
			return 1;
		} catch (IOException e) {
			source.sendFailure(Component.literal(e.getMessage()));
			return 0;
		}
	}

	/** Names of the surfaces that have a dimension. */
	private static List<String> surfaces() {
		SimHost host = SimHost.active();
		return host == null ? List.of() : host.protos().surfaces.stream().limit(Surfaces.POOL).map(Protos.SurfaceProto::name).toList();
	}

	private static int goTo(CommandSourceStack source, String name) throws CommandSyntaxException {
		ServerPlayer player = source.getPlayerOrException();
		int surface = surfaces().indexOf(name);

		if (surface < 0 || source.getServer().getLevel(Surfaces.dimension(surface)) == null) {
			source.sendFailure(Component.literal(SimHost.active() == null ? "There are no machines here yet: /throughput says how to get them"
					: "There is no surface called " + name));
			return 0;
		}

		SimHost.active().send(player, surface);
		source.sendSuccess(() -> Component.literal("Arrived at " + name), false);
		return 1;
	}

	private static int stats(CommandSourceStack source) {
		SimHost host = SimHost.active();

		if (host == null) {
			source.sendFailure(Component.literal("There are no machines here yet: /throughput says how to get them"));
			return 0;
		}

		NativeWorld.Stats s = host.stats();
		source.sendSuccess(() -> Component.literal(String.format(Locale.ROOT,
				"tick %d, %d entities, %d belt items, sim %.3f ms/tick (last %.3f), frame %d KB, checksum %016x", s.tick(), s.entities(),
				s.beltItems(), s.avgTickNanos() / 1e6, s.lastTickNanos() / 1e6, s.frameBytes() / 1024, host.checksum())), false);
		return 1;
	}
}
