/*
 * piecetree.c — implementation of the balanced piece/chunk rope.
 *
 * The document is a balanced binary "rope". Data lives only in leaves;
 * internal nodes carry no payload, only (bytes, nl) aggregates and balanced
 * children. A leaf is either a heap buffer (inserted data) or a borrowed
 * slice over an mmap'd region (original file, zero copy).
 *
 * Operations:
 *   - insert(pos,data): split at pos, splice a new heap leaf, join.
 *   - delete(pos,len):  split twice, discard the middle, join.
 *   - byte<->line:      descend using cached newline counts.
 *   - copy / line get:  walk only the relevant leaves.
 *
 * Rebalancing uses classic rope split/join so tree height stays O(log n).
 */
#include "piecetree.h"

#include <stdlib.h>
#include <string.h>

/* ------------------------------------------------------------------ *
 * Small helpers
 * ------------------------------------------------------------------ */
/* Build the per-leaf newline-offset index: ascending byte offsets (within
 * base) of each '\n'. Single pass over p[0..len): counts newlines into *nl
 * and fills the returned offset array in the same scan (growable buffer, so
 * exactly one logical pass per leaf). Returns NULL when *nl == 0. */
static size_t *build_nl_off(const uint8_t *p, size_t len, size_t *nl) {
    size_t cap = 256;
    size_t *o = (size_t *)malloc(cap * sizeof(size_t));
    size_t j = 0;
    for (size_t i = 0; i < len; i++) {
        if (p[i] != '\n')
            continue;
        if (j == cap) {
            cap *= 2;
            size_t *n = (size_t *)realloc(o, cap * sizeof(size_t));
            if (!n) {
                free(o);
                return NULL;
            }
            o = n;
        }
        o[j++] = i;
    }
    *nl = j;
    if (j == 0) {
        free(o);
        return NULL;
    }
    return o;
}

/* Number of newline offsets strictly below 'end' (lower-bound of end over
 * the ascending nl_off array). Safe when nl_off == NULL (nl == 0). */
static size_t nl_off_count_below(const yk_leaf *L, size_t end) {
    size_t *o = L->nl_off;
    size_t n = L->nl;
    size_t lo = 0, hi = n;
    while (lo < hi) {
        size_t mid = lo + (hi - lo) / 2;
        if (o[mid] < end)
            lo = mid + 1;
        else
            hi = mid;
    }
    return lo;
}

static int node_height(const yk_node *n) {
    if (!n)
        return 0;
    int l = node_height(n->left);
    int r = node_height(n->right);
    return (l > r ? l : r) + 1;
}

static void pull(yk_node *n) {
    if (n->is_leaf) {
        n->bytes = n->leaf.len;
        n->nl = n->leaf.nl;
        n->bal = 0;
        return;
    }
    n->bytes = (n->left ? n->left->bytes : 0) + (n->right ? n->right->bytes : 0);
    n->nl = (n->left ? n->left->nl : 0) + (n->right ? n->right->nl : 0);
    n->bal = node_height(n->right) - node_height(n->left);
}

static yk_node *leaf_heap(const uint8_t *data, size_t len, size_t cap) {
    yk_node *n = (yk_node *)calloc(1, sizeof(yk_node));
    n->is_leaf = 1;
    n->leaf.kind = YK_LEAF_HEAP;
    n->leaf.cap = cap;
    n->leaf.len = len;
    n->leaf.base = (uint8_t *)malloc(cap ? cap : 1);
    if (data && len)
        memcpy(n->leaf.base, data, len);
    n->leaf.nl_off = build_nl_off(n->leaf.base, len, &n->leaf.nl);
    pull(n);
    return n;
}

static yk_node *leaf_slice(const uint8_t *base, size_t len) {
    yk_node *n = (yk_node *)calloc(1, sizeof(yk_node));
    n->is_leaf = 1;
    n->leaf.kind = YK_LEAF_MMAP;
    n->leaf.base = (uint8_t *)(uintptr_t)base;
    n->leaf.len = len;
    n->leaf.cap = 0;
    n->leaf.nl_off = build_nl_off(base, len, &n->leaf.nl);
    pull(n);
    return n;
}

/* Build a leaf from precomputed parts (no byte scan). The caller owns
 * 'base' for YK_LEAF_HEAP (a freshly copied buffer) or borrows it for
 * YK_LEAF_MMAP, and owns *nl_off (allocated by the caller). */
