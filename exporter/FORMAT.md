# Export bundle format, version 2

Written by `run_export.sh`, checked by `check_bundle.py`. `.json` files hold one
document, `.jsonl` files one JSON object per line. UTF-8, no byte order mark.
Key order inside an object means nothing.

**Since version 1.** Added: rail geometry (`length`, `rail_ends`,
`rail_segment`, rail_segments.jsonl, rail_crossings.jsonl), `signal_guards`,
`stop_on`, train `rails` and `carriage_track`, fluid `ports`, drill `resources`
and `mining_time`, logistic `reserved`, footprints.json. Moved: demolishers are
only in surface.json. Corrected here, data unchanged: `tiles`,
`mining_progress`, logistic `contents`, loader lines.

## Conventions

- **Absent means default.** Fields that are nil, `false`, an empty string or an
  empty list/object are left out unless stated otherwise. `{}` inside a list
  (for example a section's `filters`) is an empty slot.
- **Positions and distances** are integers in 1/256 tile: every field `x`, `y`,
  `z`, every box, every belt length and belt position. x grows east, y south.
  Fields measured in tiles say so.
- **Directions** (`dir`) are 0..15, north = 0, clockwise.
- **Orientation** is an integer, 65536 per turn, clockwise from north.
- **Energy** is joules; power and flow are joules per tick.
- **Speeds** are tiles per tick. **Ticks** are absolute game ticks.
- **Numbers** are the shortest text that reads back to the same 64-bit float; a
  whole number has no decimal point, so parse fields that may be fractional as
  floats.
- **Ref**: a reference to an entity. An integer is a unit number (unique in the
  whole save). An object `{name, x, y}` names an entity that has none (ore,
  tree) by its exact position on the same surface.
- **Quality** is always written in item rows. On an entity it is omitted when
  `normal`.

### Value conversion

Fields copied straight from the game's scripting API keep the API's name and
shape, with these rewrites at every depth:

| API value | Written as |
|---|---|
| entity | Ref |
| position or vector (`x`, `y`, maybe `z`) | same keys, 1/256 tile |
| bounding box | `[x0, y0, x1, y1]`, plus orientation as a fifth element if rotated |
| prototype, force, technology | its name |
| surface, player, platform | its index |
| train, logistic network, electric sub-network | its id |
| item stack | `{name, quality, count, extra?}` |

Enum fields are written by name where this document lists names. Enum numbers
nested in other data (for example `rail_direction` in a schedule) are numbers;
`defines.json` maps them.

Vectors the API gives as a plain pair (`movement`) stay `[x, y]` in tiles per
tick.

A signal is `{type?, name, quality?}`, with `type` omitted for items. A circuit
condition is `{first_signal, comparator, second_signal | constant, ...}`.

### Item row

`[lead, name, quality, count]` or `[lead, name, quality, count, extra]`.
`lead` is a 1-based slot index in inventories and a position on belts. `extra`
is present only when it has content:

| Key | Meaning |
|---|---|
| `spoil_tick`, `spoil_percent` | tick at which it spoils; 0..1 elapsed |
| `health` | 0..1, when damaged |
| `ammo` | rounds left in the top magazine |
| `durability` | left in the top item |
| `grid` | equipment grid (see entity `grid`) |
| `tags`, `label`, `entity_color` | as in the API |

## Files

```
manifest.json      prototypes.json   locale.json     defines.json   census.json
footprints.json
forces.jsonl       trains.jsonl      platforms.jsonl players.jsonl
circuits.jsonl     electric.jsonl    logistics.jsonl
surfaces/<index>-<name>/{surface.json, tiles, resources, entities, fluids,
                          rail_segments, rail_crossings .jsonl}
```

All state is read inside one event at the start of tick `manifest.tick`, before
that tick's entity updates.

### manifest.json

`format` (2), `mode` (`export`), `game_version`, `mods` {name: version}, `tick`,
`map_settings` (pollution, evolution, expansion, asteroids; the save's own
values, `false` omitted), `difficulty_settings`, and:

- `surfaces[]`: `index`, `name`, `folder`, `planet?`, `platform?` (its name),
  `chunks`, `entities`, `by_name`, `by_type` (these three are the game's own
  counts and include resources), `written` (the exporter's tally by name),
  `tiles` {name: count}, `belts` {`items` written, `stacks` written,
  `game_items` the game's own count}, `fluid_segments`,
  `rail_segments`.
- `totals`: `trains`, `platforms`, `circuit_networks`, `electric_networks`,
  `logistic_networks`, `robots_in_networks`.
- `problems[]`: `["type.field: message", count]`, reads the game refused for a
  reason other than "this type has no such field". A read that fails 50 times
  on a type without once working is not tried again on that type.

### prototypes.json, locale.json, defines.json, census.json

- `prototypes.json`: the game's data dump, byte for byte.
  `{type: {name: prototype}}`.
- `locale.json`: `{category: {name: display name}}`; categories are those of
  the game's locale dump (`item`, `entity`, `fluid`, `recipe`, `tile`, ...).
- `defines.json`: `{enum: {name: number}}`, nested as in the API. Several names
  may share a number.
- `footprints.json`: `{entity name: {tiles: [w, h], turns}}`. `tiles` is the
  footprint facing north. When `turns` is true, width and height swap for
  `dir mod 8 >= 4` (for four-way entities: east and west). When it is false the
  footprint never turns.
- `census.json`: human-readable summary; the importer does not need it.

### surfaces/*/surface.json

`index`, `name`, `planet?`, `platform?` (index), `chunks` `[[cx, cy], ...]`
(generated chunks), `properties` {surface property: number} (gravity, pressure,
magnetic field, solar power, day length, ...), `daytime` (0..1, 0 = noon),
`daytime_parameters` {dusk, evening, morning, dawn}, `always_day`,
`freeze_daytime`, `ticks_per_day`, `darkness`, `min_brightness`,
`solar_power_multiplier`, `wind_*`, `peaceful_mode`, `no_enemies_mode`,
`pollutant_type`, `has_global_electric_network`, `global_electric_network`
(sub-network id), `global_effect`, `map_gen_settings`.

- `segmented_units[]` (demolishers; this is their only home: they are not in
  entities.jsonl, though the manifest's counts include them and their
  segments): `id`, `name`, `force`, `health`, `max_health`, `speed`,
  `target_speed`, `body` (positions, head first), `segments[]` {id?,
  name, x, y, orientation}, head first. A segment's `id` is its entity's unit
  number, absent while that part is dormant (such parts are not in the game's
  entity counts either). The unit's own `id` is a separate number.
- `territories[]`: `chunks`, `patrol` (positions), `units` (segmented unit ids).

### surfaces/*/tiles.jsonl

One generated chunk per line: `cx`, `cy`, `palette` (tile names), `tiles` (1024
0-based palette indices, row by row from the north-west corner: index =
`(y mod 32) * 32 + (x mod 32)`), `hidden?` and `double_hidden?`
(`[[tile index, palette index], ...]`, what lies under placed tiles), and
`pollution?`.

### surfaces/*/resources.jsonl

One chunk with ore per line: `cx`, `cy`, `resources` {name: rows}. Row:
`[x, y, amount]`, or `[x, y, amount, initial_amount]` for infinite resources.
An ore is listed under the chunk containing its centre.

### surfaces/*/fluids.jsonl

Fluid segments (joined pipes sharing one pool): `id`, `capacity`, `name?`,
`amount?`, `temperature?`, `filter?`. Ids are unique per surface file.

### surfaces/*/entities.jsonl

One entity per line, everything except resources and demolishers. Ascending unit number; then
the entities without one, by y, x, name.

## Entity record

### Every entity

| Field | Meaning |
|---|---|
| `id` | unit number; absent on trees, rocks, fish and other scenery |
| `name`, `type` | prototype name and prototype type |
| `x`, `y` | centre |
| `dir` | omitted when 0 |
| `quality` | omitted when `normal` |
| `force` | omitted when `neutral` |
| `health` | only when damaged |
| `to_be_deconstructed` | marked for removal |

Trees, simple entities, fish, cliffs and corpses have only these, plus
`cliff_orientation` and `tree_stage`.

### Every other entity

| Field | Meaning |
|---|---|
| `orientation` | only when it differs from `dir * 4096` |
| `mirrored` | flipped across the axis it faces |
| `box` | collision box in the world |
| `tiles` | `[width, height]` in tiles **as placed**: already turned for the direction, curved rails included. Vehicles and rolling stock only have an orientation, so theirs is the unturned size; diagonal straight rails report 4 x 4. Rule in footprints.json |
| `status` | name from `defines.entity_status` |
| `disabled_by_control_behavior`, `disabled_by_recipe`, `disabled_by_script`, `frozen` | true when so |
| `destructible`, `minable_flag`, `operable` | written only when `false` |
| `energy`, `electric_buffer_size` | stored now, and capacity |
| `electric_networks` | sub-network ids, see electric.jsonl |
| `temperature` | heat buffer |
| `speed_bonus`, `productivity_bonus`, `consumption_bonus`, `pollution_bonus` | totals, 0.5 = +50 %, omitted when 0 |
| `effects` | module and beacon effects behind them |
| `beacons_count` | beacons reaching it |
| `backer_name`, `entity_label`, `color`, `tags`, `link_id` | as in the API |
| `item_requests`, `insert_plan`, `removal_plan`, `item_request_proxy`, `upgrade_to` | pending construction work |

`inventories[]`: `index` (`defines.inventory` number for that type), `name`,
`size`, `slots?` (item rows, occupied slots only), `bar?` (first blocked slot,
1-based), `filters?` (`[[slot, filter], ...]`). An empty inventory still
appears, with its size. Module slots are the inventory whose name ends in
`_modules`.

`fluids[]`: one per fluid storage: `index`, `capacity`, `name?`, `amount?`,
`temperature?`, `filter?`, `segment?` (id in fluids.jsonl), `connections?`
(`[[Ref, that entity's fluid index], ...]`). When `segment` is present the pool
is the truth and `amount` is only this entity's share of it.

`fluids[].ports[]`: every opening of the fluid box, connected or not: `kind`
(`normal`, `underground`, `linked`), `flow` (`input`, `output`,
`input-output`), `x`, `y` (tile centre inside the entity), `to_x`, `to_y` (tile
centre it opens towards) and, when connected, `target` (Ref), `target_index`
(its fluid index) and `target_port` (1-based port there).

`burner`: `fuel` {name, quality}, `remaining` joules in the burning item, `heat`.

`filters`: `[[slot, filter], ...]` for inserters, loaders, drills, collectors,
storage chests. Filter: `{name, quality?, comparator?}` or a plain name.

`grid`: `width`, `height`, `equipment[]` {name, quality, slot_x, slot_y (grid
slots), energy, shield, burner?}.

`wires[]`: `connector`, `network` (id; shared by every connector on the wire
network), `connections` (`[[Ref, connector], ...]`, with `radars` or `script` as
a third element for links no player made). Connectors: `pole_copper`,
`circuit_red`, `circuit_green`, `combinator_{input,output}_{red,green}`,
`power_switch_{left,right}_copper`. Each wire appears at both ends.

`control_behavior`: every setting of the entity's circuit behaviour under its
API name, `false` omitted. `type` and mode fields are names. Combinators add
`parameters`, `sections` and `signals_last_tick`.

`logistic_points[]`: `member` (`defines.logistic_member_index` number), `mode`
(`none`, `active_provider`, `storage`, `requester`, `passive_provider`,
`buffer`), `enabled`, `exact`, `trash_not_requested`, `network`, `sections`,
`filters` (what the sections add up to), `deliver` and `pickup` (items robots
are already bringing or fetching). `logistic_sections` replaces it on entities
with sections but no point.

Section: `index`, `type` (`defines.logistic_section_type` number), `group?`,
`active`, `multiplier`, `filters`.

### Belts

Types `transport-belt`, `underground-belt`, `splitter`, `lane-splitter`,
`loader`, `loader-1x1`, `linked-belt`. `lines[]` holds every transport line in
the game's order; line numbers are 1-based:

| Piece | Lines |
|---|---|
| belt | 1 left, 2 right |
| underground | 1 left, 2 right (the visible half tile); 3 left, 4 right (the buried run) |
| loader, loader-1x1, linked-belt | 1 left, 2 right, each 128 (2-tile loaders too) |
| lane-splitter | 1, 2 input (179); 3, 4 output (128) |
| splitter | 1, 2 left input; 3, 4 right input; 5, 6 left output; 7, 8 right output (odd = left lane) |

Each line: `len`, `items?` (item rows), `input_lines?`, `output_lines?`
(`[[unit number, line], ...]`), `seg_len`.

- **Position 0 is the exit end** and `len` the entry end. An item's position
  falls by the belt's speed each tick. Rows run front to back: ascending.
- **Links and `seg_len` describe the merged segment, not the piece.** The game
  joins consecutive lines into one segment; every piece in it reports the same
  external links and total length. Use `belt_neighbours` for piece to piece.
- Items are normally at least 64 apart, but about 0.2 % of neighbouring pairs in
  a real save are closer (mostly 56..63 at splitter exits, undergrounds and
  other joins, a few near 0). This is genuine game state; do not assume 64.
- The buried run belongs to the `input` end. The `output` end also reports lines
  3 and 4, with a nominal length and nothing linked; ignore them.
- Lengths: straight 256, curve 295 outer and 106 inner, underground half 128,
  splitter input 179 and output 128.

Other fields: `belt_neighbours` {`inputs`, `outputs`}, `belt_shape`
(`straight`, `left`, `right`), `belt_to_ground_type` (`input`, `output`),
`underground_belt_neighbour`, `linked_belt_type`, `linked_belt_neighbour`,
`splitter_filter`, `splitter_input_priority` and `splitter_output_priority`
(`left`, `none`, `right`), `loader_type`, `loader_container`,
`loader_filter_mode`, `loader_belt_stack_size_override`.

### Per type

| Type | Fields |
|---|---|
| inserter | `pickup_position`, `drop_position`, `pickup_target`, `drop_target`, `held_stack`, `held_stack_position`, `use_filters`, `inserter_filter_mode`, `inserter_stack_size_override` (0 = none), `inserter_target_pickup_count`, `inserter_spoil_priority`, `pickup_from_left_lane`, `pickup_from_right_lane` |
| assembling-machine, furnace, rocket-silo | `recipe` {name, quality}, `is_crafting`, `crafting_speed`, `crafting_progress` and `bonus_progress` (0..1), `products_finished`, `result_quality`, `previous_recipe`, `recipe_locked` |
| rocket-silo | `rocket_parts`, `rocket_silo_status`, `rocket`, `send_to_orbit_automatically`, `use_transitional_requests`, `transitional_request_target` |
| mining-drill | `mining_target`, `mining_progress`, `bonus_mining_progress`, `mining_area`, `mining_drill_filter_mode`, `drop_position`, `drop_target`, `mining_time`, `resources`; see below |
| lab | `lab_packs` `[[pack, durability left, quality], ...]` |
| beacon | `beacon_receivers` |
| generator, solar and kin | `energy_generated_last_tick`, `power_production`, `power_usage`, `input_flow_limit`, `output_flow_limit` |
| reactor, heat-pipe | `heat_neighbours`, `neighbour_bonus`, `neighbour_connectable_connections` |
| pump, offshore-pump, valve | `pumped_last_tick`, `pump_input_rail_targets`, `pump_output_rail_targets`, `valve_threshold_override` |
| roboport | `logistic_cell` {radii and `connection_distance` in tiles, `logistic_robots` and `construction_robots` docked inside, `charging`, `to_charge`} |
| robots | `robot_order_queue` (order `type` as in `defines.robot_order_type`), `logistic_network` |
| rails | see Rails |
| signals | `signal_guards` (see Rails), `signal_state`, `chain_signal_state`, `rail_layer`, `signal_rails`, `child_signals` |
| train-stop | `stop_on` (see Rails), `backer_name` (station name), `connected_rail`, `connected_rail_direction` (number, `defines.rail_direction`), `trains_limit`, `trains_count`, `train_reservations_count`, `train_stop_priority` |
| rolling stock | `train` (id), `speed`, `coupled` {front, back}, `is_headed_to_trains_front` |
| turrets | `kills`, `damage_dealt`, `shooting_target`, `priority_targets`, `ignore_unprioritised_targets`, `relative_turret_orientation` (0..1) |
| gate, wall | `is_opened`, `is_opening`, `is_closing`, `wall_neighbours` |
| agricultural-tower, plant | `owned_plants`, `crane_*`; `tick_grown` |
| platform and cargo | `cargo_bays`, `cargo_bay_connection_owner`, `cargo_hatches`, `cargo_pod_*`, `procession_tick` |
| ghosts, item-request-proxy | `ghost_name`, `ghost_type`, `ghost_unit_number`, `proxy_target` |
| item-entity | `stack` |

**Mining progress.** `mining_progress` and `bonus_mining_progress` count from 0
to the target ore's `mining_time`, not to 1: the unit is seconds of work at
mining speed 1. The fraction done is `mining_progress / mining_time`.
`mining_time` is copied from the target's prototype
(`resource.<name>.minable.mining_time` in prototypes.json) and is absent when
the drill has no target; progress may then still be non-zero.

`resources`: `{ore name: [[x, y], ...]}`, every ore whose centre is inside
`mining_area` and whose category the drill can mine. Amounts are in
resources.jsonl under the same position. Not written in traces.

### Rails

A piece has two ends, called `front` and `back` as in the API.

| Field | Meaning |
|---|---|
| `length` | arc length in 1/256 tile, rounded up; a ramp's includes the climb |
| `rail_length` | the same in tiles, unrounded |
| `rail_ends` | `[front, back]`, each `[x, y, dir, layer]`: exact position, direction pointing **out** of the piece, layer 0 ground or 1 elevated |
| `rail_links` | `[[end, turn, Ref, end of that rail], ...]`, turn `straight`, `left` or `right`, as the game reports them |
| `rail_segment` | id in rail_segments.jsonl; not written in traces |
| `inbound_signals`, `outbound_signals` | signals guarding the way into and out of the piece's block |

Two pieces connect where ends share position and layer and their directions
differ by 8. Odd directions are not even 22.5 degree steps: track there runs at
slope 1:2 (direction 1 is one tile east for two north). The outer curve piece
is a circular arc of 13 tiles radius; the inner one is close to its
continuation, and its `length` is about 11 units more than a smooth line between
its ends.

`signal_guards`: `[[Ref, end, slot], ...]`, the rail ends whose signal position
the signal stands on; at a junction there is one row per piece. Absent on
signals the game itself connects to nothing, which have no effect on trains:
`status` is `not_connected_to_rail` (no track there) or `cant_divide_segments`
(track, but no place to split it). Slot `in` guards
trains entering the piece through that end, `out` trains leaving through it;
`alternative_in` and `alternative_out` are the second positions some pieces
have. The kind is the entity type (`rail-signal`, `rail-chain-signal`), the
state is `signal_state` or `chain_signal_state`.

`stop_on`: `rail`, `towards` (the end arriving trains head for), `offset` (the
stop's own position along the piece, from its front end).
A train at the stop does not rest at `offset`: the front joint of its first
carriage rests exactly on the end it entered the piece by, the one opposite
`towards` (true of all 82 waiting trains in the reference save).

**rail_segments.jsonl**, all from the game. A segment is a run of track without
branch, signal or stop: `id` (its lowest rail unit number), `length`, `rails`
(in order), `ends` (front, back) {rail, rail_end, in_signal?, out_signal?,
stop?}, `overlaps` (ids of segments whose track collides with this one).

**rail_crossings.jsonl**, derived: pieces on one layer whose centre lines cross
and that share no end: `a`, `b` (a < b), `x`, `y`, `offset_a`, `offset_b` (from
each front end). The API only reports overlaps between whole segments; every row
here lies in such a pair. `overlaps` is wider: it also covers track that comes
too close without crossing.

The reader tries every attribute on every type, so a record may hold API
attributes not listed here; they follow the value conversion rules.

## Networks and world lists

**forces.jsonl**: `name`, `index`, every numeric bonus under its API name,
`technologies` {name: {researched, level, enabled, saved_progress?}} (`level` is
the next level to research for a repeatable technology), `current_research`,
`research_progress` (0..1), `research_queue`, `enabled_recipes`,
`recipe_productivity` {recipe: bonus}, `ammo_damage_modifiers`,
`gun_speed_modifiers`, `turret_attack_modifiers` (zeros omitted), `qualities`
and `space_locations` (unlocked), `relations`, `logistic_groups`, `surfaces`
{index: {evolution, spawn, items and fluids {produced, consumed}}}.

**trains.jsonl**: `id`, `surface`, `force`, `rails` (every piece under the
train, head to tail), `carriage_track`, `state` (name from
`defines.train_state`), `manual_mode`, `speed`, `weight`, `group?`,
`max_forward_speed`, `max_backward_speed`, `carriages` (front to back),
`locomotives` {front_movers, back_movers}, `front_end` and `back_end` {rail,
rail_direction, x, y, dir, layer} (`rail_direction` and `layer` are numbers, see
defines.json), `station?`, `signal?`, `path_end_stop?`,
`path?` {current (1-based), is_front, rails, total_distance,
travelled_distance}, `schedule?`.

`carriage_track`: one row per carriage in `carriages` order: `id`, `front` and
`back`, each `[rail, offset]`, for the joint nearer the train's head and the
other one, and `off_track`. Offsets run from the piece's front end. Derived,
because the API gives no distance along a piece: the joints lie half the
prototype's `joint_distance` either side of the carriage's position along its
orientation, moved to the nearest point of the train's own rails; `off_track` is
how far, in 1/256 tile (0 on straight track, up to about 8 on curves). The head of the train is the first carriage's `front`;
its body reaches further by the prototype's collision box.

A train waiting at a stop has `station`; one arriving at or held by a signal has
`signal`; `path_end_stop` is where it is heading.

**Schedule** (trains and platforms): `current` (1-based), `group?`, `records[]`,
`interrupts[]` {name, conditions, targets, inside_interrupt}, and activity
ticks. A record has `station` and `wait_conditions[]`.

**platforms.jsonl**: `index`, `name`, `force`, `surface`, `hub`, `state` (name
from `defines.space_platform_state`), `paused`, `speed`, `weight`, `location?`
or `connection?` with `distance?` (0..1), `last_location`, `schedule`,
`damaged_tiles`, `ejected_items`, `asteroid_chunks` {name, position, movement},
`completed_trips`, `scheduled_for_deletion`.

**circuits.jsonl**: `id`, `surface`, `wire` (`red`, `green`), `signals`
`[{signal, count}]`, `members` `[[Ref, connector], ...]`.

**electric.jsonl**: one sub-network per line: `id`, `surface`, `group` (lowest
id among sub-networks joined through closed power switches), `flow` (last tick,
for the whole group: satisfaction, production, accumulators), `accumulators`.

**logistics.jsonl**: `id`, `force`, `surface`, `name?`, `cells` (Refs),
`robot_limit`, `all_*_robots`, `available_*_robots`, `contents`, `reserved`.
`contents` is what is still **available**: stock minus what robots have been
sent to collect, so it is negative when more is promised than is there.
`reserved` lists those pickups; `contents + reserved` is the stock.

**players.jsonl**: `index`, `force`, `surface`, `x`, `y`, `connected`,
`inventories`. Player names are not exported.

## Not exported

Decoratives, smoke and particle state, map markers, blueprint libraries, train
kill records.

## Trace output

`run_export.sh <save> <dir> --trace <surface:x0,y0,x1,y1 | units:id,id,...>
--ticks <n> --every <k>` writes `manifest.json` and `trace.jsonl` instead.

`trace.jsonl` holds the entity record above plus `tick`, for each watched
entity at `first_tick`, `first_tick + k`, ... up to `first_tick + n`, ordered by
tick, then unit number. A record shows the state before that tick's entity
updates. With a box, entities whose collision box touches it at the first tick
are followed, wherever they go; those without a unit number are not. An entity
that disappears simply stops appearing.

The manifest has `mode` (`trace`), `first_tick`, `last_tick`, `every`,
`samples`, `rows`, `entities`, `box`, `surface`, `units`, `map_settings`,
`difficulty_settings`, `problems`.
