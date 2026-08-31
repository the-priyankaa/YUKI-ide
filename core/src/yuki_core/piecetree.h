/*
 * piecetree.h — internal balanced piece/chunk tree (rope) for YUKI core.
 *
 * The document is an ordered sequence of content bytes split into bounded
 * chunks. Internally we use a balanced binary "rope": every leaf references
 * a byte buffer (either an mmap window over the original file, or a heap
 * buffer for inserted data). Every internal node caches the total byte
 * count and newline count of its subtree, enabling O(log n) index-to-chunk
 * lookup and O(log n) line<->offset translation.
 *
 * Line model (matches YUKI buffer.py): lines are separated by '\n'. The
 * line count of a document is (newline_count + 1). Line 0 starts at byte 0;
 * line L (>0) starts at the byte immediately after the L-th newline.
 *
 * This file is NOT part of the public C API (see api.h). It is the internal
 * implementation detail of piecetree.c.
 */
#ifndef YUKI_CORE_PIECETREE_H
#define YUKI_CORE_PIECETREE_H

#include <stddef.h>
#include <stdint.h>

/* Bounded chunk target. Leaves are allowed to grow to CHUNK_MAX bytes
 * before being split, and smaller leaves may coalesce with neighbours.
 * Targeting ~64-128KB as decided. */
#define CHUNK_TARGET     (64u * 1024u)   /* 64 KiB */
#define CHUNK_MAX        (128u * 1024u)  /* 128 KiB */

/* Leaf payload kinds. */
enum yk_leaf_kind {
    YK_LEAF_HEAP = 1,   /* owned heap buffer (inserted data) */
    YK_LEAF_MMAP = 2    /* borrowed window over an mmap'd region */
};

/* A leaf stores a contiguous run of document bytes. For YK_LEAF_MMAP it
 * references a slice of an external mapping; for YK_LEAF_HEAP it owns a
 * heap-allocated array of 'cap' bytes, 'len' of which are live. */
typedef struct yk_leaf {
    uint8_t kind;
    uint8_t *base;      /* pointer to first byte of this run */
    size_t   len;       /* number of valid bytes in this run */
    size_t   cap;       /* allocation capacity (heap only) */
    size_t   nl;        /* number of '\n' bytes in this run */
    size_t  *nl_off;    /* owned array of the nl byte-offsets of each '\n'
                           within base (ascending). NULL when nl == 0. Built
                           once at leaf construction so byte<->line lookups
                           are O(log nl) instead of O(leaf-length). */
} yk_leaf;

/* A node is either a leaf or an internal branch node. */
typedef struct yk_node yk_node;

struct yk_node {
    yk_node *left;
    yk_node *right;
    size_t   bytes;     /* total bytes in this subtree */
    size_t   nl;        /* total '\n' count in this subtree */
    int64_t  bal;       /* balance (height(right) - height(left)) for AVL */
    uint8_t  is_leaf;
    yk_leaf  leaf;      /* meaningful only when is_leaf */
};

/* The document = rope root + cached totals. */
typedef struct {
    yk_node *root;
    size_t   bytes;
    size_t   nl;
} yk_piece_tree;

/* --- internal helpers (implemented in piecetree.c) ------------------ */
void pt_init(yk_piece_tree *t);
void pt_free(yk_piece_tree *t);

size_t pt_bytes(const yk_piece_tree *t);
size_t pt_newlines(const yk_piece_tree *t);
unsigned long pt_height(const yk_piece_tree *t);

/* Replace the whole tree content with a single borrowed slice leaf
 * referencing base[len] (no copy). The caller owns the buffer. */
void pt_load_slice(yk_piece_tree *t, const uint8_t *base, size_t len);

/* Replace the whole tree content with heap-owned bytes (copied). */
void pt_load_heap(yk_piece_tree *t, const uint8_t *data, size_t len);

/* Insert 'len' bytes at byte offset 'pos'. */
void pt_insert(yk_piece_tree *t, size_t pos, const uint8_t *data, size_t len);

/* Delete 'len' bytes at byte offset 'pos'. */
void pt_delete(yk_piece_tree *t, size_t pos, size_t len);

/* Copy 'len' bytes at 'pos' into out. Returns bytes copied. */
size_t pt_copy(yk_piece_tree *t, size_t pos, size_t len, uint8_t *out);

/* Byte offset of the start of 0-based 'line'. */
size_t pt_line_offset(yk_piece_tree *t, size_t line);

/* 0-based line containing byte 'pos'. */
size_t pt_byte_to_line(yk_piece_tree *t, size_t pos);

/* Get the full text of a line (without trailing '\n') into out (cap bytes).
 * Returns required length (bytes excluding terminator) or -1 overflow. */
long pt_get_line(yk_piece_tree *t, size_t line, uint8_t *out, size_t cap);

/* Walk leaves in order, invoking cb once per run. */
typedef void (*yk_leaf_cb)(const yk_leaf *leaf, void *ud);
void pt_foreach(yk_piece_tree *t, yk_leaf_cb cb, void *ud);

#endif /* YUKI_CORE_PIECETREE_H */
