package dev.throughput.client.render;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;

import com.google.gson.JsonParser;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import net.minecraft.SharedConstants;
import net.minecraft.server.Bootstrap;
import org.junit.jupiter.api.Test;

/** Where shots leave a turret, measured by hand in its model. All in the model's own pixels, 32 to a tile. */
class MuzzleTest {
	static {
		SharedConstants.tryDetectVersion();
		Bootstrap.bootStrap();
	}

	private static TpModel model(String name) throws IOException {
		return TpModel.parse(JsonParser.parseString(Files.readString(Path.of("src/main/resources/assets/throughput/tpmodels/" + name + ".json"))).getAsJsonObject());
	}

	private static void is(float ahead, float up, float south, TpModel.Muzzle m) {
		assertEquals(ahead, m.ahead() * 2, 1, "ahead");
		assertEquals(up, m.up() * 2, 1, "up");
		assertEquals(south, m.south() * 2, 0.01f, "south");
		assertEquals(0, m.east(), 0.01f, "east");
	}

	/** The barrel's end is as high as its tilt lifts it, and it turns about its own point, which need not be the middle. */
	@Test
	void atTheEndOfTheBarrel() throws IOException {
		is(52.7f, 52.5f, 0, model("gun-turret").muzzle());
		is(41.7f, 62, 0, model("laser-turret").muzzle());
		is(39, 77.2f, 0, model("rocket-turret").muzzle());
		is(109.1f, 122.6f, 0, model("artillery-turret").muzzle());
		is(62.4f, 68.1f, -16, model("flamethrower-turret").muzzle());
		is(179.6f, 88.6f, 24, model("railgun-turret").muzzle());
	}

	/** Lightning leaves the ring on top. */
	@Test
	void fromTheRimOfOneThatDoesNotAim() throws IOException {
		TpModel tesla = model("tesla-turret");
		assertNull(tesla.muzzle());
		is(43.5f, 112, 0, tesla.rim());
	}

	/** Where the art says. */
	@Test
	void aWormSpitsFromItsMouth() throws IOException {
		is(27.03f, 79.39f, 0, model("big-worm-turret").muzzle());
		is(20.33f, 53.4f, 0, model("medium-worm-turret").muzzle());
	}
}
