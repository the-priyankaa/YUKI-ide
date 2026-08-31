/*
 * core.c — implementation of the stable public YUKI core API (api.h).
 *
 * The yk_doc owns a piece tree (see piecetree.{h,c}) plus the set of mmap
 * regions that back any borrowed (original-file) leaves. Inserts and edits
 * are stored as owned heap leaves spliced into the tree; the original file
 * is never copied.
 */
#include "api.h"
#include "piecetree.h"
#include "mmap.h"
#include "undo.h"

#include <errno.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

/* Search is chunk-based and incremental: we read the document in bounded
 * windows (never via a whole-document transfer) and search each window.
 * SEARCH_PROBE is the small first-window size: a match near the start /
 * under the cursor is found without copying a full SEARCH_WINDOW up front. */
#define SEARCH_WINDOW (256u * 1024u)
#define SEARCH_PROBE  (8u * 1024u)

static unsigned tolower_ascii(unsigned c);
static int mem_match_casefold(const void *a, const void *b, size_t n, int casefold);


struct yk_doc {
    yk_piece_tree tree;
    struct yk_mmap_region *regions; /* borrowed-slice backing regions */
    yk_undo_state *undo;            /* delta-based undo/redo history */
};

/* Release every file mapping owned by the current document before replacing
 * its tree contents.  A document can be reloaded in-place (mmap -> mmap or
 * mmap -> heap), so tying cleanup only to yk_destroy() would retain the old
 * mappings for the lifetime of the document. */
static void yk_release_regions(yk_doc *doc) {
    if (!doc)
        return;
    struct yk_mmap_region *r = doc->regions;
    doc->regions = NULL;
    while (r) {
        struct yk_mmap_region *next = r->next;
        yk_unmap_region(r);
        r = next;
    }
}

/* ------------------------------------------------------------------ *
 * Lifecycle
 * ------------------------------------------------------------------ */
yk_doc *yk_create(void) {
    yk_doc *d = (yk_doc *)calloc(1, sizeof(yk_doc));
    if (d)
        pt_init(&d->tree);
    return d;
}

void yk_destroy(yk_doc *doc) {
    if (!doc)
        return;
    pt_free(&doc->tree);
    yk_release_regions(doc);
    undo_free(doc->undo);
    free(doc);
}

/* ------------------------------------------------------------------ *
 * Loading
 * ------------------------------------------------------------------ */
int yk_load_mmap(yk_doc *doc, const char *path) {
    if (!doc || !path) {
        errno = EINVAL;
        return -1;
    }
    /* Replacing an existing document must release its old borrowed bytes
     * before the new tree is retained. */
    yk_release_regions(doc);

    const uint8_t *base = NULL;
    size_t len = 0;
    struct yk_mmap_region *reg = yk_map_file(path, &base, &len);
    if (!reg)
        return -1;
    pt_load_slice(&doc->tree, base, len);
    /* The whole-file newline scan just touched every page; drop them back to
     * the page cache so a large file is not held resident after load. Safe
     * here: the tree is a pristine single borrowed leaf (no heap/undo state). */
    yk_madvise_drop(reg);
    reg->next = doc->regions;
    doc->regions = reg;
    undo_free(doc->undo);
    doc->undo = NULL;
    return 0;
}

int yk_load_text(yk_doc *doc, const char *data, size_t len) {
    if (!doc) {
        errno = EINVAL;
        return -1;
    }
    /* Heap reload invalidates every borrowed mmap leaf from the old tree. */
    yk_release_regions(doc);
    pt_load_heap(&doc->tree, (const uint8_t *)data, len);
    undo_free(doc->undo);
    doc->undo = NULL;
    return 0;
}

/* ------------------------------------------------------------------ *
 * Metadata
 * ------------------------------------------------------------------ */
size_t yk_length(yk_doc *doc) { return doc ? pt_bytes(&doc->tree) : 0; }

size_t yk_line_count(yk_doc *doc) {
    return doc ? pt_newlines(&doc->tree) + 1 : 1;
}

size_t yk_line_offset(yk_doc *doc, size_t line) {
    if (!doc)
        return 0;
    return pt_line_offset(&doc->tree, line);
}

size_t yk_byte_to_line(yk_doc *doc, size_t pos) {
    if (!doc)
        return 0;
    return pt_byte_to_line(&doc->tree, pos);
}

/* ------------------------------------------------------------------ *
 * Editing
 * ------------------------------------------------------------------ */
int yk_insert(yk_doc *doc, size_t pos, const char *data, size_t len) {
    if (!doc) {
        errno = EINVAL;
        return -1;
    }
    if (!doc->undo)
        doc->undo = undo_create();
    undo_record_insert(doc->undo, pos, (const uint8_t *)data, len);
    pt_insert(&doc->tree, pos, (const uint8_t *)data, len);
    return 0;
}

int yk_delete(yk_doc *doc, size_t pos, size_t len) {
    if (!doc) {
        errno = EINVAL;
        return -1;
    }
    if (!doc->undo)
        doc->undo = undo_create();
    /* Capture the bytes being removed so undo can restore them. */
    size_t avail = pt_bytes(&doc->tree) - (pos < pt_bytes(&doc->tree) ? pos : pt_bytes(&doc->tree));
    if (len > avail)
        len = avail;
    if (len) {
        uint8_t *saved = (uint8_t *)malloc(len);
        if (saved) {
            pt_copy(&doc->tree, pos, len, saved);
            undo_record_delete(doc->undo, pos, saved, len);
            free(saved);
        }
    }
    pt_delete(&doc->tree, pos, len);
    return 0;
}

