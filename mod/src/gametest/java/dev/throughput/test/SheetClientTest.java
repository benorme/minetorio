package dev.throughput.test;

import dev.throughput.Throughput;
import dev.throughput.client.ThroughputClient;
import dev.throughput.nat.ChunkData;
import dev.throughput.nat.Protos;
import dev.throughput.world.Gallery;
import dev.throughput.world.Scale;
import dev.throughput.world.Surfaces;
import java.nio.file.Path;
import java.util.List;
import java.util.Locale;
import java.util.concurrent.CompletableFuture;
import java.util.function.Consumer;
import java.util.stream.Stream;
import net.fabricmc.fabric.api.client.gametest.v1.FabricClientGameTest;
import net.fabricmc.fabric.api.client.gametest.v1.context.ClientGameTestContext;
import net.fabricmc.fabric.api.client.gametest.v1.context.TestSingleplayerContext;
import net.fabricmc.fabric.api.client.gametest.v1.screenshot.TestScreenshotOptions;
import net.minecraft.client.GraphicsPreset;
import net.minecraft.client.Minecraft;
import net.minecraft.client.OptionInstance;
import net.minecraft.client.Options;
import net.minecraft.client.TextureFilteringMethod;
import net.minecraft.client.renderer.texture.TextureAtlas;
import net.minecraft.client.renderer.texture.TextureAtlasSprite;
import net.minecraft.data.AtlasIds;

/**
 * {@code -Ponly=SheetClientTest}: all pictures are loaded with every setting that widens the rims between them, on a graphics chip that takes a
 * sheet of 16384 and on one that takes 8192. They must fit each time: if they do not, the game does not start.
 */
public final class SheetClientTest implements FabricClientGameTest {
	/** What the chip is said to take, for {@code TextureAtlasMixin}. */
	public static volatile int largest = Integer.MAX_VALUE;

	private enum Setting {
		FANCY, FABULOUS, EIGHT;

		void apply(Minecraft mc) {
			mc.options.applyGraphicsPreset(this == FANCY ? GraphicsPreset.FANCY : GraphicsPreset.FABULOUS);

			// That comes with a view of 32 chunks, which a processor that draws never finishes.
			mc.options.renderDistance().set(6);

			if (this == EIGHT) {
				mc.options.textureFiltering().set(TextureFilteringMethod.ANISOTROPIC);
				mc.options.maxAnisotropyBit().set(3);
			}
		}
	}

	/** A setting as it was before. */
	private record Kept<T>(OptionInstance<T> option, T value) {
		static <T> Kept<T> of(OptionInstance<T> option) {
			return new Kept<>(option, option.get());
		}

		void restore() {
			this.option.set(this.value);
		}

		boolean holds() {
			return this.option.get().equals(this.value);
		}
	}

	/** All that a graphics preset sets; which one is chosen comes last, for every other makes it "custom". */
	private static List<Kept<?>> settings(Options o) {
		return Stream.<OptionInstance<?>>of(o.ambientOcclusion(), o.biomeBlendRadius(), o.cloudRange(), o.cloudStatus(), o.cutoutLeaves(), o.entityDistanceScaling(), o.entityShadows(),
				o.improvedFog(), o.improvedTransparency(), o.maxAnisotropyBit(), o.menuBackgroundBlurriness(), o.mipmapLevels(), o.particles(), o.prioritizeChunkUpdates(), o.renderDistance(),
				o.simulationDistance(), o.textureFiltering(), o.weatherRadius(), o.graphicsPreset()).<Kept<?>>map(Kept::of).toList();
	}

	@Override
	public void runTest(ClientGameTestContext context) {
		// A large sheet takes long where the processor draws.
		if (!Which.runs(this, false)) {
			return;
		}

		List<Kept<?>> before = context.computeOnClient(mc -> settings(mc.options));

		try {
			for (int chip : new int[] {16384, 8192}) {
				for (Setting s : Setting.values()) {
					load(context, chip, s);
				}
			}

			// How the narrowed rims look where a face runs out of sight, beside those the game wants.
			try (TestSingleplayerContext game = context.worldBuilder().create()) {
				game.getServer().runCommand("gamemode spectator @a");
				context.runOnClient(mc -> mc.gui.hud.toggle());
				game.getServer().runCommand("execute as @a run throughput gallery");
				context.waitFor(mc -> mc.level != null && mc.level.dimension() == Gallery.DIMENSION && ThroughputClient.sim() != null);
				photograph(context, game, "narrow");
				load(context, 16384, Setting.EIGHT);
				photograph(context, game, "wide");
				context.runOnClient(mc -> mc.gui.hud.toggle());
			}
		} finally {
			largest = Integer.MAX_VALUE;
		}

		// The next test finds the game as this one did.
		reload(context, mc -> before.forEach(Kept::restore));
		context.runOnClient(mc -> {
			if (!before.stream().allMatch(Kept::holds)) {
				throw new AssertionError("not all settings are as they were before");
			}
		});
	}

	private static void reload(ClientGameTestContext context, Consumer<Minecraft> first) {
		CompletableFuture<Void> loaded = context.computeOnClient(mc -> {
			first.accept(mc);
			return mc.reloadResourcePacks();
		});
		context.waitFor(mc -> loaded.isDone() && mc.gui.overlay() == null, 20 * 60 * 10);
	}

	private static void load(ClientGameTestContext context, int chip, Setting setting) {
		largest = chip;
		reload(context, setting::apply);
		String size = context.computeOnClient(mc -> {
			TextureAtlas blocks = mc.getAtlasManager().getAtlasOrThrow(AtlasIds.BLOCKS);
			TextureAtlasSprite ours = blocks.getSprite(Throughput.id("block/machine/roboport"));

			if (ours == blocks.missingSprite()) {
				throw new AssertionError("with " + setting + " on a chip that takes " + chip + " our pictures were not loaded");
			}

			int w = Math.round(ours.contents().width() / (ours.getU1() - ours.getU0()));
			int h = Math.round(ours.contents().height() / (ours.getV1() - ours.getV0()));

			if (w > chip || h > chip) {
				throw new AssertionError(w + " by " + h + " on a chip that takes " + chip);
			}

			int fold = mc.options.textureFiltering().get() == TextureFilteringMethod.ANISOTROPIC ? 1 << mc.options.maxAnisotropyBit().get() : 1;

			if (setting == Setting.EIGHT && fold != 8) {
				throw new AssertionError("asked for 8-fold smoothing, the game took " + fold);
			}

			return w + " by " + h + ", set to " + fold + "-fold";
		});
		Throughput.LOG.info("SHEET {} on a chip that takes {}: {}", setting, chip, size);
	}

	private static void photograph(ClientGameTestContext context, TestSingleplayerContext game, String name) {
		for (ChunkData.Entity e : Gallery.get().entities) {
			Protos.EntityProto p = Gallery.get().protos.get(e.proto());

			if (p.name().equals("roboport")) {
				// Low over the ground, so that most faces are seen at a slant.
				game.getServer().runCommand(String.format(Locale.ROOT, "execute in throughput:gallery run teleport @a %.3f %.3f %.3f 135 6", Scale.blocks(e.x() / 256.0 + 9), Surfaces.PART_Y + 3.0,
						Scale.blocks(e.z() / 256.0 + 9)));
				context.waitTicks(60);
				context.takeScreenshot(TestScreenshotOptions.of("sheet-" + name).withSize(1600, 900).disableCounterPrefix().withDestinationDir(Path.of("../../../run/screenshots")));
				return;
			}
		}
	}
}
