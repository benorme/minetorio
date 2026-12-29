package dev.throughput.sim;

import static org.junit.jupiter.api.Assertions.assertEquals;

import dev.throughput.Goods;
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import java.util.List;
import java.util.Map;
import net.minecraft.SharedConstants;
import net.minecraft.server.Bootstrap;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.Test;

/** What a guest is told comes to them as it is here. */
class GoodsPayloadTest {
	@BeforeAll
	static void itemsExist() {
		SharedConstants.tryDetectVersion();
		Bootstrap.bootStrap();
	}

	private static GoodsPayload sent(GoodsPayload p) {
		ByteBuf wire = Unpooled.buffer();
		GoodsPayload.CODEC.encode(wire, p);
		GoodsPayload back = GoodsPayload.CODEC.decode(wire);
		assertEquals(0, wire.readableBytes(), "nothing is left over");
		return back;
	}

	@Test
	void groupsRowsQualitiesAndNamesArrive() {
		Goods goods = new Goods(List.of(new Goods.Group("hauling", List.of(List.of("slatway", "claw"), List.of("crate"))), new Goods.Group("wares", List.of(List.of("ash")))),
				List.of(new Goods.Quality("plain", 0), new Goods.Quality("fine", 2)));
		GoodsPayload p = new GoodsPayload(goods, Map.of("item", Map.of("slatway", "Förderband", "ash", "Asche"), "item-group", Map.of("hauling", "Verkehr")));
		assertEquals(p, sent(p));
		assertEquals(List.of("slatway", "claw", "crate", "ash"), sent(p).goods().all(), "in their order");
	}

	@Test
	void aWorldWithoutAFactoryHasNothingToTell() {
		GoodsPayload p = new GoodsPayload(new Goods(List.of(), List.of()), Map.of());
		assertEquals(p, sent(p));
	}
}
