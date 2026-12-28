package dev.throughput.world;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import net.minecraft.SharedConstants;
import net.minecraft.core.registries.Registries;
import net.minecraft.data.registries.VanillaRegistries;
import net.minecraft.server.Bootstrap;
import net.minecraft.world.level.levelgen.RandomState;
import net.minecraft.world.level.levelgen.VerticalAnchor;
import org.junit.jupiter.api.Test;

/** Whoever judges our land by its density finds it level, and nothing for the sea to fill. */
class FarLandTest {
	static {
		SharedConstants.tryDetectVersion();
		Bootstrap.bootStrap();
	}

	private static final RandomState STATE = new RandomState(VanillaRegistries.createWorldLookup().lookupOrThrow(Registries.NOISE), 0, false,
			FarLand.level(), new VerticalAnchor.Context(0, 256, Surfaces.PART_Y));

	private static float density(int y) {
		return STATE.sampleBlockValueUncached(FarLand.level().finalDensity(), 1000, y, -5000);
	}

	@Test
	void solidUpToTheGroundAndAirAbove() {
		assertTrue(density(0) > 0);
		assertTrue(density(Surfaces.GROUND_Y) > 0);
		assertTrue(density(Surfaces.PART_Y) < 0);
		assertTrue(density(255) < 0);
	}

	/** Between samples a few blocks apart the surface is found by the share of the solid end, rounded up. */
	@Test
	void theSurfaceIsFoundFromSamplesFarApart() {
		for (int step : new int[] {4, 8, 16, 32, 64}) {
			int below = Surfaces.GROUND_Y / step * step;
			float solid = density(below);
			float air = density(below + step);
			assertTrue(solid > 0 && air <= 0);
			assertEquals(Surfaces.PART_Y, below + (int) Math.ceil(step * (solid / (solid - air))), "step " + step);
		}
	}

	@Test
	void nothingIsAskedForWithoutThatMod() {
		assertFalse(FarLand.WANTED);
	}
}