static yk_node *leaf_from_parts(uint8_t kind, uint8_t *base, size_t len,
                                size_t cap, size_t nl, size_t *nl_off) {
    yk_node *n = (yk_node *)calloc(1, sizeof(yk_node));
    n->is_leaf = 1;
    n->leaf.kind = kind;
    n->leaf.base = base;
    n->leaf.len = len;
    n->leaf.cap = cap;
    n->leaf.nl = nl;
    n->leaf.nl_off = nl_off;
    pull(n);
    return n;
}

/* Partition a leaf's newline-offset index at byte offset 'pos' (0 <= pos <=
 * len). Sets left/right owned arrays and counts: entries < pos stay in the
 * left (unshifted); entries >= pos go to the right shifted by -pos. No scan
 * of the bytes. Returns 0 on success, -1 on alloc failure (nothing freed). */
static int split_nl_off(const yk_leaf *L, size_t pos,
                        size_t **left_off, size_t *left_nl,
                        size_t **right_off, size_t *right_nl) {
    size_t k = nl_off_count_below(L, pos);
    size_t rn = L->nl - k;
    *left_nl = k;
    *right_nl = rn;
    size_t *lo = NULL, *ro = NULL;
    if (k) {
        lo = (size_t *)malloc((k ? k : 1) * sizeof(size_t));
        if (!lo)
            return -1;
    }
    if (rn) {
        ro = (size_t *)malloc(rn * sizeof(size_t));
        if (!ro) {
            free(lo);
            return -1;
        }
    }
    size_t li = 0, ri = 0;
    for (size_t i = 0; i < L->nl; i++) {
        size_t off = L->nl_off[i];
        if (off < pos)
            lo[li++] = off;
        else
            ro[ri++] = off - pos;
    }
    *left_off = lo;
    *right_off = ro;
    return 0;
}

static yk_node *make_internal(yk_node *l, yk_node *r) {
    yk_node *n = (yk_node *)calloc(1, sizeof(yk_node));
    n->left = l;
    n->right = r;
    pull(n);
    return n;
}

static void free_subtree(yk_node *n) {
    if (!n)
        return;
    if (n->is_leaf) {
        if (n->leaf.kind == YK_LEAF_HEAP)
            free(n->leaf.base);
        free(n->leaf.nl_off);
        free(n);
        return;
    }
    free_subtree(n->left);
    free_subtree(n->right);
    free(n);
}

/* ------------------------------------------------------------------ *
 * Concatenate / rebalance / split
 * ------------------------------------------------------------------ */
static yk_node *rot_right(yk_node *n) {
    yk_node *l = n->left;
    n->left = l->right;
    l->right = n;
    pull(n);
    pull(l);
    return l;
}

static yk_node *rot_left(yk_node *n) {
    yk_node *r = n->right;
    n->right = r->left;
    r->left = n;
    pull(n);
    pull(r);
    return r;
}

static yk_node *rebalance(yk_node *n) {
    if (!n || n->is_leaf)
        return n;
    pull(n);
    if (n->bal > 1) {
        pull(n->right);
        if (node_height(n->right->left) > node_height(n->right->right))
            n->right = rot_right(n->right);
        return rot_left(n);
    }
    if (n->bal < -1) {
        pull(n->left);
        if (node_height(n->left->right) > node_height(n->left->left))
            n->left = rot_left(n->left);
        return rot_right(n);
    }
    return n;
}

static yk_node *concat(yk_node *a, yk_node *b) {
    if (!a)
        return b;
    if (!b)
        return a;
    if (node_height(a) > node_height(b) + 1) {
        a->right = concat(a->right, b);
        return rebalance(a);
    }
    if (node_height(b) > node_height(a) + 1) {
        b->left = concat(a, b->left);
        return rebalance(b);
    }
    return rebalance(make_internal(a, b));
}

