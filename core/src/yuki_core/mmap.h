/*
 * mmap.h — read-only memory-map region registry for the YUKI core.
 *
 * The original file is memory-mapped read-only and its bytes become borrowed
 * leaf slices in the piece tree (no copy). Multiple regions can exist so a
 * document can later be backed by several bounded windows (Phase 2). For the
 * Phase 1 migration we map the whole file in one region, which is lazy: a
 * very large file is not copied into RAM just to open it.
 *
 * Region lifetime is owned by the owning yk_doc and released on destroy.
 */
#ifndef YUKI_CORE_MMAP_H
#define YUKI_CORE_MMAP_H

#include <stddef.h>
#include <stdint.h>

struct yk_mmap_region {
    void   *base;      /* mapping base address */
    size_t  len;       /* mapped length in bytes */
    int     fd;        /* open descriptor (closed after mapping) */
    struct yk_mmap_region *next;
};

/* Map 'path' read-only. On success returns a new region and sets base/len
 * (both optional out-params) to the usable byte range. Returns NULL and
 * sets errno on failure. */
struct yk_mmap_region *yk_map_file(const char *path, const uint8_t **base, size_t *len);

/* Unmap and free a region. */
void yk_unmap_region(struct yk_mmap_region *reg);

/* Drop the region's mapped pages back to the page cache (best-effort, see
 * mmap.c). Safe only on the pristine, unchanged mapping. */
void yk_madvise_drop(struct yk_mmap_region *reg);

#endif /* YUKI_CORE_MMAP_H */
