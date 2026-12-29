package dev.throughput.test;

import java.io.IOException;
import java.io.UncheckedIOException;
import java.net.InetAddress;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.util.function.BooleanSupplier;
import net.fabricmc.fabric.api.client.gametest.v1.FabricClientGameTest;
import net.fabricmc.fabric.api.client.gametest.v1.context.ClientGameTestContext;
import net.fabricmc.fabric.api.client.gametest.v1.context.TestSingleplayerContext;
import net.fabricmc.fabric.api.client.gametest.v1.screenshot.TestScreenshotOptions;
import net.minecraft.client.gui.screens.ConnectScreen;
import net.minecraft.client.gui.screens.DisconnectedScreen;
import net.minecraft.client.gui.screens.TitleScreen;
import net.minecraft.client.multiplayer.ServerData;
import net.minecraft.client.multiplayer.resolver.ServerAddress;
import net.minecraft.util.HttpUtil;

/**
 * A guest who has another version of the mod than the host: what does the one who joins get to read? {@code scripts/meets.sh} puts
 * this into the code of an older version too and starts one game of each. So it uses nothing of the mod's own.
 */
public final class MeetsTest implements FabricClientGameTest {
	private static final Path MEET = Path.of(System.getProperty("throughput.test.meet", "."));
	private ClientGameTestContext context;

	@Override
	public void runTest(ClientGameTestContext context) {
		String who = System.getProperty("throughput.test.guest");

		if (!Which.runs(this, false) || who == null) {
			return;
		}

		this.context = context;
		context.getInput().resizeWindow(1280, 800);

		try {
			if (who.equals("host")) {
				host();
			} else {
				guest();
			}
		} catch (IOException e) {
			throw new UncheckedIOException(e);
		}
	}

	private void host() throws IOException {
		try (TestSingleplayerContext game = this.context.worldBuilder().create()) {
			int port = HttpUtil.getAvailablePort();
			game.getServer().runOnServer(s -> {
				// Nobody but this machine can reach it, and games of a test have no accounts.
				s.setUsesAuthentication(false);
				s.getConnection().startTcpServerListener(InetAddress.getLoopbackAddress(), port);
			});
			say("port", String.valueOf(port));
			until("the guest", 900, () -> Files.exists(MEET.resolve("told")));
			until("the guest to be away again", 30, () -> game.getServer().computeOnServer(s -> s.getPlayerList().getPlayerCount()) == 1);
		}
	}

	private void guest() throws IOException {
		until("the host", 900, () -> Files.exists(MEET.resolve("port")));
		String at = "127.0.0.1:" + Files.readString(MEET.resolve("port")).trim();
		this.context.runOnClient(mc -> ConnectScreen.startConnecting(new TitleScreen(), mc, ServerAddress.parseString(at), new ServerData("test", at, ServerData.Type.OTHER), false, null));
		int[] inside = {0};
		until("to be let in or not", 120, () -> this.context.computeOnClient(mc -> {
			inside[0] = mc.level != null ? inside[0] + 1 : inside[0];
			return mc.gui.screen() instanceof DisconnectedScreen || inside[0] > 200;
		}));
		this.context.waitTicks(5);
		this.context.takeScreenshot(TestScreenshotOptions.of("meets-" + System.getProperty("throughput.test.meets", "older")).disableCounterPrefix().withDestinationDir(MEET));
		say("told", this.context.computeOnClient(mc -> mc.gui.screen() instanceof DisconnectedScreen d ? d.getNarrationMessage().getString() : "LET IN") + "\nticks in the world: " + inside[0]);
		this.context.runOnClient(mc -> {
			if (mc.level != null) {
				mc.level.disconnect(net.minecraft.network.chat.Component.literal("done"));
			}
		});
		this.context.waitTicks(10);
		this.context.setScreen(TitleScreen::new);
	}

	private static void say(String what, String text) throws IOException {
		Path half = MEET.resolve(what + ".half");
		Files.writeString(half, text);
		Files.move(half, MEET.resolve(what), StandardCopyOption.ATOMIC_MOVE);
	}

	private void until(String what, int seconds, BooleanSupplier done) {
		long end = System.nanoTime() + seconds * 1_000_000_000L;

		while (!done.getAsBoolean()) {
			if (System.nanoTime() > end) {
				throw new AssertionError("waited in vain: " + what);
			}

			this.context.waitTick();
		}
	}
}