/* ------------------------------------------------------------------ *
 * Reading
 * ------------------------------------------------------------------ */
int yk_get_line(yk_doc *doc, size_t line, char *out, size_t cap, size_t *out_len) {
    if (!doc) {
        errno = EINVAL;
        return -1;
    }
    long n = pt_get_line(&doc->tree, line, (uint8_t *)out, cap);
    if (n < 0) {
        if (pt_newlines(&doc->tree) + 1 <= line && out_len)
            *out_len = 0;
        return -1;
    }
    if (out_len)
        *out_len = (size_t)n;
    return 0;
}

int yk_get_range(yk_doc *doc, size_t pos, size_t len, char *out, size_t cap, size_t *out_len) {
    if (!doc) {
        errno = EINVAL;
        return -1;
    }
    size_t got = pt_copy(&doc->tree, pos, len, (uint8_t *)out);
    if (got > cap)
        got = cap;
    if (out_len)
        *out_len = got;
    return 0;
}

/* ------------------------------------------------------------------ *
 * Search (streaming, chunk based)
 * ------------------------------------------------------------------ */
int yk_find(yk_doc *doc, const char *needle, size_t needle_len,
            size_t start, size_t end, int casefold, yk_match *out) {
    if (!doc || !needle || needle_len == 0 || !out) {
        errno = EINVAL;
        return -1;
    }
    size_t total = yk_length(doc);
    if (end == (size_t)-1)
        end = total;
    if (start >= end || start >= total)
        return 0;
    if (end > total)
        end = total;

    uint8_t *win = (uint8_t *)malloc(SEARCH_WINDOW + needle_len + 1);
    if (!win)
        return -1;
    out->pos = 0;
    out->len = 0;

    size_t base = start;              /* doc offset of win[0] */
    size_t carry = 0;
    size_t pos = start;
    int result = 0;
    int first = 1;

    while (pos < end) {
        /* Probe with a small window on the first iteration so a match near
         * the start/under the cursor returns without paying the cost of
         * copying a full SEARCH_WINDOW up front. Subsequent windows use the
         * full size until the end of the range is reached. */
        size_t want = SEARCH_WINDOW;
        if (first) {
            want = SEARCH_PROBE;
            first = 0;
        }
        /* cap this window to the search bound so no match is reported
         * at/after end. */
        if (pos + want > end)
            want = end - pos;
        size_t got = pt_copy(&doc->tree, pos, want, win + carry);
        size_t span = carry + got;
        for (size_t i = 0; i + needle_len <= span; i++) {
            size_t abs = base + i;
            if (abs + needle_len <= end &&
                mem_match_casefold(win + i, needle, needle_len, casefold)) {
                out->pos = abs;
                out->len = needle_len;
                result = 1;
                goto done;
            }
        }
        if (got < want)
            break; /* reached end */
        /* advance: the next window begins at (pos + got). Carry the last
         * (needle_len - 1) bytes so cross-boundary matches are found. */
        size_t keep = (needle_len - 1 < span) ? needle_len - 1 : span;
        if (keep) {
            memmove(win, win + span - keep, keep);
            base = base + span - keep;
            carry = keep;
        } else {
            base += span;
            carry = 0;
        }
        pos += got;
        if (pos >= end)
            break;
    }
done:
    free(win);
    return result;
}

static int mem_match_casefold(const void *a, const void *b, size_t n, int casefold) {
    const uint8_t *pa = (const uint8_t *)a;
    const uint8_t *pb = (const uint8_t *)b;
    if (!casefold)
        return memcmp(a, b, n) == 0;
    for (size_t i = 0; i < n; i++) {
        unsigned ca = tolower_ascii(pa[i]);
        unsigned cb = tolower_ascii(pb[i]);
        if (ca != cb)
            return 0;
    }
    return 1;
}

static unsigned tolower_ascii(unsigned c) {
    return (c >= 'A' && c <= 'Z') ? (c - 'A' + 'a') : c;
}

/* ------------------------------------------------------------------ *
 * Saving (streaming tree walk)
 * ------------------------------------------------------------------ */
struct save_ctx { FILE *f; int err; };

static void save_cb(const yk_leaf *leaf, void *ud) {
    struct save_ctx *ctx = (struct save_ctx *)ud;
    if (ctx->err)
        return;
    if (leaf->len) {
        if (fwrite(leaf->base, 1, leaf->len, ctx->f) != leaf->len)
            ctx->err = -1;
    }
}

int yk_save(yk_doc *doc, const char *path) {
    if (!doc || !path) {
        errno = EINVAL;
        return -1;
    }
    FILE *f = fopen(path, "wb");
    if (!f)
        return -1;
    struct save_ctx ctx = {f, 0};
    pt_foreach(&doc->tree, save_cb, &ctx);
    if (fflush(f) != 0)
        ctx.err = -1;
    if (fclose(f) != 0)
        ctx.err = -1;
    return ctx.err;
}

/* ------------------------------------------------------------------ *
 * Undo / redo (delta based)
 * ------------------------------------------------------------------ */
int yk_undo(yk_doc *doc) {
    if (!doc || !doc->undo)
        return 0;
    return undo_pop_undo(doc->undo, &doc->tree);
}

int yk_redo(yk_doc *doc) {
    if (!doc || !doc->undo)
        return 0;
    return undo_pop_redo(doc->undo, &doc->tree);
}

int yk_set_undo_limit(yk_doc *doc, size_t max_records, size_t max_payload) {
    if (!doc)
        return -1;
    if (!doc->undo)
        doc->undo = undo_create();
    undo_set_limits(doc->undo, max_records, max_payload);
    return 0;
}