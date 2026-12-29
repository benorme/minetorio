/* C ABI of the Throughput core (docs/DESIGN.md section 12).
 *
 * Byte layouts of every buffer are described in src/layout.rs; the encoding of
 * actions and events is tp_sim::Action and tp_sim::Event. A test keeps the
 * constants here equal to layout.rs.
 *
 * THREADS
 *   Tick thread    tp_tick. One dedicated thread.
 *   View thread    tp_frame_acquire. One thread per view index; different views
 *                  may use different threads. Never blocks.
 *   Any thread     everything else, at any time, tp_world_copy included.
 *   tp_world_free  only once no other call on the handle is running or will be
 *                  made. Every pointer obtained from the handle dies with it.
 *
 * LOCKS (inside the core; the caller holds none)
 *   Write lock     tp_tick, for the whole tick including the frame fill, so a
 *                  reader sees the world between two ticks and never inside
 *                  one. tp_world_copy takes it for a moment to hand queued
 *                  actions to the world, then only reads.
 *   Read lock      tp_query_chunk, tp_query_planned, tp_query_entity, tp_query_force, tp_query_marks,
 *                  tp_query_marks_of, tp_query_seen, tp_query_wiring,
 *                  tp_query_copying, tp_proto_table, tp_stats,
 *                  tp_statistics, tp_checksum, and tp_world_copy while it copies.
 *                  They run beside each other and wait for at most the tick in progress; a tick
 *                  waits for the readers already inside. The two for marks are
 *                  asked again and again, so they take the lock several times
 *                  for a moment each.
 *   Own locks      tp_action_push, tp_events_drain and tp_view_set use small
 *                  queues of their own. They do not wait for a tick, except for
 *                  the moment in which it empties or fills those queues.
 *                  Of these tp_view_set is held up least: the tick takes its
 *                  lock only to copy a few numbers, so a render thread may
 *                  call it.
 *   No lock        tp_now, tp_frame_acquire, tp_abi_version, tp_last_error,
 *                  tp_copy_write, tp_copy_free, tp_export_assemble.
 *
 *   A render thread should call tp_view_set, tp_frame_acquire and tp_now and
 *   nothing else: everything under "Read lock" can wait for a whole tick.
 *
 * POINTERS
 *   Input pointers are read during the call only. Output buffers are written
 *   during the call only. The pointer from tp_frame_acquire stays valid and its
 *   bytes constant until the next tp_frame_acquire on the same view, or
 *   tp_world_free. A copy is not the world's and stays until tp_copy_free.
 *
 * ERRORS
 *   Negative results are errors. No panic crosses this boundary: a call that
 *   panics returns TP_E_POISONED, and so does every later call on that world.
 *   Such a world may be half way through a change, so it cannot be saved, only
 *   freed. tp_now and tp_checksum return (uint64_t)TP_E_POISONED.
 *   tp_last_error gives the text for the last call that failed on the calling
 *   thread; after TP_E_POISONED that is the original panic message, whichever
 *   thread hit it. */
#ifndef THROUGHPUT_H
#define THROUGHPUT_H

#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

