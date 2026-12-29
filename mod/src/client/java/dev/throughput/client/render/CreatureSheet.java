package dev.throughput.client.render;

import dev.throughput.Throughput;
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.function.Function;
import net.fabricmc.fabric.api.client.rendering.v1.AtlasRegistry;
import net.minecraft.client.Minecraft;
import net.minecraft.client.renderer.rendertype.PreparedRenderType;
import net.minecraft.client.renderer.texture.SpriteLoader;
import net.minecraft.client.renderer.texture.TextureAtlasSprite;
import net.minecraft.client.resources.model.sprite.AtlasManager;
import net.minecraft.resources.Identifier;
import net.minecraft.server.packs.resources.PreparableReloadListener;

/**
 * The sheet that the pictures of creatures lie on, {@code textures/creature}. They are drawn by {@link Herd} and never as part of the
 * ground, so they need no room on the sheet of blocks, which has none to spare.
 */
final class CreatureSheet {
	private static final Identifier ID = Throughput.id("creatures");
	private static final String PICTURES = "Sampler0";

	private List<PreparedRenderType.Texture> blocks = List.of();
	private List<PreparedRenderType.Texture> ours = List.of();

	static void register() {
		AtlasRegistry.register(new AtlasManager.AtlasConfig(AtlasRegistry.generateTextureLocation(ID), ID, true));
	}

	/** Where each picture lies on it, as soon as the game has laid it out. */
	static CompletableFuture<Function<Identifier, TextureAtlasSprite>> laidOut(PreparableReloadListener.SharedState shared) {
		return shared.get(AtlasManager.PENDING_STITCH).get(ID).thenApply(sheet -> id -> find(sheet, id));
	}

	private static TextureAtlasSprite find(SpriteLoader.Preparations sheet, Identifier id) {
		TextureAtlasSprite found = sheet.getSprite(id);

		if (found == null) {
			Throughput.LOG.error("No picture {} on the sheet of creatures", id);
			return sheet.missing();
		}

		return found;
	}

	/** What the shader reads for blocks, but with this sheet in place of theirs. Made anew only when one of them is. */
	List<PreparedRenderType.Texture> instead(List<PreparedRenderType.Texture> blocks) {
		var view = Minecraft.getInstance().getAtlasManager().getAtlasOrThrow(ID).getTexture().textureView();

		if (!blocks.equals(this.blocks) || this.ours.stream().noneMatch(t -> t.textureView() == view)) {
			this.blocks = blocks;
			this.ours = blocks.stream().map(t -> t.name().equals(PICTURES) ? new PreparedRenderType.Texture(PICTURES, view, t.sampler()) : t).toList();
		}

		return this.ours;
	}
}
