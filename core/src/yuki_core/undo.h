/*
 * undo.h — delta-based undo/redo for the YUKI core.
 *
 * Every edit (pt_insert / pt_delete) is recorded as an inverse operation so
 * that yk_undo() can reverse it and yk_redo() can reapply it. A record holds
 * a byte payload describing the inserted text (for redo) or the removed text
 * (for undo) — this is the same data either way, so applying a record forward
 * and reversing it are cheap tree ops.
 *
 * Records are LIFO. Redo depth is cleared whenever a new edit is recorded.
 */
#ifndef YUKI_CORE_UNDO_H
#define YUKI_CORE_UNDO_H

#include <stddef.h>
#include <stdint.h>

#include "piecetree.h"

typedef struct yk_undo_state yk_undo_state;

yk_undo_state *undo_create(void);
void undo_free(yk_undo_state *st);

/* Record the given edit so it can be undone/redone. *data is copied. */
void undo_record_insert(yk_undo_state *st, size_t pos, const uint8_t *data,
                        size_t len);
void undo_record_delete(yk_undo_state *st, size_t pos, const uint8_t *data,
                        size_t len);

/* Reverse the most recent edit. Returns 1 on success, 0 if nothing to undo. */
int undo_pop_undo(yk_undo_state *st, yk_piece_tree *t);

/* Reapply the most recently undone edit. Returns 1 on success, 0 if nothing. */
int undo_pop_redo(yk_undo_state *st, yk_piece_tree *t);

/* Bound unexpected growth: cap the retained undo history so that large-file
 * edits never accumulate an unbounded removed-byte payload in RAM. When the
 * stack exceeds a limit the OLDEST undo record is dropped (its redo slot is
 * unaffected). 0 for either axis means "unlimited" on that axis. */
void undo_set_limits(yk_undo_state *st, size_t max_records, size_t max_payload);

size_t undo_undoable(const yk_undo_state *st);
size_t undo_redoable(const yk_undo_state *st);

#endif /* YUKI_CORE_UNDO_H */