static void split(yk_node *n, size_t pos, yk_node **a, yk_node **b) {
    if (!n) {
        *a = NULL;
        *b = NULL;
        return;
    }
    if (n->is_leaf) {
        if (pos <= 0) {
            *a = NULL;
            *b = n;
        } else if (pos >= n->leaf.len) {
            *a = n;
            *b = NULL;
        } else {
            yk_node *l, *r;
            yk_leaf *L = &n->leaf;
            size_t ll, rl;
            size_t *lo = NULL, *ro = NULL;
            if (split_nl_off(L, pos, &lo, &ll, &ro, &rl) != 0) {
                /* OOM: keep the node unsplit rather than lose data. */
                *a = n;
                *b = NULL;
                return;
            }
            if (L->kind == YK_LEAF_MMAP) {
                l = leaf_from_parts(YK_LEAF_MMAP, L->base, pos, 0, ll, lo);
                r = leaf_from_parts(YK_LEAF_MMAP, L->base + pos, L->len - pos, 0, rl, ro);
            } else {
                uint8_t *lb = (uint8_t *)malloc(pos ? pos : 1);
                uint8_t *rb = (uint8_t *)malloc((L->len - pos) ? (L->len - pos) : 1);
                if (pos) memcpy(lb, L->base, pos);
                if (L->len - pos) memcpy(rb, L->base + pos, L->len - pos);
                l = leaf_from_parts(YK_LEAF_HEAP, lb, pos, pos, ll, lo);
                r = leaf_from_parts(YK_LEAF_HEAP, rb, L->len - pos, L->len - pos, rl, ro);
                /* The two new heap leaves own copies of the bytes; free the
                 * original heap buffer and its newline index. (mmap leaves
                 * borrow base and have nothing to free here.) */
                free(L->base);
            }
            free(L->nl_off);
            free(n);
            *a = l;
            *b = r;
        }
        return;
    }
    size_t lb = n->left->bytes;
    if (pos < lb) {
        yk_node *al, *bl;
        split(n->left, pos, &al, &bl);
        yk_node *br = n->right;
        free(n);
        *a = al;
        *b = concat(bl, br);
    } else if (pos > lb) {
        yk_node *ar, *br;
        split(n->right, pos - lb, &ar, &br);
        yk_node *al = n->left;
        free(n);
        *a = concat(al, ar);
        *b = br;
    } else {
        yk_node *l = n->left;
        yk_node *r = n->right;
        free(n);
        *a = l;
        *b = r;
    }
}

/* ------------------------------------------------------------------ *
 * Public tree lifecycle
 * ------------------------------------------------------------------ */
void pt_init(yk_piece_tree *t) {
    t->root = NULL;
    t->bytes = 0;
    t->nl = 0;
}

void pt_free(yk_piece_tree *t) {
    free_subtree(t->root);
    t->root = NULL;
    t->bytes = 0;
    t->nl = 0;
}

size_t pt_bytes(const yk_piece_tree *t) { return t->bytes; }
size_t pt_newlines(const yk_piece_tree *t) { return t->nl; }
unsigned long pt_height(const yk_piece_tree *t) { return (unsigned long)node_height(t->root); }

static void ptreenl_sync(yk_piece_tree *t);

void pt_load_slice(yk_piece_tree *t, const uint8_t *base, size_t len) {
    free_subtree(t->root);
    t->root = leaf_slice(base, len);
    ptreenl_sync(t);
}

void pt_load_heap(yk_piece_tree *t, const uint8_t *data, size_t len) {
    free_subtree(t->root);
    /* Copy in bounded chunks so no single leaf exceeds CHUNK_MAX. */
    yk_node *head = NULL;
    size_t off = 0;
    while (off < len) {
        size_t take = len - off;
        if (take > CHUNK_MAX)
            take = CHUNK_MAX;
        yk_node *leaf = leaf_heap(data + off, take, take);
        head = concat(head, leaf);
        off += take;
    }
    t->root = head;
    ptreenl_sync(t);
}

static void ptreenl_sync(yk_piece_tree *t) {
    t->bytes = t->root ? t->root->bytes : 0;
    t->nl = t->root ? t->root->nl : 0;
}

/* ------------------------------------------------------------------ *
 * Editing
 * ------------------------------------------------------------------ */
void pt_insert(yk_piece_tree *t, size_t pos, const uint8_t *data, size_t len) {
    if (len == 0)
        return;
    if (pos > t->bytes)
        pos = t->bytes;
    yk_node *leaf = leaf_heap(data, len, len);
    if (!t->root) {
        t->root = leaf;
    } else {
        yk_node *a, *b;
        split(t->root, pos, &a, &b);
        t->root = concat(concat(a, leaf), b);
    }
    ptreenl_sync(t);
}

