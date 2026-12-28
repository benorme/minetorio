package dev.throughput.client.screen;

import dev.throughput.Throughput;
import dev.throughput.world.WorldKind;
import java.util.Locale;
import java.util.function.Consumer;
import net.minecraft.client.Minecraft;
import net.minecraft.client.gui.GuiGraphicsExtractor;
import net.minecraft.client.gui.components.Button;
import net.minecraft.client.gui.narration.NarrationElementOutput;
import net.minecraft.client.gui.screens.Screen;
import net.minecraft.client.gui.screens.worldselection.CreateWorldScreen;
import net.minecraft.client.gui.screens.worldselection.WorldCreationUiState;
import net.minecraft.core.Holder;
import net.minecraft.core.registries.Registries;
import net.minecraft.network.chat.CommonComponents;
import net.minecraft.network.chat.Component;
import net.minecraft.resources.Identifier;
import net.minecraft.resources.ResourceKey;
import net.minecraft.world.level.levelgen.presets.WorldPreset;
import net.minecraft.world.level.levelgen.presets.WorldPresets;

/** The first question for a new world: which of the four kinds it is to be. Minecraft's own screen comes after it. */
public final class KindScreen extends Screen {
	private static final int GAP = 8;
	private static final int HEADER = 26;
	private static final int FOOTER = 30;
	private final Runnable back;

	public KindScreen(Runnable back) {
		super(Component.translatable("throughput.kind.title"));
		this.back = back;
	}

	static Identifier picture(WorldKind.Kind kind) {
		return Throughput.id("textures/gui/worlds/" + key(kind) + ".png");
	}

	static String key(WorldKind.Kind kind) {
		return kind.name().toLowerCase(Locale.ROOT);
	}

	private static Component about(WorldKind.Kind kind) {
		return Component.translatable("throughput.kind." + key(kind) + ".about");
	}

	@Override
	protected void init() {
		int w = Math.min((this.width - 3 * GAP) / 2, 240);
		int h = Math.min((this.height - HEADER - FOOTER - GAP) / 2, 130);
		int left = (this.width - 2 * w - GAP) / 2;
		int top = HEADER + (this.height - HEADER - FOOTER - 2 * h - GAP) / 2;

		int room = 1;

		for (WorldKind.Kind kind : WorldKind.Kind.values()) {
			room = Math.max(room, this.font.split(about(kind), w - 12).size());
		}

		for (WorldKind.Kind kind : WorldKind.Kind.values()) {
			int i = kind.ordinal();
			addRenderableWidget(new Card(left + i % 2 * (w + GAP), top + i / 2 * (h + GAP), w, h, room, kind, this::choose));
		}

		addRenderableWidget(Button.builder(CommonComponents.GUI_BACK, b -> onClose()).bounds(this.width / 2 - 75, this.height - FOOTER + 5, 150, 20).build());
	}

	private void choose(WorldKind.Kind kind) {
		switch (kind) {
		case SAVE -> this.minecraft.gui.setScreen(new SavesScreen(this));
		case FLAT -> withRules(ResourceKey.create(Registries.WORLD_PRESET, Throughput.id("factory")));
		case FIELDS -> withRules(ResourceKey.create(Registries.WORLD_PRESET, WorldKind.FIELDS));
		case PLAIN -> create(WorldPresets.NORMAL);
		}
	}

	/** Where machines are what one comes for, their rules first. */
	private void withRules(ResourceKey<WorldPreset> preset) {
		if (RulesScreen.needed()) {
			this.minecraft.gui.setScreen(new RulesScreen(this, () -> create(preset)));
		} else {
			create(preset);
		}
	}

	/** Minecraft's own screen, set to a kind of world. */
	private void create(ResourceKey<WorldPreset> preset) {
		Minecraft mc = this.minecraft;
		CreateWorldScreen.openFresh(mc, () -> mc.gui.setScreen(this));

		if (mc.gui.screen() instanceof CreateWorldScreen s) {
			set(s, preset);
		}
	}

	/** Sets Minecraft's own screen to a kind of world. */
	public static void set(CreateWorldScreen screen, ResourceKey<WorldPreset> preset) {
		WorldCreationUiState state = screen.getUiState();
		Holder<WorldPreset> kind = state.getSettings().worldgenLoadContext().lookupOrThrow(Registries.WORLD_PRESET).getOrThrow(preset);
		state.setWorldType(new WorldCreationUiState.WorldTypeEntry(kind));
	}

	@Override
	public void extractRenderState(GuiGraphicsExtractor g) {
		super.extractRenderState(g);
		g.centeredText(this.font, this.title, this.width / 2, 10, 0xFFFFFFFF);
	}

	@Override
	public void onClose() {
		this.back.run();
	}

	/** A picture with a name and a sentence under it, the whole of it a button. */
	private static final class Card extends Button {
		private static final int PICTURE_W = 480;
		private static final int PICTURE_H = 240;
		private final WorldKind.Kind kind;
		private final Component about;
		/** Lines kept for the sentence, the same on every card, so that the words of a row begin at one height. */
		private final int room;

		private Card(int x, int y, int w, int h, int room, WorldKind.Kind kind, Consumer<WorldKind.Kind> chosen) {
			super(x, y, w, h, Component.translatable("throughput.kind." + key(kind)), b -> chosen.accept(kind), DEFAULT_NARRATION);
			this.kind = kind;
			this.room = room;
			this.about = about(kind);
		}

		@Override
		protected void extractContents(GuiGraphicsExtractor g) {
			var font = Minecraft.getInstance().font;
			boolean lit = isHighlighted();
			int x = getX();
			int y = getY();
			var lines = font.split(this.about, this.width - 12);
			int band = 16 + 9 * this.room + 3;
			int ph = this.height - band - 2;
			extractDefaultSprite(g);
			// As much of the picture as fits, from its middle.
			float shown = Math.min(1, (float) ph / (this.width - 4) * PICTURE_W / PICTURE_H);
			float wide = Math.min(1, (float) (this.width - 4) / ph * PICTURE_H / PICTURE_W);
			g.blit(picture(this.kind), x + 2, y + 2, x + this.width - 2, y + 2 + ph, 0.5f - wide / 2, 0.5f + wide / 2, 0.5f - shown / 2, 0.5f + shown / 2);

			if (!lit) {
				g.fill(x + 2, y + 2, x + this.width - 2, y + 2 + ph, 0x30000000);
			}

			g.fill(x + 2, y + 2 + ph, x + this.width - 2, y + this.height - 2, 0xC0101010);
			g.text(font, getMessage(), x + 6, y + ph + 6, lit ? 0xFFFFFFA0 : 0xFFFFFFFF);

			for (int i = 0; i < lines.size(); i++) {
				g.text(font, lines.get(i), x + 6, y + ph + 17 + 9 * i, 0xFFB8B8B8);
			}

			if (lit) {
				g.outline(x, y, this.width, this.height, 0xFFFFFFFF);
			}
		}

		@Override
		public void updateWidgetNarration(NarrationElementOutput out) {
			defaultButtonNarrationText(out);
			out.add(net.minecraft.client.gui.narration.NarratedElementType.HINT, this.about);
		}
	}
}
