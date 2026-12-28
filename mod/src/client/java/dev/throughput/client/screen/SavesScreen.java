package dev.throughput.client.screen;

import dev.throughput.Throughput;
import dev.throughput.client.saves.CopyJob;
import dev.throughput.client.saves.Copying;
import dev.throughput.client.saves.Factorio;
import dev.throughput.client.saves.FactorioSave;
import dev.throughput.client.saves.FolderDialog;
import dev.throughput.client.saves.Kinds;
import dev.throughput.client.saves.Land;
import dev.throughput.client.saves.Saves;
import dev.throughput.client.saves.Thumbs;
import dev.throughput.world.WorldKind;
import java.io.IOException;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.Optional;
import net.minecraft.client.Minecraft;
import net.minecraft.client.gui.GuiGraphicsExtractor;
import net.minecraft.client.gui.components.Button;
import net.minecraft.client.gui.components.ObjectSelectionList;
import net.minecraft.client.gui.screens.AlertScreen;
import net.minecraft.client.gui.screens.ConfirmScreen;
import net.minecraft.client.gui.screens.Screen;
import net.minecraft.client.gui.screens.worldselection.CreateWorldScreen;
import net.minecraft.client.gui.screens.worldselection.WorldCreationUiState;
import net.minecraft.client.input.MouseButtonEvent;
import net.minecraft.network.chat.CommonComponents;
import net.minecraft.network.chat.Component;
import net.minecraft.network.chat.FormattedText;
import net.minecraft.network.chat.MutableComponent;
import net.minecraft.locale.Language;
import net.minecraft.resources.Identifier;
import net.minecraft.util.FormattedCharSequence;
import org.jspecify.annotations.Nullable;

/**
 * On the left what lies in Factorio's own folder, which is only read; on the right the worlds here that are copies of it.
 * The two look different, and what is done on one side has its buttons under that side.
 */
public final class SavesScreen extends Screen {
	private static final int HEADER = 24;
	private static final int FOOTER = 56;
	private static final int TITLES = 30;
	private static final int GAP = 10;
	/** A save from this size on is said to take a while. */
	private static final long LARGE = 10 << 20;
	/** Of what is said of a copying that goes on, above the copies. */
	private static final int JOB = 58;
	private static final int ROW = 38;
	private static final int THEIRS = 0xFF8FA3B5;
	private static final int OURS = 0xFF7DB358;
	private static final int DIM = 0xFF909090;
	private static final int GOLD = 0xFFE0B050;
	private static final int BAD = 0xFFE06050;

	private final Screen parent;
	private Thumbs thumbs = new Thumbs();
	private @Nullable Column theirs;
	private @Nullable Column ours;
	private @Nullable Button copy;
	private @Nullable Button play;
	private @Nullable Button end;
	private List<FactorioSave> shownTheirs = List.of();
	private List<Saves.Copied> shownOurs = List.of();
	private @Nullable CopyJob shownJob;
	private int side;
	/** The folder of the world that has just been made. */
	private @Nullable String fresh;
	/** The save to select as soon as the saves are known. */
	private @Nullable String wanted;

	public SavesScreen(Screen parent) {
		this(parent, null);
	}

	public SavesScreen(Screen parent, @Nullable String wanted) {
		super(Component.translatable("throughput.saves.title"));
		this.parent = parent;
		this.wanted = wanted;
	}

	private static MutableComponent text(String key, Object... with) {
		return Component.translatable("throughput.saves." + key, with);
	}

