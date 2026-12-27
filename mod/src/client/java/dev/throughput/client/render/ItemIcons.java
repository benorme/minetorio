package dev.throughput.client.render;

import dev.throughput.Throughput;
import dev.throughput.nat.Protos;
import net.minecraft.client.Minecraft;
import net.minecraft.client.renderer.texture.TextureAtlas;
import net.minecraft.client.renderer.texture.TextureAtlasSprite;
import net.minecraft.data.AtlasIds;
import net.minecraft.resources.Identifier;
import org.jspecify.annotations.Nullable;

/** Sim item to sprite in the item atlas. Render thread. */
public final class ItemIcons {
	/** Stands in, tinted by name, for items with no icon. */
	private static final Identifier PLAIN = Identifier.withDefaultNamespace("item/snowball");

	public record Icon(TextureAtlasSprite sprite, int color) {
	}

	private static @Nullable Protos protos;
	private static @Nullable TextureAtlasSprite atlasMarker;
	private static Icon[] icons = {};

	private ItemIcons() {
	}

	public static Icon byName(String name) {
		TextureAtlas atlas = Minecraft.getInstance().getAtlasManager().getAtlasOrThrow(AtlasIds.ITEMS);
		Identifier id = Identifier.tryBuild(Throughput.MOD_ID, "item/" + name);
		TextureAtlasSprite sprite = id == null ? atlas.missingSprite() : atlas.getSprite(id);
		return sprite != atlas.missingSprite() ? new Icon(sprite, -1) : new Icon(atlas.getSprite(PLAIN), TpModel.fallbackColor(name));
	}

	/** Indexed by sim item id; rebuilt when the world or the atlas changes. */
	static Icon[] of(Protos p) {
		TextureAtlasSprite marker = Minecraft.getInstance().getAtlasManager().getAtlasOrThrow(AtlasIds.ITEMS).missingSprite();

		if (protos != p || atlasMarker != marker) {
			icons = p.items.stream().map(i -> byName(i.name())).toArray(Icon[]::new);
			protos = p;
			atlasMarker = marker;
		}

		return icons;
	}
}
