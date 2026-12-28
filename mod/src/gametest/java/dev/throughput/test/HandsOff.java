package dev.throughput.test;

import ca.weblite.objc.Proxy;
import com.sun.jna.Pointer;
import net.minecraft.util.Util;
import org.lwjgl.sdl.SDLHints;
import org.lwjgl.sdl.SDLProperties;
import org.lwjgl.sdl.SDLVideo;

/**
 * The window of a test belongs to the test. Whoever sits at the computer does not see it, hears nothing of it, and can
 * neither type nor click into it. Pictures and measured times are the same as with a window that is shown.
 * {@code -Pwindow=front} lets one watch, {@code behind} puts it behind all other windows. It never has the focus.
 */
public final class HandsOff {
	public static final String TITLE = "Test, please do not touch";
	/** For measuring: the picture is drawn, but not handed to the screen, whose own rate would hold it up. */
	public static boolean unshown;
	private static final String HOW = System.getProperty("throughput.test.window", "hidden");

	private HandsOff() {
	}

	/** Before the first window: on a Mac the program is not to become the one in front, nor to stand in the Dock. */
	public static void hints() {
		SDLHints.SDL_SetHint(SDLHints.SDL_HINT_MAC_BACKGROUND_APP, "1");
		SDLHints.SDL_SetHint(SDLHints.SDL_HINT_WINDOW_ACTIVATE_WHEN_SHOWN, "0");
		SDLHints.SDL_SetHint(SDLHints.SDL_HINT_WINDOW_ACTIVATE_WHEN_RAISED, "0");
	}

	/** Instead of showing it as a game does. */
	public static boolean show(long window) {
		return show(window, HOW);
	}

	static boolean show(long window, String how) {
		SDLVideo.SDL_SetWindowFocusable(window, false);

		if (how.equals("hidden")) {
			return SDLVideo.SDL_HideWindow(window);
		}

		// Not to be seen before it is in its place.
		SDLVideo.SDL_SetWindowOpacity(window, 0);
		boolean shown = SDLVideo.SDL_ShowWindow(window);

		if (Util.getPlatform() == Util.OS.OSX) {
			Proxy cocoa = new Proxy(new Pointer(SDLProperties.SDL_GetPointerProperty(SDLVideo.SDL_GetWindowProperties(window), SDLVideo.SDL_PROP_WINDOW_COCOA_WINDOW_POINTER, 0)));
			cocoa.send("setIgnoresMouseEvents:", true);
			cocoa.send(how.equals("front") ? "orderFrontRegardless" : "orderBack:", how.equals("front") ? new Object[0] : new Object[] {null});
		}

		SDLVideo.SDL_SetWindowOpacity(window, 1);
		return shown;
	}
}