	@Override
	protected void init() {
		this.side = Math.min((this.width - 3 * GAP) / 2, 300);
		int left = this.width / 2 - GAP / 2 - this.side;
		int right = this.width / 2 + GAP / 2;
		int top = HEADER + TITLES;
		int h = this.height - top - FOOTER;
		FactorioSave before = chosen();
		this.theirs = addRenderableWidget(new Column(this.minecraft, this.side, h, left, top));
		this.shownJob = Saves.job();
		int job = this.shownJob == null ? 0 : JOB;
		this.ours = addRenderableWidget(new Column(this.minecraft, this.side, h - job, right, top + job));
		int y = this.height - FOOTER + 6;
		this.copy = addRenderableWidget(Button.builder(text("copy"), b -> copy()).bounds(left, y, this.side, 20).build());
		this.play = addRenderableWidget(Button.builder(text("play"), b -> play()).bounds(right, y, this.side, 20).build());
		addRenderableWidget(Button.builder(text("folder"), b -> FolderDialog.open(Factorio.get().saves(), folder -> {
			Factorio.saves(folder);
			Saves.look();
		})).bounds(left, y + 24, this.side, 20).build());
		addRenderableWidget(Button.builder(CommonComponents.GUI_BACK, b -> onClose()).bounds(right, y + 24, this.side, 20).build());

		if (this.shownJob != null) {
			this.end = addRenderableWidget(Button.builder(CommonComponents.GUI_CANCEL, b -> end()).bounds(right + this.side - 64, top + JOB - 22, 60, 18).build());
		}

		fill(before == null ? null : before.name());
	}

	/** Cancels the copying, or puts away what is said of one that went wrong. */
	private void end() {
		if (this.shownJob != null && this.shownJob.end() == null) {
			this.shownJob.cancel();
		} else {
			Saves.job(null);
		}
	}

	@Override
	public void added() {
		this.thumbs = new Thumbs();
		Saves.look();
	}

	@Override
	public void removed() {
		this.thumbs.close();
	}

	private @Nullable FactorioSave chosen() {
		return this.theirs != null && this.theirs.getSelected() instanceof SaveRow r ? r.save : null;
	}

	/** Of the save that is selected. */
	public @Nullable String chosenName() {
		FactorioSave s = chosen();
		return s == null ? null : s.name();
	}

	/** Selects one of the player's saves, as a click on it does. */
	public void choose(String save) {
		this.theirs.children().stream().filter(r -> r instanceof SaveRow o && o.save.name().equals(save)).findFirst().ifPresent(this.theirs::setSelected);
	}

	private void fill(@Nullable String selected) {
		this.shownTheirs = Saves.theirs();
		this.shownOurs = Saves.ours();
		this.theirs.replaceEntries(this.shownTheirs.stream().<Row>map(SaveRow::new).toList());

		if (this.wanted != null && !this.shownTheirs.isEmpty()) {
			choose(this.wanted);
			this.wanted = null;
		} else if (selected != null) {
			choose(selected);
		}

		List<Row> rows = new ArrayList<>();
		this.shownOurs.forEach(c -> rows.add(new CopyRow(c)));
		this.ours.replaceEntries(rows);
		rows.stream().filter(r -> r instanceof CopyRow c && c.copy.id().equals(this.fresh)).findFirst().ifPresent(this.ours::setSelected);
	}

	@Override
	public void tick() {
		CopyJob j = Saves.job();

		if (j != null && (j.end() == CopyJob.End.DONE || j.end() == CopyJob.End.STOPPED)) {
			// What came of it is in the list from now on.
			this.fresh = j instanceof Copying c ? c.made() : null;
			Saves.job(null);
			Saves.look();
		}

		if (this.shownJob != Saves.job()) {
			rebuildWidgets();
			return;
		}

		if (this.end != null && this.shownJob != null) {
			this.end.setMessage(this.shownJob.end() == null ? CommonComponents.GUI_CANCEL : CommonComponents.GUI_OK);
		}

		if (this.shownTheirs != Saves.theirs() || this.shownOurs != Saves.ours()) {
			FactorioSave s = chosen();
			fill(s == null ? null : s.name());
		}

		FactorioSave s = chosen();
		boolean busy = this.shownJob != null && this.shownJob.end() == null;
		this.copy.active = s != null && !busy;
		String key = busy ? "copy.busy" : s != null && Saves.copy(s).isPresent() ? "copy.again" : "copy";
		this.copy.setMessage(s != null && !busy && s.size() > LARGE ? text(key + ".long", atBest(s), 3 * atBest(s) + 1) : text(key));
		this.play.active = this.ours.getSelected() instanceof CopyRow;
	}