#define TP_ABI_VERSION 83
#define TP_OK 0
#define TP_E_ARG (-1)
#define TP_E_SMALL (-2)
#define TP_E_NOT_FOUND (-3)
#define TP_E_IO (-4)
#define TP_E_FORMAT (-5)
#define TP_E_POISONED (-6)
#define TP_E_STOPPED (-7)
#define TP_FRAME_HEADER 72
#define TP_SECTION 160
#define TP_KINDS 12
#define TP_KIND_ITEMS 0
#define TP_KIND_ARMS 1
#define TP_KIND_ANIMS 2
#define TP_KIND_ROBOTS 3
#define TP_KIND_CARRIAGES 4
#define TP_KIND_SIGNALS 5
#define TP_KIND_STALLS 6
#define TP_KIND_CREATURES 7
#define TP_KIND_SHOTS 8
#define TP_KIND_BEAMS 9
#define TP_KIND_ASTEROIDS 10
#define TP_KIND_EFFECTS 11
#define TP_SECTION_MOVES 65535
#define TP_SECTION_HAS_ITEMS 65536
#define TP_BELT_ITEM 16
#define TP_BELT_ITEM_Y 5
#define TP_ARM 24
#define TP_ANIM 8
#define TP_ROBOT 32
#define TP_ROBOT_LOGISTIC 0
#define TP_ROBOT_CONSTRUCTION 1
#define TP_ROBOT_FLYING 2
#define TP_ROBOT_TO_CHARGE 3
#define TP_ROBOT_WAITING 4
#define TP_ROBOT_TO_PAD 5
#define TP_ROBOT_CHARGING 6
#define TP_ROBOT_TO_DOCK 7
#define TP_ROBOT_HOVERING 8
#define TP_ROBOT_STUCK 9
#define TP_ROBOT_WORKING 10
#define TP_CARRIAGE 36
#define TP_SIGNAL 8
#define TP_SIGNAL_CLOSED 0
#define TP_SIGNAL_SHUT 1
#define TP_SIGNAL_RESERVED 2
#define TP_SIGNAL_PARTIAL 3
#define TP_SIGNAL_OPEN 4
#define TP_STALL 8
#define TP_STALL_TICKS 30
#define TP_CREATURE 28
#define TP_CREATURE_REST 0
#define TP_CREATURE_MARCH 1
#define TP_CREATURE_CHASE 2
#define TP_CREATURE_STRIKE 3
#define TP_CREATURE_HALT 4
#define TP_CREATURE_RETURN 5
#define TP_HEAL_TICKS 30
#define TP_SHOT 32
#define TP_BEAM 24
#define TP_BEAM_TICKS 15
#define TP_NO_ITEM 65535
#define TP_MAX_VIEWS 4
#define TP_MAX_NEAR 16
#define TP_TILE_NONE 65535
#define TP_CHUNK_TILES_BYTES (32 * 32 * 2)
#define TP_ENTITY 18
#define TP_SHAPE_BELT_LEFT 1
#define TP_SHAPE_BELT_RIGHT 2
#define TP_SHAPE_ENTRY 3
#define TP_SHAPE_EXIT 4
#define TP_SHAPE_NORTH 1
#define TP_SHAPE_EAST 2
#define TP_SHAPE_SOUTH 4
#define TP_SHAPE_WEST 8
#define TP_SHAPE_CLIFF_WAYS 20
#define TP_SHAPE_CLIFF_LOOSE_FROM 32
#define TP_SHAPE_CLIFF_LOOSE_TO 64
#define TP_SHAPE_STOPPED 0x8000
#define TP_ORE 8
#define TP_WIRE 28
#define TP_PLANNED 23
#define TP_WIRE_COPPER 0
#define TP_WIRE_RED 1
#define TP_WIRE_GREEN 2
#define TP_WIRING_HEADER 12
#define TP_WIRING_PLACE 20
#define TP_NO_ENTITY 4294967295
#define TP_WIRING_NO 0
#define TP_WIRING_FAR 1
#define TP_WIRING_FREE 2
#define TP_WIRING_THERE 3
#define TP_RAIL 24
#define TP_RAIL_STRAIGHT 0
#define TP_RAIL_SLANT 1
#define TP_RAIL_CURVE_A 2
#define TP_RAIL_CURVE_B 3
#define TP_RAIL_RAMP 4
#define TP_RAIL_OTHER 5
#define TP_COLOUR 8
#define TP_DETAIL_HEAD 60
#define TP_INVENTORY 6
#define TP_SLOT 10
#define TP_INV_SETTINGS 1
#define TP_INV_READ_ONLY 2
#define TP_INV_FILTERS 4
#define TP_CLASS_INERT 0
#define TP_CLASS_CHEST 1
#define TP_CLASS_CRAFTER 2
#define TP_CLASS_BELT 3
#define TP_CLASS_LOADER 4
#define TP_CLASS_INSERTER 5
#define TP_CLASS_DRILL 6
#define TP_CLASS_LAB 7
#define TP_CLASS_POLE 8
#define TP_CLASS_SOURCE 9
#define TP_CLASS_DEVICE 10
#define TP_CLASS_PIPE 11
#define TP_CLASS_PUMP 12
#define TP_CLASS_BOILER 13
#define TP_CLASS_GENERATOR 14
#define TP_CLASS_REACTOR 15
#define TP_CLASS_ROBOPORT 16
#define TP_CLASS_TRACK 17
#define TP_CLASS_RAIL_SIGNAL 18
#define TP_CLASS_TRAIN_STOP 19
#define TP_CLASS_STOCK 20
#define TP_CLASS_BEACON 21
#define TP_CLASS_TURRET 22
#define TP_CLASS_WALL 23
#define TP_CLASS_GATE 24
#define TP_CLASS_RADAR 25
#define TP_CLASS_NEST 26
#define TP_CLASS_TREE 27
#define TP_CLASS_CARGO_BAY 30
#define TP_CLASS_THRUSTER 31
#define TP_CLASS_COLLECTOR 32
#define TP_STATUS_NONE 0
#define TP_STATUS_WORKING 1
#define TP_STATUS_LOW_POWER 2
#define TP_STATUS_NO_POWER 3
#define TP_STATUS_NO_FUEL 4
#define TP_STATUS_NO_TASK 5
#define TP_STATUS_WAIT_INPUT 6
#define TP_STATUS_WAIT_OUTPUT 7
#define TP_STATE_NO_RECIPE 0
#define TP_STATE_WAITING 1
#define TP_STATE_WORKING 2
#define TP_STATE_OUTPUT_FULL 3
#define TP_STATE_NO_FUEL 4
#define TP_DRILL_NO_ORE 0
#define TP_DRILL_MINING 1
#define TP_DRILL_OUTPUT_FULL 2
#define TP_DRILL_NO_FUEL 3
#define TP_DRILL_NO_FLUID 4
#define TP_BOILER_NO_INPUT 0
#define TP_BOILER_WORKING 1
#define TP_BOILER_OUTPUT_FULL 2
#define TP_BOILER_NO_HEAT 3
#define TP_LAB_NO_RESEARCH 0
#define TP_LAB_WAIT_PACKS 1
#define TP_LAB_WORKING 2
#define TP_ARM_TO_PICKUP 0
#define TP_ARM_AT_PICKUP 1
#define TP_ARM_TO_DROP 2
#define TP_ARM_AT_DROP 3
#define TP_ENERGY_VOID 0
#define TP_ENERGY_ELECTRIC 1
#define TP_ENERGY_BURNER 2
#define TP_ENERGY_HEAT 3
#define TP_ENERGY_FLUID 4
#define TP_FACT 12
#define TP_UNIT_COUNT 0
#define TP_UNIT_FRACTION 1
#define TP_UNIT_MICROJOULE 2
#define TP_UNIT_POWER 3
#define TP_UNIT_TICKS 4
#define TP_UNIT_POSITION 5
#define TP_UNIT_FLUID_AMOUNT 6
#define TP_UNIT_ITEM 7
#define TP_UNIT_FLUID 8
#define TP_UNIT_ENTITY 9
#define TP_UNIT_RESOURCE 10
#define TP_UNIT_TECH 11
#define TP_UNIT_NETWORK 12
#define TP_UNIT_TEMPERATURE 13
#define TP_UNIT_DAMAGE 14
#define TP_FACT_PICKUP_ENTITY 1
#define TP_FACT_PICKUP_X 2
#define TP_FACT_PICKUP_Z 3
#define TP_FACT_DROP_ENTITY 4
#define TP_FACT_DROP_X 5
#define TP_FACT_DROP_Z 6
#define TP_FACT_HAND_SIZE 7
#define TP_FACT_SWING_TICKS 8
#define TP_FACT_ORE 9
#define TP_FACT_ORE_LEFT 10
#define TP_FACT_RESEARCH 11
#define TP_FACT_RESEARCH_PROGRESS 12
#define TP_FACT_BELT_ITEMS 13
#define TP_FACT_BELT_SPEED 14
#define TP_FACT_FUEL_ENERGY 15
#define TP_FACT_CRAFT_ENERGY 16
#define TP_FACT_FLUID_IN 17
#define TP_FACT_FLUID_OUT 18
#define TP_FACT_FLUID_AMOUNT 19
#define TP_FACT_NETWORK 20
#define TP_FACT_NET_SATISFACTION 21
#define TP_FACT_NET_DEMAND 22
#define TP_FACT_NET_SUPPLY 23
#define TP_FACT_NET_STORED 24
#define TP_FACT_NET_CAPACITY 25
#define TP_FACT_CHARGE 26
#define TP_FACT_CHARGE_CAPACITY 27
#define TP_FACT_WIRE 28
#define TP_FACT_HAND_LIMIT 29
#define TP_FACT_LEAVE_LISTED 30
#define TP_FACT_LANES 31
#define TP_FACT_IN_SIDE 32
#define TP_FACT_OUT_SIDE 33
#define TP_FACT_SPLIT_FILTER 34
#define TP_FACT_STORE 35
#define TP_FACT_PRODUCED 36
#define TP_FACT_TEMPERATURE 60
#define TP_FACT_PUMP_FLOW 61
#define TP_FACT_MADE 62
#define TP_FACT_OFFERED 63
#define TP_FACT_BURNING 64
#define TP_FACT_NEIGHBOURS 65
#define TP_FACT_HEAT_OUTPUT 66
#define TP_FACT_PUMP_FILTER 67
#define TP_FACT_FILTERING 68
#define TP_FACT_HAND_MOST 69
#define TP_FACT_ORE_KIND 70
#define TP_FACT_ORE_KIND_LEFT 71
#define TP_FACT_PRODUCTIVITY 72
#define TP_FACT_TICK 73
#define TP_FACT_KILLS 90
#define TP_FACT_DAMAGE_DEALT 91
#define TP_PART_CONTROL 1
#define TP_PART_COMBINATOR 2
#define TP_PART_SIGNALS 3
#define TP_PART_DEVICE 4
#define TP_PART_FLUIDS 5
#define TP_PART_LOGISTIC_CHEST 6
#define TP_PART_ROBOPORT 7
#define TP_PART_LOGISTIC_NETWORK 8
#define TP_PART_STOP 9
#define TP_PART_RAIL_SIGNAL 10
#define TP_PART_TRAIN 11
#define TP_PART_STATIONS 12
#define TP_PART_CARRIAGE 13
#define TP_PART_RESEARCH 14
#define TP_PART_BEACON 15
#define TP_PART_RECIPES 16
#define TP_PART_SILO 17
#define TP_PART_TURRET 18
#define TP_PART_DOCK 19
#define TP_PART_PLATFORM 20
#define TP_PART_COLLECTOR 21
#define TP_EV_SURFACE_CREATED 0
#define TP_EV_TILES_CHANGED 1
#define TP_EV_BUILT 2
#define TP_EV_REMOVED 3
#define TP_EV_CHANGED 4
#define TP_EV_GIVE_ITEMS 5
#define TP_EV_REJECTED 6
#define TP_EV_ITEM_SPILLED 7
#define TP_EV_RESEARCH_FINISHED 8
#define TP_EV_ORE_GONE 9
#define TP_EV_SPEAKER 40
#define TP_EV_GHOST_PLACED 60
#define TP_EV_GHOST_REMOVED 61
#define TP_EV_DECONSTRUCT_MARKED 62
#define TP_EV_ROBOT_LOST 63
#define TP_EV_PLANS_CHANGED 64
#define TP_EV_SIGNAL_CHANGED 70
#define TP_EV_TRAIN_ARRIVED 71
#define TP_EV_TRAIN_DEPARTED 72
#define TP_EV_TRAINS_MET 73
#define TP_EV_ENTITY_HURT 90
#define TP_EV_ENTITY_MENDED 91
#define TP_EV_ENTITY_DESTROYED 92
#define TP_EV_CREATURE_DIED 93
#define TP_EV_GATE_MOVED 94
#define TP_EV_CHUNKS_SEEN 95
#define TP_EV_PLATFORM_CREATED 100
#define TP_EV_PLATFORM_STATE 101
#define TP_EV_PLATFORM_ARRIVED 102
#define TP_EV_PLATFORM_DEPARTED 103
#define TP_EV_POD_SENT 104
#define TP_EV_POD_LANDED 105
#define TP_EV_ASTEROID_HIT 106
#define TP_EV_PLATFORM_PASSED 107
#define TP_REJECT_NO_TRACK 70
#define TP_REJECT_WRONG_FORCE 80
#define TP_REJECT_LOCKED 81
#define TP_REJECT_NO_PLATFORM 100
#define TP_REJECT_NOT_THERE 101
#define TP_REJECT_NO_ROCKET 102
#define TP_REJECT_NO_FOUNDATION 103
#define TP_REJECT_NO_ENTITY 1
#define TP_REJECT_NO_SURFACE 2
#define TP_REJECT_BAD_PROTO 3
#define TP_REJECT_BLOCKED 4
#define TP_REJECT_UNSUPPORTED 5
#define TP_REJECT_BAD_RECIPE 6
#define TP_REJECT_FLUID_MIX 50
#define TP_REJECT_LATE 240
#define TP_REJECT_DUPLICATE 241
#define TP_ACTION_HEADER 15
#define TP_AC_CREATE_SURFACE 0
#define TP_AC_SET_TILES 1
#define TP_AC_BUILD 2
#define TP_AC_MINE 3
#define TP_AC_ROTATE 4
#define TP_AC_SET_RECIPE 5
#define TP_AC_PUT_STACK 6
#define TP_AC_TAKE_STACK 7
#define TP_AC_SET_FILTER 8
#define TP_AC_SET_BAR 9
#define TP_AC_FLIP 10
#define TP_AC_SET_SPLITTER 11
#define TP_AC_SET_INSERTER 12
#define TP_AC_WIRE 13
#define TP_AC_SET_RESEARCH 14
#define TP_AC_SET_DAY 15
#define TP_AC_SET_ORE 16
#define TP_AC_SET_OBSTACLES 17
#define TP_AC_OPEN_SURFACE 18
#define TP_AC_OPEN_LAND 19
#define TP_AC_OPEN_CHUNKS 20
#define TP_AC_SEE 23
#define TP_AC_LAY_FLOOR 21
#define TP_AC_TAKE_FLOOR 22
#define TP_FLOORS_AT_ONCE 1024
#define TP_AC_SORT 24
#define TP_HOST 65535
#define TP_AC_WIRE_SIGNAL 40
#define TP_AC_WIRE_COPPER 41
#define TP_AC_SET_CONTROL 42
#define TP_AC_SET_COMBINATOR 43
#define TP_AC_SET_DEVICE 44
#define TP_AC_SET_FILTERING 45
#define TP_AC_COPY_SETTINGS 46
#define TP_AC_SET_PUMP_FILTER 50
#define TP_AC_FLUSH 51
#define TP_ANY_BOX 255
#define TP_AC_SET_REQUESTS 60
#define TP_AC_SET_REQUEST_RULES 61
#define TP_AC_SET_STORAGE_FILTER 62
#define TP_AC_PLACE_GHOST 63
#define TP_AC_CANCEL_GHOST 64
#define TP_AC_MARK_DECONSTRUCT 65
#define TP_AC_SET_STOP 70
#define TP_AC_SET_SCHEDULE 71
#define TP_AC_SET_TRAIN_MANUAL 72
#define TP_AC_SEND_TRAIN 73
#define TP_AC_PART_TRAIN 74
#define TP_AC_JOIN_TRAIN 75
#define TP_AC_SET_COLOUR 76
#define TP_AC_DROP_RESEARCH 80
#define TP_AC_HANDMADE 81
#define TP_AC_GATHER 82
#define TP_AC_SET_PRIORITY 90
#define TP_AC_SET_REBUILD 91
#define TP_AC_DEBUG_HIVE 92
#define TP_AC_DEBUG_BUILD 93
#define TP_AC_DEBUG_CREATURES 94
#define TP_AC_DEBUG_DAMAGE 95
#define TP_AC_DEBUG_POLLUTION 96
#define TP_AC_CREATE_PLATFORM 100
#define TP_AC_SET_PLANET 101
#define TP_AC_SET_PLATFORM_SCHEDULE 102
#define TP_AC_SET_PLATFORM_PAUSED 103
#define TP_AC_SEND_PLATFORM 104
#define TP_AC_LAUNCH_ROCKET 105
#define TP_AC_SET_SPACE_REQUESTS 106
#define TP_AC_SET_SILO 107
#define TP_AC_SET_COLLECTOR 108
#define TP_AC_DROP_CARGO 109
#define TP_ROLE_MAIN 0
#define TP_ROLE_INPUT 1
#define TP_ROLE_OUTPUT 2
#define TP_ROLE_FUEL 3
#define TP_ROLE_MODULES 4
#define TP_ROLE_BURNT 5
#define TP_ROLE_TRASH 60
#define TP_ROLE_ROBOTS 61
#define TP_ROLE_AMMO 90
#define TP_ROLE_CARGO 100
#define TP_ROLE_HAND 16
#define TP_ROLE_LANE 17
#define TP_ANY_SLOT 65535
#define TP_TABLE_TILES 0
#define TP_TABLE_ITEMS 1
#define TP_TABLE_ENTITIES 2
#define TP_TABLE_SURFACES 3
#define TP_TABLE_FLUIDS 4
#define TP_TABLE_RECIPES 5
#define TP_TABLE_QUALITIES 6
#define TP_TABLE_RESOURCES 7
#define TP_TABLE_TECHS 8
#define TP_TABLE_FORCES 20
#define TP_TABLE_SIGNALS 21
#define TP_TABLE_SHOTS 22
#define TP_TABLE_PLACES 23
#define TP_LOOK_NONE 0
#define TP_LOOK_BULLET 1
#define TP_LOOK_RAY 2
#define TP_LOOK_LIGHTNING 3
#define TP_LOOK_SPIT 4
#define TP_LOOK_FLAME 5
#define TP_LOOK_SHELL 6
#define TP_LOOK_ROCKET 7
#define TP_RECIPE_PART 21
#define TP_GROUND_SOIL 0
#define TP_GROUND_TURF 1
#define TP_GROUND_SAND 2
#define TP_GROUND_ROCK 3
#define TP_GROUND_PAVED 4
#define TP_GROUND_WATER 5
#define TP_GROUND_PATH 6
#define TP_GROUND_LAVA 7
#define TP_GROUND_SPACE 8
#define TP_BELT_PLAIN 0
#define TP_BELT_UNDERGROUND 1
#define TP_BELT_SPLITTER 2
#define TP_BELT_LOADER 3
#define TP_BELT_LINKED 4
#define TP_BELT_LANE_SPLITTER 5
#define TP_PUMP_GROUND 1
#define TP_AREA_POWER 0
#define TP_AREA_CARRY 1
#define TP_AREA_BUILD 2
#define TP_AREA_BEACON 3
#define TP_AREA_RANGE 4
#define TP_AREA_DIG 5
#define TP_LET_GO 1
#define TP_PF_BELT 1
#define TP_PF_ARM 2
#define TP_PF_ANIMATED 4
#define TP_PF_FACES 8
#define TP_PF_TURNS 16
#define TP_PF_WIRED 32
#define TP_PF_HIGH 64
#define TP_IF_FUEL 1
#define TP_IF_MODULE 2
#define TP_RF_ENABLED 1
#define TP_RF_HIDDEN 2
#define TP_RF_BY_HAND 4
#define TP_TRIGGER_LAB 0
#define TP_TRIGGER_MAKE 1
#define TP_TRIGGER_MINE 2
#define TP_TRIGGER_BUILD 3
#define TP_TRIGGER_PLATFORM 4
#define TP_TRIGGER_OTHER 5
#define TP_STATS 92
#define TP_MARKS_HEADER 16
#define TP_MARKED 20
#define TP_MARK 8
#define TP_MARK_LETTERS 32
#define TP_MARK_MAKES 0
#define TP_MARK_MODULE 1
#define TP_MARK_FILTER 2
#define TP_MARK_HOLDS 3
#define TP_MARK_ASKS 4
#define TP_MARK_AMMO 5
#define TP_MARK_WAY_IN 6
#define TP_MARK_WAY_OUT 7
#define TP_MARK_CARRIES 8
#define TP_MARK_SIDE_IN 9
#define TP_MARK_SIDE_OUT 10
#define TP_MARK_FIRST 11
#define TP_MARK_SIGN 12
#define TP_MARK_SECOND 13
#define TP_MARK_RESULT 14
#define TP_MARK_SAYS 15
#define TP_MARK_JOINT 16
#define TP_MARK_ITEM 0
#define TP_MARK_FLUID 1
#define TP_MARK_RECIPE 2
#define TP_MARK_RESOURCE 3
#define TP_MARK_SIGNAL 4
#define TP_MARK_CHUNK 5
#define TP_MARK_NUMBER 6
#define TP_MARK_TEXT 7
#define TP_MARK_ARROW 8
#define TP_MARK_SYMBOL 9
#define TP_MARK_LEAVE 1
#define TP_MARK_TAKES 2
#define TP_MARK_GIVES 4
#define TP_SIGN_OP 0
#define TP_SIGN_CMP 16
#define TP_SIGN_SELECT 32
#define TP_SIGN_SWITCH 48
#define TP_LAND_SETTINGS 82
#define TP_LAND_NEWEST 1
#define TP_LAND_KINDS 6
#define TP_LAND_PATCH 24
#define TP_LAND_WELL 12

