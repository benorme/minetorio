package dev.throughput.sim;

import dev.throughput.Goods;
import dev.throughput.Names;
import dev.throughput.Throughput;
import io.netty.buffer.ByteBuf;
import java.util.HashMap;
import java.util.Map;
import net.minecraft.network.codec.ByteBufCodecs;
import net.minecraft.network.codec.StreamCodec;
import net.minecraft.network.protocol.common.custom.CustomPacketPayload;
import net.minecraft.resources.Identifier;

/** What things there are in this world, and what they are called: for whoever plays on another computer, which knows nothing of it. */
public record GoodsPayload(Goods goods, Map<String, Map<String, String>> names) implements CustomPacketPayload {
	public static final Type<GoodsPayload> TYPE = new Type<>(Identifier.fromNamespaceAndPath(Throughput.MOD_ID, "goods"));
	private static final StreamCodec<ByteBuf, String> NAME = ByteBufCodecs.stringUtf8(200);
	private static final StreamCodec<ByteBuf, Goods.Group> GROUP = StreamCodec.composite(NAME, Goods.Group::name,
			NAME.apply(ByteBufCodecs.list()).apply(ByteBufCodecs.list()), Goods.Group::rows, Goods.Group::new);
	private static final StreamCodec<ByteBuf, Goods.Quality> QUALITY = StreamCodec.composite(NAME, Goods.Quality::name, ByteBufCodecs.VAR_INT, Goods.Quality::level,
			Goods.Quality::new);
	private static final StreamCodec<ByteBuf, Goods> GOODS = StreamCodec.composite(GROUP.apply(ByteBufCodecs.list()), Goods::groups, QUALITY.apply(ByteBufCodecs.list()),
			Goods::qualities, Goods::new);
	private static final StreamCodec<ByteBuf, Map<String, String>> CALLED = ByteBufCodecs.map(HashMap::new, NAME, ByteBufCodecs.stringUtf8(400));
	private static final StreamCodec<ByteBuf, Map<String, Map<String, String>>> NAMES = ByteBufCodecs.map(HashMap::new, NAME, CALLED);
	public static final StreamCodec<ByteBuf, GoodsPayload> CODEC = StreamCodec.composite(GOODS, GoodsPayload::goods, NAMES, GoodsPayload::names, GoodsPayload::new);

	static GoodsPayload of(Goods goods) {
		return new GoodsPayload(goods, Map.of(Names.Kind.ITEM.key(), Names.some(Names.Kind.ITEM, goods.all()), Names.Kind.ITEM_GROUP.key(),
				Names.some(Names.Kind.ITEM_GROUP, goods.groups().stream().map(Goods.Group::name).toList()), Names.Kind.QUALITY.key(),
				Names.some(Names.Kind.QUALITY, goods.qualities().stream().map(Goods.Quality::name).toList())));
	}

	@Override
	public Type<GoodsPayload> type() {
		return TYPE;
	}
}
