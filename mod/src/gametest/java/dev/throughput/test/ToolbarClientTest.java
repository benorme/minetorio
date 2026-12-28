package dev.throughput.test;

import dev.throughput.bar.Rows;
import dev.throughput.client.bar.Bar;
import dev.throughput.client.map.FreeMouse;
import java.nio.file.Path;
import java.util.Map;
import java.util.TreeMap;
import net.fabricmc.fabric.api.client.gametest.v1.FabricClientGameTest;
import net.fabricmc.fabric.api.client.gametest.v1.context.ClientGameTestContext;
import net.fabricmc.fabric.api.client.gametest.v1.context.TestSingleplayerContext;
import net.fabricmc.fabric.api.client.gametest.v1.screenshot.TestScreenshotOptions;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.entity.item.ItemEntity;
import net.minecraft.world.item.ItemStack;

/** The rows of the toolbar and the slots kept for a thing: whatever is pressed, and when, nothing is lost and nothing doubled. */
@SuppressWarnings("UnstableApiUsage")
public final class ToolbarClientTest implements FabricClientGameTest {
	private ClientGameTestContext context;
	private TestSingleplayerContext game;

	private static void check(boolean ok, String what) {
		if (!ok) {
			throw new AssertionError(what);
		}
	}

	private void command(String c) {
		this.game.getServer().runCommand(c);
	}

	private void shot(String name) {
		this.context.runOnClient(mc -> mc.gui.toastManager().clear());
		this.context.waitTick();
		this.context.takeScreenshot(TestScreenshotOptions.of("bar-" + name).disableCounterPrefix().withDestinationDir(Path.of("../../../run/screenshots")));
	}

	/** All a player has with them, by name; what lies about counts too. */
	private Map<String, Integer> all() {
		return this.game.getServer().computeOnServer(s -> {
			Map<String, Integer> out = new TreeMap<>();
			ServerPlayer p = s.getPlayerList().getPlayers().getFirst();

			for (ItemStack i : p.getInventory()) {
				out.merge(i.getItem().toString(), i.getCount(), Integer::sum);
			}

			for (ItemEntity e : p.level().getEntitiesOfClass(ItemEntity.class, p.getBoundingBox().inflate(32))) {
				out.merge(e.getItem().getItem().toString(), e.getItem().getCount(), Integer::sum);
			}

			out.remove("minecraft:air");
			return out;
		});
	}

	private String at(int slot) {
		return this.game.getServer().computeOnServer(s -> {
			ItemStack i = s.getPlayerList().getPlayers().getFirst().getInventory().getItem(slot);
			return i.isEmpty() ? "" : i.getCount() + " " + i.getItem().toString().replace("minecraft:", "");
		});
	}

	private int row() {
		return this.context.computeOnClient(mc -> mc.player.getAttachedOrElse(Rows.TYPE, Rows.NONE).now()) + 1;
	}

	private void press(int times) {
		for (int i = 0; i < times; i++) {
			this.context.getInput().pressKey(Bar.ROW);
		}

		this.context.waitTicks(5);
	}

	@Override
	public void runTest(ClientGameTestContext context) {
		if (!Which.runs(this, true)) {
			return;
		}

		this.context = context;
		context.getInput().resizeWindow(1280, 800);

		try (TestSingleplayerContext g = context.worldBuilder().create()) {
			this.game = g;
			command("gamemode survival @a");
			command("gamerule keep_inventory false");
			command("item replace entity @a hotbar.0 with stone 64");
			command("item replace entity @a hotbar.1 with dirt 32");
			command("item replace entity @a hotbar.3 with iron_pickaxe");
			command("item replace entity @a inventory.4 with stone 40");
			context.waitTicks(5);
			Map<String, Integer> before = all();

			press(1);
			check(row() == 2 && at(0).isEmpty() && at(1).isEmpty() && at(3).isEmpty(), "the second row is empty: " + at(0));
			check(before.equals(all()), "all is still there: " + all());
			press(9);
			check(row() == 1 && at(0).endsWith("stone") && at(1).equals("32 dirt") && at(3).endsWith("iron_pickaxe"), "the first comes back as it was: " + at(0) + ", " + at(1));
			check(before.equals(all()), "all is still there: " + all());

			// Together with a number the key is the game's own.
			context.getInput().holdKey(Bar.ROW);
			context.waitTicks(2);
			context.getInput().pressKey(o -> o.keyHotbarSlots[1]);
			context.waitTicks(2);
			context.getInput().releaseKey(Bar.ROW);
			context.waitTicks(5);
			check(row() == 1, "a number pressed with it leaves the row");

			context.getInput().pressKey(o -> o.keyHotbarSlots[0]);
			context.waitTicks(2);
			context.getInput().pressKey(Bar.KEEP);
			context.waitTicks(5);
			check(context.computeOnClient(mc -> mc.player.getAttachedOrElse(Rows.TYPE, Rows.NONE).kept(0)) != null, "the slot is kept");
			shot("kept");
			String had = at(0);
			command("item replace entity @a hotbar.0 with air");
			context.waitTicks(5);
			check(at(0).endsWith("stone"), "it fills itself from the bag, after " + had + ": " + at(0));
			command("clear @a stone");
			context.waitTicks(5);
			check(at(0).isEmpty(), "nothing is left to fill it with");
			shot("run-out");
			command("item replace entity @a inventory.8 with stone 3");
			context.waitTicks(5);
			check(at(0).equals("3 stone"), "what comes later goes there: " + at(0));

			full();
			death();
		}
	}

	/** Thirty-six different things, and keys pressed faster than anything can come back. */
	private void full() {
		String[] colours = {"white", "orange", "magenta", "light_blue", "yellow", "lime", "pink", "gray", "light_gray", "cyan", "purple", "blue", "brown", "green", "red", "black"};
		String[] kinds = {"wool", "carpet", "concrete"};

		for (int i = 0; i < 36; i++) {
			command("item replace entity @a " + (i < 9 ? "hotbar." + i : "inventory." + (i - 9)) + " with " + colours[i % 16] + "_" + kinds[i / 16] + " " + (i + 1));
		}

		this.context.waitTicks(5);
		Map<String, Integer> before = all();
		check(before.size() == 36, "a full bag: " + before.size());

		for (int i = 0; i < 25; i++) {
			this.context.getInput().pressKey(Bar.ROW);

			if (i % 4 == 0) {
				this.context.getInput().pressKey(Bar.KEEP);
			}
		}

		this.context.waitTicks(10);
		check(before.equals(all()), "with a full bag all is still there: " + all());
		shot("full");

		// The mouse freed, a click in the middle keeps a slot as well.
		this.context.getInput().pressKey(FreeMouse.KEY);
		this.context.waitTicks(3);
		shot("mouse");
		this.context.getInput().pressKey(FreeMouse.KEY);
		this.context.waitTicks(3);
	}

	private void death() {
		int row = row();
		Map<String, Integer> before = all();
		this.context.getInput().pressKey(Bar.ROW);
		command("kill @a");
		this.context.getInput().pressKey(Bar.ROW);
		this.context.waitTicks(10);
		check(before.equals(all()), "who dies in between drops what they had, once: " + all());
		this.context.runOnClient(mc -> mc.player.respawn());
		this.context.waitFor(mc -> mc.player != null && mc.player.isAlive());
		this.context.runOnClient(mc -> mc.gui.setScreen(null));
		this.context.waitTicks(5);
		check(row() >= row && this.context.computeOnClient(mc -> !mc.player.getAttachedOrElse(Rows.TYPE, Rows.NONE).places().isEmpty()), "the rows outlive the player: " + row());
	}
}