uint32_t tp_abi_version(void);
/* UTF-8 text of this thread's last error; its length, 0 if there was none.
 * Text longer than cap is cut at a character. buf = NULL only reports. */
int32_t  tp_last_error(uint8_t *buf, uint32_t cap);

/* An exported bundle, or the built-in demo world for the path "demo". The demo
 * takes options for tests: "demo#stress=N" adds N belt loops, "demo#panic=N"
 * fails on purpose in tick N. */
int32_t  tp_world_from_bundle(const uint8_t *path, uint32_t len, void **out);
/* Makes the bundle that tp_world_from_bundle reads: from raw, the folder the
 * exporter mod wrote, and script_output, the folder with the game's own dumps
 * (data-raw-dump.json, *-locale.json). Needs no world and may run on any thread;
 * it takes seconds and uses several threads, two less than the computer has.
 * watch: two aligned uint32_t that stay valid during the call. [0] is written: how
 * far it is, 0 to 1000. [1] is read: any thread may set it to something else than
 * 0, and the call ends soon after with TP_E_STOPPED. Both are read and written
 * atomically. After any result but TP_OK the folder bundle holds an unfinished
 * bundle, which the caller deletes. TP_E_IO: a file is missing, or cannot be
 * read or written ("the disk is full" by itself); TP_E_FORMAT: a raw file does not
 * hold what the mod writes. */
