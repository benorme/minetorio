package dev.throughput.client.render;

import com.mojang.blaze3d.vertex.PoseStack;
import dev.throughput.world.Gallery;
import dev.throughput.world.Scale;
import dev.throughput.world.Surfaces;
import net.fabricmc.fabric.api.client.rendering.v1.level.LevelSubmitContext;
import net.minecraft.client.Minecraft;
import net.minecraft.client.gui.Font;
import net.minecraft.client.multiplayer.ClientLevel;
import net.minecraft.network.chat.Component;
import net.minecraft.world.phys.Vec3;
import org.joml.Matrix4f;

/** Names painted on the gallery's floor, to be read facing north. */
public final class GalleryLabels {
	private static final float SCALE = Scale.BLOCKS_PER_TILE / 40f;

	private GalleryLabels() {
	}

	public static void submit(LevelSubmitContext context) {
		ClientLevel level = Minecraft.getInstance().level;

		if (level == null || level.dimension() != Gallery.DIMENSION) {
			return;
		}

		Font font = Minecraft.getInstance().font;
		Vec3 cam = context.levelState().cameraRenderState.pos;
		PoseStack pose = context.poseStack();

		for (Gallery.Label l : Gallery.get().labels) {
			if (cam.distanceToSqr(Scale.blocks(l.x()), Surfaces.PART_Y, Scale.blocks(l.z())) > RenderConfig.LABEL_DISTANCE * RenderConfig.LABEL_DISTANCE) {
				continue;
			}

			Component text = Component.literal(l.text());
			float width = font.width(text);
			float scale = Math.min(SCALE, l.width() * Scale.BLOCKS_PER_TILE / width);
			pose.pushPose();
			pose.translate(Scale.blocks(l.x()) - cam.x, Surfaces.PART_Y + 0.02 - cam.y, Scale.blocks(l.z()) - cam.z);
			pose.mulPose(new Matrix4f().rotationX((float) Math.PI / 2));
			pose.scale(scale, scale, scale);
			context.submitNodeCollector().submitText(pose, -width / 2, 0, text.getVisualOrderText(), false, Font.DisplayMode.POLYGON_OFFSET,
					RenderConfig.FULL_BRIGHT, 0xFF15141C, 0, 0);
			pose.popPose();
		}
	}
}
