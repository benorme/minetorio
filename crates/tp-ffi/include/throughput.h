/* C ABI of the Throughput core. Layout comments live in src/layout.rs, which is
 * the source of truth; keep the two in step (the header test checks constants). */
#ifndef THROUGHPUT_H
#define THROUGHPUT_H

#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

#define TP_ABI_VERSION 1
#define TP_OK 0
#define TP_E_ARG (-1)
#define TP_E_SMALL (-2)
#define TP_E_NOT_FOUND (-3)
#define TP_E_IO (-4)
#define TP_E_FORMAT (-5)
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
#define TP_EVENT_HEADER 4
#define TP_EV_BUILT 1
#define TP_EV_REMOVED 2
#define TP_EV_CHANGED 3
#define TP_EV_GIVE_ITEMS 4
#define TP_ACTION_HEADER 15
#define TP_AC_BUILD 1
#define TP_AC_MINE 2
#define TP_AC_ROTATE 3
#define TP_AC_SET_RECIPE 4
#define TP_AC_PUT_STACK 5
#define TP_AC_TAKE_STACK 6
#define TP_AC_SET_FILTER 7
#define TP_TABLE_TILES 0
#define TP_TABLE_ITEMS 1
#define TP_TABLE_ENTITIES 2
#define TP_TABLE_SURFACES 3
#define TP_GROUND_SOIL 0
#define TP_GROUND_TURF 1
#define TP_GROUND_SAND 2
#define TP_GROUND_ROCK 3
#define TP_GROUND_PAVED 4
#define TP_GROUND_WATER 5
#define TP_PF_BELT 1
#define TP_PF_ARM 2
#define TP_PF_ANIMATED 4
#define TP_STATS 40

/* Threads: one thread ticks, one thread per view acquires frames, the rest is
 * free-threaded. tp_world_free must not race with any call on the handle. */
uint32_t tp_abi_version(void);
int32_t  tp_world_from_bundle(const uint8_t *path, uint32_t len, void **out);
int32_t  tp_world_load(const uint8_t *path, uint32_t len, void **out);
int32_t  tp_world_save(void *w, const uint8_t *path, uint32_t len);
void     tp_world_free(void *w);

int32_t  tp_tick(void *w);
uint64_t tp_now(void *w);
uint64_t tp_checksum(void *w);
int32_t  tp_action_push(void *w, const uint8_t *buf, uint32_t len);
/* Whole events only; repeat until 0. */
int32_t  tp_events_drain(void *w, uint8_t *buf, uint32_t cap);

/* Centre and radii in 32x32 sim chunks. */
int32_t  tp_view_set(void *w, uint32_t view, uint16_t surface, int32_t cx, int32_t cz,
                     uint16_t near_radius, uint16_t far_radius);
/* The frame stays valid until the next acquire on the same view. */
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