	/** What the button below the saves does. */
	private void copy() {
		FactorioSave save = chosen();

		if (save == null) {
			return;
		}

		Path program = Factorio.get().program();

		if (program == null) {
			// It may have been installed since.
			Factorio.forget();
			program = Factorio.get().program();
		}

		if (program == null) {
			this.minecraft.gui.setScreen(new ConfirmScreen(show -> {
				this.minecraft.gui.setScreen(this);

				if (show) {
					FolderDialog.open(null, folder -> {
						if (Factorio.program(folder)) {
							copy();
						} else {
							this.minecraft.gui.setScreen(new AlertScreen(() -> this.minecraft.gui.setScreen(this), text("missing"), text("missing.there")));
						}
					});
				}
			}, text("missing"), text("missing.about"), text("missing.show"), CommonComponents.GUI_BACK));
		} else if (Factorio.agreed()) {
			settings(save, program);
		} else {
			Path found = program;
			this.minecraft.gui.setScreen(new ConfirmScreen(yes -> {
				if (yes) {
					Factorio.agree();
					settings(save, found);
				} else {
					this.minecraft.gui.setScreen(this);
				}
			}, text("ask"), text("ask.about"), text("ask.yes"), CommonComponents.GUI_CANCEL));
		}
	}

	/** Minecraft's own screen for a new world. What is set there is kept for the copy, and nothing is opened yet. */
	private void settings(FactorioSave save, Path program) {
		Minecraft mc = this.minecraft;
		CreateWorldScreen.openFresh(mc, () -> mc.gui.setScreen(this), (screen, layers, data, rules, packs) -> {
			try {
				Copying job = new Copying(save, program, mc.gameDirectory.toPath(), mc.getLevelSource().getBaseDir(), screen.getUiState().getTargetFolder(),
						folder -> Land.write(folder, layers.compositeAccess(), data, rules.orElse(null), packs));
				Saves.start(job);
				mc.gui.setScreen(this);
				return true;
			} catch (IOException e) {
				Throughput.LOG.error("Could not begin to copy {}", save.name(), e);
				return false;
			}
		});

		if (mc.gui.screen() instanceof CreateWorldScreen s) {
			s.getUiState().setName(save.name());
			s.getUiState().setGameMode(WorldCreationUiState.SelectedGameMode.CREATIVE);
		}
	}

	private void play() {
		if (this.ours.getSelected() instanceof CopyRow r) {
			this.minecraft.createWorldOpenFlows().openWorld(r.copy.id(), () -> this.minecraft.gui.setScreen(this));
		}
	}

	@Override
	public void onClose() {
		this.minecraft.gui.setScreen(this.parent);
	}

	/** What is said of a copying lies below its button. */
	@Override
	public void extractBackground(GuiGraphicsExtractor g) {
		super.extractBackground(g);

		if (this.shownJob != null) {
			job(g, this.width / 2 + GAP / 2, this.shownJob);
		}
	}

	@Override
	public void extractRenderState(GuiGraphicsExtractor g) {
		super.extractRenderState(g);
		g.centeredText(this.font, this.title, this.width / 2, 9, 0xFFFFFFFF);
		int left = this.width / 2 - GAP / 2 - this.side;
		int right = this.width / 2 + GAP / 2;
		head(g, left, THEIRS, true, "theirs");
		head(g, right, OURS, false, "ours");

		if (this.shownTheirs.isEmpty()) {
			empty(g, left, Saves.looking() ? "looking" : "none");
		}

		if (this.shownJob == null && this.shownOurs.isEmpty()) {
			empty(g, right, "none.ours");
		}
	}

	/** How long it has been going on. It moves on every second, however long a step stands. */
	static String clock(CopyJob job) {
		long s = job.seconds();
		return s / 60 + (s % 60 < 10 ? ":0" : ":") + s % 60;
	}

