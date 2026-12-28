# Toolbar (wish 20): beginnings and what was agreed

Never compiled, never run. Based on `land/small-map`, because it uses `Buttons` and `FreeMouse` from there.

**The owner's words:** "We can keep the minecraft toolbar but have it be able to support the same functionality that the factorio one has." And as a general rule: the same position and the same buttons as in the original.

**Agreed with the coordinator**
- Nine to a row, ten rows. Minecraft's nine slots stay and hold real items.
- X goes to the next row when it is let go and no number was pressed meanwhile (Minecraft has X plus a number in creative for its saved toolbars, which stay as they are). In 26.4 every bind on a key gets its presses, so both work side by side.
- Changing rows is one transaction on the server. To be tested: a full bag, two quick presses, a delay on the line, dying in between.
- The factory's core is not involved, so multiplayer gets no harder.

**Mine, not agreed**
- Shift with X goes back a row. K keeps the slot in hand for what is in it, or no longer; with the mouse freed, the middle button does the same, as in the original.
- A slot that is not kept remembers what lay in it when its row was put away, so that a row comes back as it was.
- A kept slot fills itself from the bag; what it is not for is put away, but never what the player has in hand. Picking (`PickPayload` on `land/belts-carry`) puts things into whatever slot suits, so this must hold.
- The number on a kept slot is all one carries of the thing. When there is none, a pale picture stays.
- The shortcut bar to the right has only the Alt view for now (`key.throughput.alt_view`, on `land/alt-view`).
- Only the number of the row is shown, not a second row. The original shows several.

**Where**
- `bar/Rows`: the rows and how the bag is laid out. Things only ever change places two at a time, so nothing can be lost or doubled. `RowsTest` tries that on 20,000 random bags.
- `bar/Toolbar`: the message from the client, and the server's part.
- `client/bar/Bar`: keys, drawing, clicks. `mixin/client/HudMixin`: the number on a kept slot.
- `ToolbarClientTest`: the scenes for the window.

**Still to do before it can compile**
- `Buttons` must become a class with two lists, one by the map and `TOOLS` by the bar, with `width()`, and be public; `FreeMouse` must hand clicks to `Bar.click`.
- Register: `Toolbar.register()` in `Throughput`, `Bar.register()` in `ThroughputClient`, `client.HudMixin` in `throughput.mixins.json`, the test in the test mod's `fabric.mod.json`, and the names of the keys `key.throughput.toolbar_row` and `key.throughput.toolbar_keep`.
- The colours in `Bar` are guesses; Minecraft's own look is wanted.