int32_t  tp_export_assemble(const uint8_t *raw, uint32_t raw_len,
                            const uint8_t *script_output, uint32_t script_output_len,
                            const uint8_t *bundle, uint32_t bundle_len, uint32_t *watch);
/* A file written by tp_copy_write or by tp_sim World::save, of today's form or of any
 * older one that opens. A file is only ever read; TP_E_FORMAT: it is damaged, or of a form
 * that this core cannot open. */
int32_t  tp_world_load(const uint8_t *path, uint32_t len, void **out);
/* The form such a file has: 0 if it is today's, above 0 if it is an older one that opens.
 * Reads no more than its beginning, so it may be damaged further on. */
int32_t  tp_world_form(const uint8_t *path, uint32_t len);
/* As tp_world_load. An older world goes by the prototypes in its file. What they lack is
 * taken, by name, from those of the world rules, which may be NULL and is only read. A save
 * of the new world has it all, so whoever opens it first decides for good. */
int32_t  tp_world_open(const uint8_t *path, uint32_t len, void *rules, void **out);
/* Lines of UTF-8 for a log: which values of an older world's prototypes came from where.
 * Empty for a world of today's form. The size if buf is NULL. */
int32_t  tp_world_told(void *w, uint8_t *buf, uint32_t cap);
/* A new world with the prototypes of w and nothing built. open = 0: one that knows
 * nothing; otherwise all that opens something is known and no bonus is. */
