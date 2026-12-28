package dev.throughput.world;

import dev.throughput.Throughput;
import java.util.Locale;
import net.minecraft.core.registries.Registries;
import net.minecraft.resources.Identifier;
import net.minecraft.resources.ResourceKey;
import net.minecraft.world.level.biome.Biome;

/** Our biomes: each gives a part of a planet its sky, air, and the colour of its grass and water. */
public enum Region {
	GRASSLAND, STEPPE, DESERT, SEA,
	ASH, EMBERS,
	RUINS, OIL_SEA,
	FEN, FEN_WATER,
	ICE, ICE_SEA,
	SPACE;

	public final ResourceKey<Biome> key = ResourceKey.create(Registries.BIOME, Identifier.fromNamespaceAndPath(Throughput.MOD_ID, name().toLowerCase(Locale.ROOT)));
}
