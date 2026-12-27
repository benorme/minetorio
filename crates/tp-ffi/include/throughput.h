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
 *   Any thread     everything else, at any time, tp_world_save included.
 *   tp_world_free  only once no other call on the handle is running or will be
 *                  made. Every pointer obtained from the handle dies with it.
 *
 * LOCKS (inside the core; the caller holds none)
 *   Write lock     tp_tick, for the whole tick including the frame fill, so a
 *                  reader sees the world between two ticks and never inside
 *                  one. tp_world_save takes it for a moment to hand queued
 *                  actions to the world, then only reads.
 *   Read lock      tp_query_chunk, tp_query_entity, tp_proto_table, tp_stats,
 *                  tp_checksum, and tp_world_save while it serialises. They run
 *                  beside each other and wait for at most the tick in progress;
 *                  a tick waits for the readers already inside.
 *   Own locks      tp_action_push, tp_events_drain and tp_view_set use small
 *                  queues of their own. They do not wait for a tick, except for
 *                  the moment in which it empties or fills those queues.
 *   No lock        tp_now, tp_frame_acquire, tp_abi_version, tp_last_error.
 *
 * POINTERS
 *   Input pointers are read during the call only. Output buffers are written
 *   during the call only. The pointer from tp_frame_acquire stays valid and its
 *   bytes constant until the next tp_frame_acquire on the same view, or
 *   tp_world_free.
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

#define TP_ABI_VERSION 2
#define TP_OK 0
#define TP_E_ARG (-1)
#define TP_E_SMALL (-2)
#define TP_E_NOT_FOUND (-3)
#define TP_E_IO (-4)
#define TP_E_FORMAT (-5)
#define TP_E_POISONED (-6)
#define TP_FRAME_HEADER 24
#define TP_BELT_ITEM 16
#define TP_ARM 24
#define TP_ANIM 8
#define TP_NO_ITEM 65535
#define TP_MAX_VIEWS 4
#define TP_TILE_NONE 65535
#define TP_CHUNK_TILES_BYTES (32 * 32 * 2)
#define TP_ENTITY 18
#define TP_SHAPE_BELT_LEFT 1
#define TP_SHAPE_BELT_RIGHT 2
#define TP_DETAIL_HEAD 56
#define TP_INVENTORY 6
#define TP_SLOT 10
#define TP_INV_SETTINGS 1
#define TP_CLASS_INERT 0
#define TP_CLASS_CHEST 1
#define TP_CLASS_CRAFTER 2
#define TP_STATE_NO_RECIPE 0
#define TP_STATE_WAITING 1
#define TP_STATE_WORKING 2
#define TP_STATE_OUTPUT_FULL 3
#define TP_STATE_NO_FUEL 4
#define TP_ENERGY_VOID 0
#define TP_ENERGY_ELECTRIC 1
#define TP_ENERGY_BURNER 2
#define TP_ENERGY_HEAT 3
#define TP_ENERGY_FLUID 4
#define TP_EV_SURFACE_CREATED 0
#define TP_EV_TILES_CHANGED 1
#define TP_EV_BUILT 2
#define TP_EV_REMOVED 3
#define TP_EV_CHANGED 4
#define TP_EV_GIVE_ITEMS 5
#define TP_EV_REJECTED 6
#define TP_REJECT_NO_ENTITY 1
#define TP_REJECT_NO_SURFACE 2
#define TP_REJECT_BAD_PROTO 3
#define TP_REJECT_BLOCKED 4
#define TP_REJECT_UNSUPPORTED 5
#define TP_REJECT_BAD_RECIPE 6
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
#define TP_ROLE_MAIN 0
#define TP_ROLE_INPUT 1
#define TP_ROLE_OUTPUT 2
#define TP_ROLE_FUEL 3
#define TP_ROLE_MODULES 4
#define TP_ROLE_BURNT 5
#define TP_ANY_SLOT 65535
#define TP_TABLE_TILES 0
#define TP_TABLE_ITEMS 1
#define TP_TABLE_ENTITIES 2
#define TP_TABLE_SURFACES 3
#define TP_TABLE_FLUIDS 4
#define TP_TABLE_RECIPES 5
#define TP_TABLE_QUALITIES 6
#define TP_RECIPE_PART 21
#define TP_GROUND_SOIL 0
#define TP_GROUND_TURF 1
#define TP_GROUND_SAND 2
#define TP_GROUND_ROCK 3
#define TP_GROUND_PAVED 4
#define TP_GROUND_WATER 5
#define TP_PF_BELT 1
#define TP_PF_ARM 2
#define TP_PF_ANIMATED 4
#define TP_IF_FUEL 1
#define TP_IF_MODULE 2
#define TP_RF_ENABLED 1
#define TP_RF_HIDDEN 2
#define TP_STATS 92

uint32_t tp_abi_version(void);
/* UTF-8 text of this thread's last error; its length, 0 if there was none.
 * Text longer than cap is cut at a character. buf = NULL only reports. */
int32_t  tp_last_error(uint8_t *buf, uint32_t cap);

/* An exported bundle, or the built-in demo world for the path "demo". The demo
 * takes options for tests: "demo#stress=N" adds N belt loops, "demo#panic=N"
 * fails on purpose in tick N. */
int32_t  tp_world_from_bundle(const uint8_t *path, uint32_t len, void **out);
/* A file written by tp_world_save or by tp_sim World::save. */
int32_t  tp_world_load(const uint8_t *path, uint32_t len, void **out);
/* Holds queued actions and undrained events too. Replaces the file at once. */
int32_t  tp_world_save(void *w, const uint8_t *path, uint32_t len);
void     tp_world_free(void *w);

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

/* Centre and radii in 32x32 sim chunks. Takes effect with the next tick. The
 * far radius is reserved. */
int32_t  tp_view_set(void *w, uint32_t view, uint16_t surface, int32_t cx, int32_t cz,
                     uint16_t near_radius, uint16_t far_radius);
int32_t  tp_frame_acquire(void *w, uint32_t view, const uint8_t **ptr, uint32_t *len);
/* Queries return the byte count; buf = NULL only reports it. */
int32_t  tp_query_chunk(void *w, uint16_t surface, int32_t cx, int32_t cz, uint8_t *buf, uint32_t cap);
int32_t  tp_query_entity(void *w, uint32_t entity, uint8_t *buf, uint32_t cap);
int32_t  tp_proto_table(void *w, uint32_t kind, uint8_t *buf, uint32_t cap);
int32_t  tp_stats(void *w, uint8_t *buf, uint32_t cap);

#ifdef __cplusplus
}
#endif
#endif
