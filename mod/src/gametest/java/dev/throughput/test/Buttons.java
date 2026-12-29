package dev.throughput.test;

import com.mojang.serialization.Lifecycle;
import dev.throughput.client.screen.KindScreen;
import dev.throughput.client.screen.RulesScreen;
import dev.throughput.world.WorldKind;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Locale;
import net.fabricmc.fabric.api.client.gametest.v1.context.ClientGameTestContext;
import net.fabricmc.fabric.api.client.gametest.v1.context.TestSingleplayerContext;
import net.fabricmc.fabric.impl.client.gametest.context.TestSingleplayerContextImpl;
import net.fabricmc.fabric.impl.client.gametest.world.TestWorldSaveImpl;
import net.minecraft.client.gui.screens.TitleScreen;
import net.minecraft.client.gui.screens.worldselection.CreateWorldScreen;
import net.minecraft.client.gui.screens.worldselection.SelectWorldScreen;
import net.minecraft.client.gui.screens.worldselection.WorldCreationUiState;
import net.minecraft.server.MinecraftServer;
import net.minecraft.world.level.storage.LevelResource;

/** Makes a new world by the same buttons as anybody. */
final class Buttons {
	private Buttons() {
	}

	/** Survival, as the page has it; {@code seed} is written into its field. */
	static TestSingleplayerContext world(ClientGameTestContext context, WorldKind.Kind kind, String name, String seed) {
		boolean none = context.computeOnClient(mc -> {
			try (var all = Files.list(mc.getLevelSource().getBaseDir())) {
				return all.noneMatch(Files::isDirectory);
			} catch (IOException e) {
				return true;
			}
		});
		context.setScreen(() -> new SelectWorldScreen(new TitleScreen()));
		context.waitTicks(20);

		// Where there is no world yet Minecraft goes on by itself.
		if (!none) {
			context.clickScreenButton("selectWorld.create");
		}

		context.waitForScreen(KindScreen.class);
		context.clickScreenButton("throughput.kind." + kind.name().toLowerCase(Locale.ROOT));

		// There is no Factorio where this test runs, or it is left in peace.
		if (kind != WorldKind.Kind.PLAIN && RulesScreen.needed()) {
			context.waitForScreen(RulesScreen.class);
			context.clickScreenButton("throughput.rules.without");
		}

		context.waitForScreen(CreateWorldScreen.class);
		context.runOnClient(mc -> {
			WorldCreationUiState w = ((CreateWorldScreen) mc.gui.screen()).getUiState();
			boolean stable = w.getSettings().selectedDimensions().bake(w.getSettings().datapackDimensions()).lifecycle() == Lifecycle.stable();

			if (!stable) {
				throw new AssertionError("Minecraft would warn of such a world");
			}

			w.setName(name);
			w.setSeed(seed);
		});
		context.clickScreenButton("selectWorld.create");
		context.waitFor(mc -> mc.level != null && mc.player != null && mc.gui.screen() == null, 2400);
		MinecraftServer server = context.computeOnClient(mc -> mc.getSingleplayerServer());
		Path folder = server.getWorldPath(LevelResource.ROOT).toAbsolutePath().normalize();
		return new TestSingleplayerContextImpl(context, new TestWorldSaveImpl(context, folder), server);
	}
}
