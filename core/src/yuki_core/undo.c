/*
 * undo.c — delta-based undo/redo implementation (see undo.h).
 *
 * A record captures an edit as (kind, pos, data, len):
 *   - INS: pos/data is the text that was inserted.
 *         forward (redo) : pt_insert(pos, data)
 *         reverse (undo) : pt_delete(pos, len)
 *   - DEL: pos/data is the text that was removed.
 *         forward (redo) : pt_delete(pos, len)
 *         reverse (undo) : pt_insert(pos, data)
 *
 * Payload bytes are owned by the record and freed with it.
 */
#include "undo.h"

#include <stdlib.h>
#include <string.h>

enum { REC_INS = 1, REC_DEL = 2 };

typedef struct rec {
    struct rec *next;
    uint8_t kind;
    size_t pos;
    size_t len;
    uint8_t *data; /* owned payload */
} rec;

/* Defaults keep the undo history bounded even if a caller never configures
 * limits, so a large-file edit session cannot accumulate an unbounded
 * removed-byte payload. Explicit yk_set_undo_limit(0,0) re-enables unbounded. */
#define UNDO_DEFAULT_MAX_RECORDS 100000u
#define UNDO_DEFAULT_MAX_PAYLOAD (64u * 1024u * 1024u) /* 64 MiB */

struct yk_undo_state {
    rec *undo;  /* stack of edits to undo (most recent first) */
    rec *redo;  /* stack of edits to re-apply */
    size_t undos;
    size_t redos;
    size_t payload;     /* total bytes held by all live record payloads */
    size_t max_records; /* 0 = unlimited */
    size_t max_payload; /* 0 = unlimited */
};

static void undo_drop_oldest(yk_undo_state *st);
static void undo_prune(yk_undo_state *st);

static rec *rec_new(uint8_t kind, size_t pos, const uint8_t *data, size_t len) {
    rec *r = (rec *)malloc(sizeof *r);
    if (!r)
        return NULL;
    uint8_t *dup = NULL;
    if (len) {
        dup = (uint8_t *)malloc(len);
        if (!dup) {
            free(r);
            return NULL;
        }
        memcpy(dup, data, len);
    }
    r->kind = kind;
    r->pos = pos;
    r->len = len;
    r->data = dup;
    r->next = NULL;
    return r;
}

static void rec_free(rec *r) {
    if (!r)
        return;
    free(r->data);
    free(r);
}

/* Free a whole stack. Returns the total payload bytes it held (for budget
 * accounting when a stack is torn down but the state lives on). */
static size_t stack_free(rec **head) {
    size_t freed = 0;
    while (*head) {
        rec *n = (*head)->next;
        freed += (*head)->len;
        rec_free(*head);
        *head = n;
    }
    return freed;
}

yk_undo_state *undo_create(void) {
    yk_undo_state *st = (yk_undo_state *)calloc(1, sizeof *st);
    if (st) {
        st->max_records = UNDO_DEFAULT_MAX_RECORDS;
        st->max_payload = UNDO_DEFAULT_MAX_PAYLOAD;
    }
    return st;
}

void undo_free(yk_undo_state *st) {
    if (!st)
        return;
    stack_free(&st->undo);
    stack_free(&st->redo);
    free(st);
}

static void undo_prune(yk_undo_state *st) {
    while ((st->max_records && st->undos > st->max_records) ||
           (st->max_payload && st->payload > st->max_payload)) {
        undo_drop_oldest(st);
        if (!st->undo)
            break;
    }
}

void undo_set_limits(yk_undo_state *st, size_t max_records, size_t max_payload) {
    if (!st)
        return;
    st->max_records = max_records;
    st->max_payload = max_payload;
    /* Enforce immediately so a freshly-applied limit trims existing history. */
    undo_prune(st);
}

static void push(rec **head, size_t *n, rec *r) {
    r->next = *head;
    *head = r;
    ++*n;
}

static rec *pop(rec **head, size_t *n) {
    rec *r = *head;
    if (r) {
        *head = r->next;
        r->next = NULL;
        --*n;
    }
    return r;
}

/* A new edit invalidates the redo history. */
static void clear_redo(yk_undo_state *st) {
    st->payload -= stack_free(&st->redo);
    st->redos = 0;
}

/* Drop the OLDEST (deepest) undo record so the most-recent edits stay
 * undoable while the retained payload stays within budget. */
static void undo_drop_oldest(yk_undo_state *st) {
    if (!st->undo)
        return;
    if (!st->undo->next) {
        st->payload -= st->undo->len;
        rec_free(st->undo);
        st->undo = NULL;
        st->undos = 0;
        return;
    }
    rec *p = st->undo;
    while (p->next->next)
        p = p->next;
    rec *old = p->next;
    p->next = NULL;
    st->payload -= old->len;
    rec_free(old);
    --st->undos;
}

void undo_record_insert(yk_undo_state *st, size_t pos, const uint8_t *data,
                        size_t len) {
    if (!st)
        return;
    clear_redo(st);
    rec *r = rec_new(REC_INS, pos, data, len);
    if (!r)
        return;
    st->payload += r->len;
    push(&st->undo, &st->undos, r);
    undo_prune(st);
}

void undo_record_delete(yk_undo_state *st, size_t pos, const uint8_t *data,
                        size_t len) {
    if (!st)
        return;
    if (len == 0)
        return;
    clear_redo(st);
    rec *r = rec_new(REC_DEL, pos, data, len);
    if (!r)
        return;
    st->payload += r->len;
    push(&st->undo, &st->undos, r);
    undo_prune(st);
}

static void apply_forward(rec *r, yk_piece_tree *t) {
    if (r->kind == REC_INS)
        pt_insert(t, r->pos, r->data, r->len);
    else
        pt_delete(t, r->pos, r->len);
}

static void apply_reverse(rec *r, yk_piece_tree *t) {
    if (r->kind == REC_INS)
        pt_delete(t, r->pos, r->len);
    else
        pt_insert(t, r->pos, r->data, r->len);
}

int undo_pop_undo(yk_undo_state *st, yk_piece_tree *t) {
    if (!st)
        return 0;
    rec *r = pop(&st->undo, &st->undos);
    if (!r)
        return 0;
    apply_reverse(r, t);
    /* now this edit can be redone */
    push(&st->redo, &st->redos, r);
    return 1;
}

int undo_pop_redo(yk_undo_state *st, yk_piece_tree *t) {
    if (!st)
        return 0;
    rec *r = pop(&st->redo, &st->redos);
    if (!r)
        return 0;
    apply_forward(r, t);
    push(&st->undo, &st->undos, r);
    return 1;
}

size_t undo_undoable(const yk_undo_state *st) {
    return st ? st->undos : 0;
}
size_t undo_redoable(const yk_undo_state *st) {
    return st ? st->redos : 0;
}