# The toolbar (wish 20)

Minecraft's toolbar stays where it is and looks as it does, and can do what the original's can.

## Which is the truth

**Minecraft's inventory is the truth about things. Our rows are only wishes.** A player has ten rows of nine places. A place
says what it is *for*, never holds anything, and exists for one player on the server. The nine slots in hand are Minecraft's own and
hold real stacks; so whatever reads the selected slot (Minecraft, other mods, our own building) sees what it always saw.
Changing rows means that the server lays the bag out anew, in one go: things change places two at a time, so nothing can be lost
or doubled. The core knows nothing of any of it.

The rule by which the two games live together:

> **The factory's items behave as in the original by themselves. Minecraft's own behave as in Minecraft, until the player sets a slot for them.**

Whoever uses none of this has Minecraft's toolbar, unchanged, in a world with a factory or without.

| | An item of the factory | A thing of Minecraft's | Either, in a slot the player has set |
|---|---|---|---|
| Number on the slot | that of the stack; on a pale icon all one carries | that of the stack | as for the factory's |
| The last piece is used | next stack from the bag; none left: a pale icon stays | slot is empty | as for the factory's |
| Some come in again | go to the pale icon's slot | first free slot | go to their slot |
| Something else is picked up | goes past the pale icon, as long as there is other room | first free slot | goes past it |
| Player puts something else there by hand | it lies there, the icon is forgotten | it lies there | the slot is for that from now on |

## Where the two games disagree

| The original | Minecraft | Here |
|---|---|---|
| Ten slots to a bar | Nine, with the keys 1 to 9 | **Nine to a row**, ten rows |
| The bar points at things in the bag | The bar is part of the bag | It stays part of the bag; the server keeps the right things in it |
| Pressing a slot's key again puts the thing back | Nothing happens | Minecraft's |
| Shift and a number brings a bar | Shift is sneaking, and numbers work with it | A key of its own to hold, **Z**, with 1 to 9; with the wheel, row by row |
| X turns the bars that are shown | X with a number loads a saved toolbar, in Creative only | **X** alone, when it is let go: with two rows shown they change places, with one the next comes. X with a number stays Minecraft's |
| Middle button sets or clears a slot | Middle button picks a block; in Creative's inventory it copies a stack | **K** for the slot in hand or, in the inventory, under the mouse; there the middle button too, but not in Creative |
| A click on an empty slot asks for what | Nothing there to click in play | K on an empty slot, or **B**: all ten rows, and a list of everything there is, with a search |
| One to four bars, one over the other | One, with hearts and food over it | One; **a second above it** if the player wants (a button in the rows' screen). Hearts, food and experience move up by its height, the bar itself never |
| Nobody runs out in Creative's like | Everything is at hand in Creative | A row brings what is missing in Creative. What is put away goes to the bag, or, if there is no room or it is there already, back to nowhere: the row makes it again |
| Slots tell qualities apart | - | They do; quality is part of the item. Of what wears out any piece will do, the same one first |

## Edges

- **A full bag.** A row can only bring in what it can swap out. What finds no room stays in the bar, and is not
  remembered as part of the row it was stuck in.
- **What is in hand** is never taken out of it, except by changing rows. A set slot holding something else (an emptied bucket, what came
  from the off hand) gets its own thing back when there is some in the bag and another slot is in hand.
- **Taking a set slot in hand** that is empty fetches its thing from elsewhere in the bar too.
- **Laying a row with the button held** goes on over the end of a stack: the next one is in the hand at once, and the row has no gap.
  If the slot is for something else and gets that back, the button must be let go before that is laid.
- **The pick key** takes the slot that has the thing, or the empty one that waits for it; a slot that waits for something else is
  taken only if no other is free, and gets its own back once another slot is in hand. What is picked is of the row in hand.
- **Shift and a click on a set slot** puts its stack into the bag, and it comes straight back: that is what the slot is for. K clears it.
- **Dying** leaves the rows; the things drop as always. The factory's items leave their icons.
- **Several players.** Rows are saved with each player on the server and sent to nobody else. The client only asks (*row 3*, *set place
  14 for this*); the server decides, so two quick presses, a slow line or a death in between cannot double anything. Setting a
  place for something never makes that thing, but in Creative, where the player could take it anyway.
- **A server without this mod**: nothing is asked and nothing drawn.
- **A mod is taken out:** only the places for its things are forgotten.
- **Other mods that draw over hearts or food** do not know of a second row and stay where they were; with one row nothing moves.
- **Blueprints and other tools** will be able to lie in a place: what it is for is stored as an item with its data, in a field that may
  be joined by others. Nothing of them is built.

## Keys

All four are in Minecraft's controls under *Factory*: X other row, Z choose a row (hold), K set or clear a slot, B all rows.
Whoever types in a search field writes letters with them.

## Where it is

`bar/Bag` lays out the bag (knows nothing of the game, unit tests), `bar/Rows` is what is remembered, `bar/Toolbar` the server's part and
what the hooks in `mixin/` ask; `client/bar/Bar` has keys, numbers and drawing, `client/screen/RowsScreen` the rows. `ToolbarClientTest` plays
all of it with keys and mouse: `./gradlew runClientGameTest -Ponly=ToolbarClientTest`; `PlacingClientTest` has what
picking and laying make of the rows.

## Taken over

`land/toolbar-start` began this: ten rows of nine, X on letting go, laying out by swaps, the number on a slot, and the test that
20,000 random bags keep what is in them come from there. Changed: Minecraft's things are not remembered unless asked; the factory's are
by themselves; nothing foreign falls into a waiting slot, instead of being cleared out of it afterwards; a second row; things one does
not have. It needs neither the small map nor the free mouse and stands on `main`.

What the original does is from its public wiki (*Quickbar*) as far as a search shows it: this machine may not open
`wiki.factorio.com` or `lua-api.factorio.com`. **Not found there, so from memory and to be checked against the game:** that the number counts the
whole bag, and how pale the icon is. There a thing is on the bar once; here two stacks of it can lie side by side, and the whole number on both
would count them twice. So a stack has its own number.