int32_t  tp_world_fresh(void *w, uint32_t open, void **out);
void     tp_world_free(void *w);

/* What a save holds, queued actions and undrained events too, as the world stands
 * between two ticks. The world waits for this call only. The copy is the
 * caller's: it outlives the world and may be written on any thread. */
int32_t  tp_world_copy(void *w, void **out);
/* Writes the save into the file at path. A caller who wants the last good save
 * kept writes beside it and renames: a file left by an error is not whole. */
int32_t  tp_copy_write(void *copy, const uint8_t *path, uint32_t len);
void     tp_copy_free(void *copy);

/* Exactly one tick, then one new frame per view that was set. */
int32_t  tp_tick(void *w);
/* The next tick to run, which is also the number of ticks run. */
uint64_t tp_now(void *w);
uint64_t tp_checksum(void *w);
/* One action. TP_E_FORMAT if it is not exactly one well-formed action. What the
 * sim then refuses comes back as a TP_EV_REJECTED event. */
int32_t  tp_action_push(void *w, const uint8_t *buf, uint32_t len);
/* Whole events only, oldest first; repeat until 0. */
int32_t  tp_events_drain(void *w, uint8_t *buf, uint32_t cap);

/* Centre and radii in 32x32 sim chunks: near_radius for arms and machines,
 * item_radius for belt items, which is cut to near_radius; both are cut to
 * TP_MAX_NEAR. Takes effect with the next tick. Chunks that stay in view keep
 * their versions, so moving the centre costs what comes into view. */