	/**
	 * Minutes to copy a save on a computer with nothing else to do. One of 51 MB took Factorio three minutes of computing, and ten
	 * by the clock where the computer had much else to do.
	 */
	private static long atBest(FactorioSave s) {
		return Math.max(1, Math.round((20 + s.size() / 1e6 * 3) / 60));
	}

	private static Object what(CopyJob job) {
		return job.save != null ? job.save : text("rules");
	}

	/** The copying that is going on, or why the last one came to nothing. */
	private void job(GuiGraphicsExtractor g, int x, CopyJob job) {
		int y = HEADER + TITLES;
		int w = this.side;
		g.fill(x, y, x + w, y + JOB - 2, 0xC0282828);
		g.outline(x, y, w, JOB - 2, job.end() == CopyJob.End.FAILED ? BAD : OURS);

		if (job.end() == CopyJob.End.FAILED) {
			g.text(this.font, cut(text("failed", what(job)).getString(), w - 12), x + 6, y + 5, 0xFFFFFFFF);
			int line = y + 16;

			for (var l : this.font.split(Component.literal(String.valueOf(job.why())), w - 12)) {
				g.text(this.font, l, x + 6, line, BAD);
				line += 10;
			}

			return;
		}

		String percent = (int) (100 * job.done()) + " %";
		String clock = clock(job);
		int end = x + w - 40;
		g.text(this.font, cut(text("copying", what(job)).getString(), w - 52 - this.font.width(clock)), x + 6, y + 5, 0xFFFFFFFF);
		g.text(this.font, clock, end - this.font.width(clock), y + 5, DIM);
		g.text(this.font, percent, x + w - 6 - this.font.width(percent), y + 5, 0xFFFFFFFF);
		g.fill(x + 6, y + 16, x + w - 6, y + 23, 0xFF101010);
		g.fill(x + 7, y + 17, x + 7 + (int) ((w - 14) * job.done()), y + 22, OURS);
		g.text(this.font, fit(text("step." + job.step().name().toLowerCase(Locale.ROOT)), w - 12), x + 6, y + 27, DIM);
		g.text(this.font, fit(text("meanwhile"), w - 76), x + 6, y + 41, DIM);
	}

	private void empty(GuiGraphicsExtractor g, int x, String key) {
		int y = HEADER + TITLES + 14;

		for (var line : this.font.split(text(key), this.side - 24)) {
			g.centeredText(this.font, line, x + this.side / 2, y, DIM);
			y += 10;
		}
	}

	/** What stands over a side: its colour, a lock on what is never changed, and what it is. */
	private void head(GuiGraphicsExtractor g, int x, int color, boolean locked, String key) {
		int y = HEADER;
		g.fill(x, y, x + this.side, y + TITLES - 2, 0xC0181818);
		g.fill(x, y, x + 3, y + TITLES - 2, color);
		int ix = x + 9;

		if (locked) {
			// A padlock.
			g.outline(ix + 2, y + 6, 8, 9, color);
			g.fill(ix, y + 12, ix + 12, y + 21, color);
			g.fill(ix + 5, y + 14, ix + 7, y + 18, 0xFF181818);
		} else {
			// A block of our own.
			g.fill(ix, y + 7, ix + 12, y + 21, 0xFF6B4A2E);
			g.fill(ix, y + 7, ix + 12, y + 11, color);
			g.fill(ix + 2, y + 11, ix + 4, y + 12, color);
			g.fill(ix + 7, y + 11, ix + 10, y + 13, color);
		}

		g.text(this.font, fit(text(key), this.side - 30), x + 27, y + 5, 0xFFFFFFFF);
		g.text(this.font, fit(text(key + ".about"), this.side - 30), x + 27, y + 16, color);
	}

	private String cut(String s, int w) {
		return this.font.width(s) <= w ? s : this.font.plainSubstrByWidth(s, w - this.font.width("...")) + "...";
	}