void pt_delete(yk_piece_tree *t, size_t pos, size_t len) {
    if (len == 0 || !t->root)
        return;
    if (pos > t->bytes)
        pos = t->bytes;
    if (pos + len > t->bytes)
        len = t->bytes - pos;
    if (len == 0)
        return;
    yk_node *a, *m;
    split(t->root, pos, &a, &m);
    yk_node *mid, *b;
    split(m, len, &mid, &b);
    free_subtree(mid);
    t->root = concat(a, b);
    ptreenl_sync(t);
}

/* Forward declarations for helpers used by the reading section. */
static int subtree_contains(yk_node *root, yk_node *n);

/* ------------------------------------------------------------------ *
 * Reading
 * ------------------------------------------------------------------ */
static size_t copy_from(yk_node *n, size_t pos, size_t len, uint8_t *out) {
    if (!n || len == 0)
        return 0;
    if (n->is_leaf) {
        if (pos >= n->leaf.len)
            return 0;
        size_t avail = n->leaf.len - pos;
        size_t take = avail < len ? avail : len;
        memcpy(out, n->leaf.base + pos, take);
        return take;
    }
    size_t lb = n->left->bytes;
    size_t done = 0;
    if (pos < lb) {
        done = copy_from(n->left, pos, len, out);
        if (done < len)
            done += copy_from(n->right, 0, len - done, out + done);
    } else {
        done = copy_from(n->right, pos - lb, len, out);
    }
    return done;
}

size_t pt_copy(yk_piece_tree *t, size_t pos, size_t len, uint8_t *out) {
    if (!t->root || len == 0 || pos >= t->bytes)
        return 0;
    size_t avail = t->bytes - pos;
    if (len > avail)
        len = avail;
    return copy_from(t->root, pos, len, out);
}

/* Find the leaf containing byte offset 'off'; sets *base to the document
 * byte offset where that leaf begins. O(log n). */
static yk_node *pt_find_leaf(yk_piece_tree *t, size_t off, size_t *base) {
    yk_node *n = t->root;
    size_t acc = 0;
    while (n) {
        if (n->is_leaf) {
            *base = acc;
            return n;
        }
        size_t lb = n->left->bytes;
        if (off < lb) {
            n = n->left;
        } else {
            acc += lb;
            off -= lb;
            n = n->right;
        }
    }
    return NULL;
}

/* In-order successor helper. Given leaf 'cur', sets *out to the next leaf in
 * document order (NULL at end). Builds the root->cur path recording for each
 * ancestor whether we descended into its left subtree. O(height + subtree).
 */
static int leaf_after(yk_piece_tree *t, yk_node *cur, yk_node **out, void *unused) {
    (void)unused;
    /* Path stack */
    yk_node *path[128];
    int from_left[128];
    int depth = 0;
    yk_node *x = t->root;
    while (x && x != cur) {
        path[depth] = x;
        size_t lb = x->left ? x->left->bytes : 0;
        (void)lb;
        if (subtree_contains(x->left, cur)) {
            from_left[depth] = 1;
            x = x->left;
        } else {
            from_left[depth] = 0;
            x = x->right;
        }
        depth++;
        if (depth >= 128)
            return -1;
    }
    /* cur == x now. Successor: if cur has a right subtree, leftmost leaf of
     * it; else climb to the nearest ancestor where we came from the left. */
    if (cur->right) {
        yk_node *r = cur->right;
        while (!r->is_leaf)
            r = r->left;
        *out = r;
        return 0;
    }
    /* climb */
    while (depth > 0) {
        depth--;
        yk_node *a = path[depth];
        if (from_left[depth]) {
            /* cur is in a's left subtree; the successor is the leftmost leaf
             * of a's right subtree (if any). */
            if (a->right && !a->is_leaf) {
                yk_node *r = a->right;
                while (!r->is_leaf)
                    r = r->left;
                *out = r;
                return 0;
            }
            /* if a is a leaf (can't be, a is internal here) continue climb */
        }
    }
    *out = NULL; /* end of document */
    return 0;
}

static int subtree_contains(yk_node *root, yk_node *n) {
    if (!root)
        return 0;
    if (root == n)
        return 1;
    return subtree_contains(root->left, n) || subtree_contains(root->right, n);
}

static long pt_get_line_impl(yk_piece_tree *t, size_t line, uint8_t *out, size_t cap);