int32_t  tp_view_set(void *w, uint32_t view, uint16_t surface, int32_t cx, int32_t cz,
                     uint16_t near_radius, uint16_t item_radius);
/* The latest frame: a header, a directory of one section per chunk, and their
 * records (src/layout.rs). A reader that keeps what it made of a section needs
 * to look at it again only when its version changed. */
int32_t  tp_frame_acquire(void *w, uint32_t view, const uint8_t **ptr, uint32_t *len);
/* Queries return the byte count; buf = NULL only reports it. A chunk of land that
 * is made up (TP_AC_OPEN_LAND) and not open yet reads as its ground and ore, with
 * nothing on it; that is made without the lock, so no tick waits for it. */
int32_t  tp_query_chunk(void *w, uint16_t surface, int32_t cx, int32_t cz, uint8_t *buf, uint32_t cap);
int32_t  tp_query_entity(void *w, uint32_t entity, uint8_t *buf, uint32_t cap);
/* What is to be built and to be taken away in a chunk (src/layout.rs).
 * TP_EV_PLANS_CHANGED says when it is another. */
int32_t  tp_query_planned(void *w, uint16_t surface, int32_t cx, int32_t cz, uint8_t *buf, uint32_t cap);
/* The tail of an entity's answer, for a force: TP_PART_RESEARCH, and as
 * TP_PART_RECIPES what its players can make with their hands. */