	/** With three dots where it had to be cut. */
	private FormattedCharSequence fit(Component c, int w) {
		return this.font.width(c) <= w ? c.getVisualOrderText()
				: Language.getInstance().getVisualOrder(FormattedText.composite(this.font.substrByWidth(c, w - this.font.width("...")), Component.literal("...").withStyle(c.getStyle())));
	}

	static String size(long bytes) {
		return bytes < 1 << 20 ? Math.max(1, bytes >> 10) + " KB" : bytes < 10 << 20 ? String.format(Locale.ROOT, "%.1f MB", bytes / 1048576.0) : (bytes >> 20) + " MB";
	}

	/** One of the two lists. */
	private static final class Column extends ObjectSelectionList<Row> {
		private Column(Minecraft mc, int w, int h, int x, int y) {
			super(mc, w, h, y, ROW);
			setX(x);
			this.centerListVertically = false;
		}

		@Override
		public int getRowWidth() {
			return this.width - 12;
		}

		@Override
		public int getRowLeft() {
			return getX() + 3;
		}

		@Override
		protected int scrollBarX() {
			return getRight() - 6;
		}
	}

	private abstract class Row extends ObjectSelectionList.Entry<Row> {
		/** A picture on the left and up to three lines beside it. */
		void lines(GuiGraphicsExtractor g, @Nullable Identifier picture, @Nullable Identifier otherwise, String name, Component second, Component third) {
			int x = getContentX();
			int y = getContentY();

			if (picture != null) {
				g.blit(picture, x, y, x + 32, y + 32, 0, 1, 0, 1);
			} else if (otherwise != null) {
				g.blit(otherwise, x, y, x + 32, y + 32, 0.3f, 0.8f, 0, 1);
			} else {
				g.fill(x, y, x + 32, y + 32, 0xFF33383D);
				g.centeredText(SavesScreen.this.font, "?", x + 16, y + 12, DIM);
			}

			int w = getContentRight() - x - 38;
			g.text(SavesScreen.this.font, cut(name, w), x + 37, y + 1, 0xFFFFFFFF);
			g.text(SavesScreen.this.font, fit(second, w), x + 37, y + 12, DIM);
			g.text(SavesScreen.this.font, fit(third, w), x + 37, y + 23, 0xFFFFFFFF);
		}
	}

	private final class SaveRow extends Row {
		private final FactorioSave save;
		private final Component state;

		private SaveRow(FactorioSave save) {
			this.save = save;
			Optional<Saves.Copied> c = Saves.copy(save);
			this.state = c.map(o -> Saves.newer(save, o) ? text("newer", Kinds.day(o.kind().copied())).withColor(GOLD) : text("copied", Kinds.day(o.kind().copied())).withColor(OURS))
					.orElseGet(() -> text("new").withColor(0xFF707070));
		}

		@Override
		public Component getNarration() {
			return Component.literal(this.save.name() + ", ").append(this.state);
		}

		@Override
		public void extractContent(GuiGraphicsExtractor g, boolean hovered) {
			lines(g, SavesScreen.this.thumbs.of(this.save), null, this.save.name(), text("played", Kinds.time(this.save.played()), size(this.save.size())), this.state);
		}
	}

	private final class CopyRow extends Row {
		private final Saves.Copied copy;

		private CopyRow(Saves.Copied copy) {
			this.copy = copy;
		}

		@Override
		public Component getNarration() {
			return Component.literal(this.copy.id());
		}

		@Override
		public void extractContent(GuiGraphicsExtractor g, boolean hovered) {
			WorldKind k = this.copy.kind();
			lines(g, SavesScreen.this.thumbs.of(this.copy), KindScreen.picture(WorldKind.Kind.SAVE), this.copy.id(), text("of", String.valueOf(k.save())),
					text("as_of", Kinds.time(k.played())).withColor(DIM));
		}

		@Override
		public boolean mouseClicked(MouseButtonEvent event, boolean twice) {
			if (twice) {
				play();
			}

			return super.mouseClicked(event, twice);
		}
	}
}
