package dev.throughput.client.render;

import dev.throughput.Throughput;
import dev.throughput.nat.Protos;
import java.util.List;
import net.minecraft.client.Minecraft;
import net.minecraft.client.renderer.texture.TextureAtlas;
import net.minecraft.client.renderer.texture.TextureAtlasSprite;
import net.minecraft.data.AtlasIds;
import net.minecraft.resources.Identifier;
import org.jspecify.annotations.Nullable;

/** Sim item to sprite in the item atlas. Render thread. */
public final class ItemIcons {
	/** Stands in for items with no icon. */
	private static final Identifier MISSING = Throughput.id("item/missing");

	private static @Nullable List<Protos.ItemProto> table;
	private static @Nullable TextureAtlasSprite atlasMarker;
	private static TextureAtlasSprite[] icons = {};

	private ItemIcons() {
	}

	/** True for items that show the stand-in. */
	public static boolean missing(String name) {
		return byName(name) == byName("missing");
	}

	public static TextureAtlasSprite byName(String name) {
		TextureAtlas atlas = Minecraft.getInstance().getAtlasManager().getAtlasOrThrow(AtlasIds.ITEMS);
		Identifier id = Identifier.tryBuild(Throughput.MOD_ID, "item/" + name);
		TextureAtlasSprite sprite = id == null ? atlas.missingSprite() : atlas.getSprite(id);
		return sprite != atlas.missingSprite() ? sprite : atlas.getSprite(MISSING);
	}

	/** Indexed by sim item id; rebuilt when the world or the atlas changes. */
	static TextureAtlasSprite[] of(List<Protos.ItemProto> items) {
		TextureAtlasSprite marker = Minecraft.getInstance().getAtlasManager().getAtlasOrThrow(AtlasIds.ITEMS).missingSprite();

		if (table != items || atlasMarker != marker) {
			icons = items.stream().map(i -> byName(i.name())).toArray(TextureAtlasSprite[]::new);
			table = items;
			atlasMarker = marker;
		}

		return icons;
	}
}