int32_t  tp_query_force(void *w, uint32_t force, uint8_t *buf, uint32_t cap);
/* What the Alt view shows in a chunk (src/layout.rs). It starts with a sum over
 * the rest: if that is the one from last time, nothing changed. Trains are not
 * in it: they are asked for by their ids, n of them. */
int32_t  tp_query_marks(void *w, uint16_t surface, int32_t cx, int32_t cz, uint8_t *buf, uint32_t cap);
int32_t  tp_query_marks_of(void *w, const uint32_t *ids, uint32_t n, uint8_t *buf, uint32_t cap);
/* A wire of a kind (TP_WIRE_COPPER, _RED, _GREEN) in hand: where the entity `to` takes
 * one, and what a click there would do if the wire has begun at `from`
 * (TP_NO_ENTITY if it has not). One look at two entities. */
int32_t  tp_query_wiring(void *w, uint32_t kind, uint32_t from, uint32_t to, uint8_t *buf, uint32_t cap);
/* Whether TP_AC_COPY_SETTINGS from the one to the other gives anything: 1 or 0.
 * Of one and itself: whether it has anything to give. */
int32_t  tp_query_copying(void *w, uint32_t from, uint32_t to);
int32_t  tp_proto_table(void *w, uint32_t kind, uint8_t *buf, uint32_t cap);
/* The force a player belongs to, a row of TP_TABLE_FORCES. One the world was not
 * told about is in the force marked there as the players' own. */
