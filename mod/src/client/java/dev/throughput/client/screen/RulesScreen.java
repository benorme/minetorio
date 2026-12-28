package dev.throughput.client.screen;

import dev.throughput.Throughput;
import dev.throughput.client.saves.CopyJob;
import dev.throughput.client.saves.Copying;
import dev.throughput.client.saves.Factorio;
import dev.throughput.client.saves.FolderDialog;
import dev.throughput.client.saves.Saves;
import dev.throughput.sim.RuleBook;
import java.io.IOException;
import java.nio.file.Path;
import java.util.List;
import java.util.Locale;
import net.minecraft.client.gui.GuiGraphicsExtractor;
import net.minecraft.client.gui.components.Button;
import net.minecraft.client.gui.screens.AlertScreen;
import net.minecraft.client.gui.screens.Screen;
import net.minecraft.network.chat.CommonComponents;
import net.minecraft.network.chat.Component;
import net.minecraft.util.FormattedCharSequence;
import org.jspecify.annotations.Nullable;

/**
 * Before the first world in which one builds from nothing: what machines there are and how they work is not in this mod
 * but in the player's Factorio, which is asked for it once. Without it the world is made all the same.
 */
public final class RulesScreen extends Screen {
	private static final int LINE = 11;
	private static final int BAR = 0xFF7DB358;
	private final Screen parent;
	private final Runnable on;
	private @Nullable Path program;
	private @Nullable CopyJob shown;
	private List<FormattedCharSequence> lines = List.of();

	/** @param on what comes next, with rules or without */
	public RulesScreen(Screen parent, Runnable on) {
		super(Component.translatable("throughput.rules.title"));
		this.parent = parent;
		this.on = on;
	}

	/** Whether there is anything to ask. */
	public static boolean needed() {
		return RuleBook.about() == null;
	}

	private static Component text(String key) {
		return Component.translatable("throughput.rules." + key);
	}

	@Override
	protected void init() {
		Factorio.forget();
		this.program = Factorio.get().program();
		this.shown = Saves.job();
		int y = this.height - 60;
		int x = this.width / 2;

		if (running()) {
			this.lines = this.font.split(text("wait"), Math.min(this.width - 40, 340));
			addRenderableWidget(Button.builder(CommonComponents.GUI_CANCEL, b -> this.shown.cancel()).bounds(x - 100, y, 200, 20).build());
			return;
		}

		this.lines = this.font.split(text(this.program == null ? "missing" : "about"), Math.min(this.width - 40, 340));

		if (this.program != null) {
			addRenderableWidget(Button.builder(text("get"), b -> get()).bounds(x - 154, y, 150, 20).build());
		} else {
			addRenderableWidget(Button.builder(Component.translatable("throughput.saves.missing.show"), b -> FolderDialog.open(null, folder -> {
				if (Factorio.program(folder)) {
					rebuildWidgets();
				} else {
					this.minecraft.gui.setScreen(new AlertScreen(() -> this.minecraft.gui.setScreen(this), Component.translatable("throughput.saves.missing"),
							Component.translatable("throughput.saves.missing.there")));
				}
			})).bounds(x - 154, y, 150, 20).build());
		}

		addRenderableWidget(Button.builder(text("without"), b -> this.on.run()).bounds(x + 4, y, 150, 20).build());
		addRenderableWidget(Button.builder(CommonComponents.GUI_BACK, b -> onClose()).bounds(x - 75, y + 24, 150, 20).build());
	}

	private boolean running() {
		return this.shown != null && this.shown.end() == null;
	}

	private void get() {
		// What is written above the button says what will be started.
		Factorio.agree();

		try {
			Copying job = Copying.rules(this.program, this.minecraft.gameDirectory.toPath(), this.minecraft.getLevelSource().getBaseDir());
			Saves.start(job);
		} catch (IOException e) {
			Throughput.LOG.error("Could not begin to fetch the rules", e);
		}

		rebuildWidgets();
	}

	@Override
	public void tick() {
		CopyJob job = Saves.job();

		if (job != null && job.end() != null && job.end() != CopyJob.End.FAILED) {
			Saves.job(null);
			Saves.look();

			if (needed()) {
				rebuildWidgets();
			} else {
				this.on.run();
			}
		} else if (job != this.shown || job != null && job.end() != null && this.children().size() == 1) {
			rebuildWidgets();
		}
	}

	@Override
	public void onClose() {
		this.minecraft.gui.setScreen(this.parent);
	}

	@Override
	public void extractRenderState(GuiGraphicsExtractor g) {
		super.extractRenderState(g);
		int x = this.width / 2;
		int y = Math.max(20, this.height / 2 - 60);
		g.centeredText(this.font, this.title, x, y, 0xFFFFFFFF);
		y += 20;

		for (FormattedCharSequence line : this.lines) {
			g.centeredText(this.font, line, x, y, 0xFFC0C0C0);
			y += LINE;
		}

		y += 8;

		if (running()) {
			int w = Math.min(this.width - 40, 300);
			g.fill(x - w / 2, y, x + w / 2, y + 8, 0xFF101010);
			g.fill(x - w / 2 + 1, y + 1, x - w / 2 + 1 + (int) ((w - 2) * this.shown.done()), y + 7, BAR);
			g.centeredText(this.font, Component.translatable("throughput.saves.step." + this.shown.step().name().toLowerCase(Locale.ROOT)).append("  " + SavesScreen.clock(this.shown)), x, y + 13, 0xFF909090);
		} else if (this.shown != null && this.shown.why() != null) {
			for (FormattedCharSequence line : this.font.split(Component.literal(this.shown.why()), Math.min(this.width - 40, 340))) {
				g.centeredText(this.font, line, x, y, 0xFFE06050);
				y += LINE;
			}
		}
	}
}
