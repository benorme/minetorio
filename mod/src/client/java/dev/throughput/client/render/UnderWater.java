package dev.throughput.client.render;

import dev.throughput.Throughput;
import dev.throughput.world.Surfaces;
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;
import net.fabricmc.loader.api.FabricLoader;
import net.minecraft.client.Minecraft;
import net.minecraft.world.level.material.FogType;
import org.jspecify.annotations.Nullable;

/**
 * What lies behind everything when one looks out of our lakes. The game fades far
 * ground into the picture of its sky. Iris, while no shader pack is on, leaves that
 * picture out under water, before it is even cleared, so far ground faded into black.
 *
 * <p>For our own planets the game is told that there is no sky to draw, as it says
 * itself inside lava: it then fills the picture with the colour of the fog. Without
 * Iris, or with a pack on, nothing is changed.
 */
public final class UnderWater {
	/** Whether a shader pack is on; null without Iris. */
	private static final @Nullable MethodHandle PACK = pack();

	private UnderWater() {
	}

	private static @Nullable MethodHandle pack() {
		if (!FabricLoader.getInstance().isModLoaded("iris")) {
			return null;
		}

		try {
			Class<?> api = Class.forName("net.irisshaders.iris.api.v0.IrisApi");
			Object iris = api.getMethod("getInstance").invoke(null);
			return MethodHandles.publicLookup().findVirtual(api, "isShaderPackInUse", MethodType.methodType(boolean.class)).bindTo(iris);
		} catch (ReflectiveOperationException e) {
			Throughput.LOG.warn("Iris is there but cannot be asked for its shader pack; far ground under water may be black", e);
			return null;
		}
	}

	/** Asked twice a frame; past the first question only while the camera is in water. */
	public static boolean skyIsLeftOut(FogType around) {
		if (around != FogType.WATER || PACK == null) {
			return false;
		}

		Minecraft mc = Minecraft.getInstance();

		if (mc.level == null || Surfaces.of(mc.level) < 0) {
			return false;
		}

		try {
			return !(boolean) PACK.invokeExact();
		} catch (Throwable e) {
			throw new IllegalStateException(e);
		}
	}
}