int32_t  tp_player_force(void *w, uint16_t player);
#define TP_SEEN_REGION 32
/* The chunks of a surface that a force has seen: for each region of
 * TP_SEEN_REGION by TP_SEEN_REGION chunks in which there are any, its place x and
 * z (i32, in regions) and a u32 per row of chunks, the lowest bit in the west. */
int32_t  tp_query_seen(void *w, uint8_t force, uint16_t surface, uint8_t *buf, uint32_t cap);
int32_t  tp_stats(void *w, uint8_t *buf, uint32_t cap);
/* What was made, used, built, lost, polluted and drawn, now and over time. The question
 * is text, such as "kind=items&surface=nauvis&span=1h&top=10", the answer JSON; both are
 * described in scripts/README.md. TP_E_ARG and tp_last_error tell of a bad question. Sizing
 * it with buf = NULL costs as much as the answer, so rather begin with a large buffer. */
int32_t  tp_statistics(void *w, const uint8_t *question, uint32_t len, uint8_t *buf, uint32_t cap);

/* Land made up from a seed, the same for the same settings whenever, wherever
 * and in whatever order it is asked for. No world is needed, and any thread may
 * call. Settings are TP_LAND_SETTINGS bytes; lengths are tiles from where a
 * player starts; x1 and z1 are the first tiles beyond a rectangle.
 *
 * The furthest a patch of each kind goes from its middle, TP_LAND_KINDS numbers. */
int32_t  tp_land_reach(const uint8_t *settings, uint32_t len, int32_t *out);
/* The patches that may reach into a rectangle, as records. Returns the bytes. */
int32_t  tp_land_patches(const uint8_t *settings, uint32_t len, int32_t x0, int32_t z0, int32_t x1, int32_t z1,
                         uint8_t *buf, uint32_t cap);
/* One patch alone, whatever else lies there: the content of every tile of the
 * rectangle, row by row, and its wells as records. Returns the bytes of those. */
int32_t  tp_land_patch(const uint8_t *settings, uint32_t len, uint64_t id, int32_t x0, int32_t z0, int32_t x1, int32_t z1,
                       uint32_t *amounts, uint8_t *wells, uint32_t cap);
/* A chunk of 32x32 tiles with all patches: a kind plus one, or 0, and the
 * content of every tile, and its wells. Returns the bytes of those. */
int32_t  tp_land_chunk(const uint8_t *settings, uint32_t len, int32_t cx, int32_t cz,
                       uint8_t *kinds, uint32_t *amounts, uint8_t *wells, uint32_t cap);

#ifdef __cplusplus
}
#endif
#endif