/* Byte offset of the start of 0-based 'line'. */
size_t pt_line_offset(yk_piece_tree *t, size_t line) {
    size_t total = t->nl + 1;
    if (line >= total)
        line = total - 1;
    size_t need = line;
    if (need == 0)
        return 0;
    yk_node *n = t->root;
    size_t acc = 0;
    while (n) {
        if (n->is_leaf) {
            if (need == 0)
                return acc;
            if (need > n->leaf.nl)
                return acc + n->leaf.len;
            /* Binary-search the leaf's newline offsets (O(log nl)). */
            return acc + n->leaf.nl_off[need - 1] + 1;
        }
        size_t left_nl = n->left->nl;
        size_t left_bytes = n->left->bytes;
        if (left_nl >= need) {
            n = n->left;
        } else {
            need -= left_nl;
            acc += left_bytes;
            if (n->right && n->right->nl >= need) {
                n = n->right;
            } else {
                return acc;
            }
        }
    }
    return acc;
}

/* 0-based line containing byte 'pos'. */
size_t pt_byte_to_line(yk_piece_tree *t, size_t pos) {
    if (!t->root)
        return 0;
    if (pos > t->bytes)
        pos = t->bytes;
    size_t acc_nl = 0;
    yk_node *n = t->root;
    while (n) {
        size_t lb = n->left ? n->left->bytes : 0;
        if (n->is_leaf) {
            size_t end = pos < n->leaf.len ? pos : n->leaf.len;
            return acc_nl + nl_off_count_below(&n->leaf, end);
        }
        if (pos < lb) {
            n = n->left;
        } else if (pos > lb) {
            acc_nl += n->left->nl;
            pos -= lb;
            n = n->right;
        } else {
            return acc_nl + n->left->nl;
        }
    }
    return acc_nl;
}

/* Full text of a line (no trailing '\n') into out (NUL-terminated).
 * Returns the number of bytes, or -1 if it would not fit in cap. */
static long pt_get_line_impl(yk_piece_tree *t, size_t line, uint8_t *out, size_t cap) {
    if (!t->root) {
        /* empty document: exactly one empty line */
        if (line != 0)
            return -1;
        if (out && cap >= 1)
            out[0] = 0;
        return 0;
    }
    size_t total = t->nl + 1;
    if (line >= total)
        return -1;
    size_t start = pt_line_offset(t, line);
    size_t base = 0;
    yk_node *ln = pt_find_leaf(t, start, &base);
    if (!ln)
        return -1;
    size_t local = start - base;
    size_t end = start;
    int found = 0;
    /* First newline at/after 'local' within the starting leaf, via nl_off
     * lower-bound (O(log nl)). Its offset (relative to leaf base) terminates
     * the line. */
    {
        size_t cnt = nl_off_count_below(&ln->leaf, local);
        if (cnt < ln->leaf.nl) {
            end = base + ln->leaf.nl_off[cnt];
            found = 1;
        }
    }
    if (!found) {
        /* walk subsequent leaves in order */
        yk_node *next = NULL;
        size_t cur_off = base + ln->leaf.len;
        while (leaf_after(t, ln, &next, NULL) == 0 && next) {
            if (next->leaf.nl > 0) {
                end = cur_off + next->leaf.nl_off[0];
                found = 1;
                break;
            }
            cur_off += next->leaf.len;
            ln = next;
        }
    }
    if (!found)
        end = t->bytes;
    long len = (long)(end - start);
    if (cap < (size_t)len + 1)
        return -1;
    if (out) {
        pt_copy(t, start, (size_t)len, out);
        out[len] = 0;
    }
    return len;
}

long pt_get_line(yk_piece_tree *t, size_t line, uint8_t *out, size_t cap) {
    return pt_get_line_impl(t, line, out, cap);
}

/* ------------------------------------------------------------------ *
 * Whole-document walk (used by foreach / save)
 * ------------------------------------------------------------------ */
static void walk_leaves(yk_node *n, yk_leaf_cb cb, void *ud) {
    if (!n)
        return;
    if (n->is_leaf) {
        cb(&n->leaf, ud);
        return;
    }
    walk_leaves(n->left, cb, ud);
    walk_leaves(n->right, cb, ud);
}

void pt_foreach(yk_piece_tree *t, yk_leaf_cb cb, void *ud) {
    if (t->root)
        walk_leaves(t->root, cb, ud);
}
