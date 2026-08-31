/*
 * mmap.c — read-only memory-map region registry.
 */
#include "mmap.h"

#include <errno.h>
#include <fcntl.h>
#include <stdlib.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <unistd.h>

struct yk_mmap_region *yk_map_file(const char *path, const uint8_t **base, size_t *len) {
    int fd = open(path, O_RDONLY);
    if (fd < 0)
        return NULL;

    struct stat st;
    if (fstat(fd, &st) != 0) {
        close(fd);
        return NULL;
    }

    off_t size = st.st_size;
    void *addr = NULL;
    if (size > 0) {
        addr = mmap(NULL, (size_t)size, PROT_READ, MAP_PRIVATE, fd, 0);
        if (addr == MAP_FAILED) {
            close(fd);
            return NULL;
        }
    }

    struct yk_mmap_region *reg = (struct yk_mmap_region *)calloc(1, sizeof(*reg));
    if (!reg) {
        if (size > 0)
            munmap(addr, (size_t)size);
        close(fd);
        return NULL;
    }

    reg->base = addr;
    reg->len = (size_t)size;
    reg->fd = fd;
    reg->next = NULL;

    if (base)
        *base = (const uint8_t *)addr;
    if (len)
        *len = (size_t)size;
    return reg;
}

/* Drop the region's pages back to the page cache after a one-time whole-file
 * scan (e.g. the newline count during load). The pages stay valid and lazily
 * re-fault on next access; this only avoids holding an entire large file
 * resident up front. No-op on platforms without madvise or for empty regions.
 * Errors are ignored: the hint is best-effort and the mapping stays correct
 * either way (pages re-sync from the unchanged file). */
void yk_madvise_drop(struct yk_mmap_region *reg) {
    if (!reg || !reg->base || reg->len == 0)
        return;
#if defined(__unix__) || defined(__APPLE__)
    madvise(reg->base, reg->len, MADV_DONTNEED);
#else
    (void)0;
#endif
}

void yk_unmap_region(struct yk_mmap_region *reg) {
    if (!reg)
        return;
    if (reg->len > 0 && reg->base)
        munmap(reg->base, reg->len);
    if (reg->fd >= 0)
        close(reg->fd);
    free(reg);
}
