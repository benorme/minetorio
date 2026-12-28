package dev.throughput.world;

import java.util.function.Supplier;
import net.fabricmc.loader.api.FabricLoader;
import net.minecraft.core.Holder;
import net.minecraft.core.HolderGetter;
import net.minecraft.world.level.biome.Biome;
import net.minecraft.world.level.biome.FixedBiomeSource;
import net.minecraft.world.level.levelgen.NoiseRouter;
import net.minecraft.world.level.levelgen.RandomState;
import net.minecraft.world.level.levelgen.densityfunction.DensityFunction;
import net.minecraft.world.level.levelgen.densityfunction.DensityFunctions;
import net.minecraft.world.level.levelgen.synth.NormalNoise;
import org.jspecify.annotations.Nullable;

/**
 * What Distant Horizons takes our land to be until it has asked for it chunk by
 * chunk, which it never does for what is furthest away. It judges by the game's
 * noise, and by the generator's sea level fills with water what lies below. Our
 * worlds have no noise, so every one of them began as a sea down to the bedrock.
 *
 * <p>With this they are level ground of their planet's kind. It is asked for
 * once when a level is made, costs the core nothing, and without that mod
 * nothing of it is used.
 */
public final class FarLand {
	static final boolean WANTED = FabricLoader.getInstance().isModLoaded("distanthorizons");
	/** A density is solid above 0. The last solid block is the ground's, whatever the steps between samples. */
	private static final float SURFACE = Surfaces.GROUND_Y + 0.9f;
	private static final int TOP = 256;

	private FarLand() {
	}

	/** In place of what the game made for a level of ours; null to leave it. */
	public static @Nullable RandomState of(SimChunkGenerator generator, RandomState made, HolderGetter<NormalNoise> noises, long seed) {
		if (!WANTED || generator.space()) {
			return null;
		}

		return new RandomState(noises, seed, false, level(), made.verticalAnchors());
	}

	/** Solid up to the ground, air above. */
	static NoiseRouter level() {
		DensityFunction none = DensityFunctions.constant(0);
		DensityFunction ground = DensityFunctions.yClampedGradient(0, TOP, SURFACE / TOP, SURFACE / TOP - 1);
		return new NoiseRouter(none, none, none, none, none, none, none, ground);
	}

	/** One biome everywhere, known only once a factory runs. */
	static final class Home extends FixedBiomeSource {
		private final Supplier<Holder<Biome>> home;

		Home(Holder<Biome> before, Supplier<Holder<Biome>> home) {
			super(before);
			this.home = home;
		}

		@Override
		public Holder<Biome> getNoiseBiome(int x, int y, int z) {
			return this.home.get();
		}
	}
}
