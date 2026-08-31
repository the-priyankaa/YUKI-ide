#define _GNU_SOURCE
#include "api.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
static int failures = 0;
#define CHECK(c) do { if (!(c)) { printf("FAIL %s:%d: %s\n", __FILE__, __LINE__, #c); failures++; } } while (0)

int main(void) {
    /* insert -> undo removes it -> redo restores it */
    yk_doc *d = yk_create();
    const char *txt = "hello world";
    yk_load_text(d, txt, strlen(txt));
    CHECK(yk_undo(d) == 0);           /* nothing recorded yet -> 0 */

    yk_insert(d, 5, "??", 2);
    CHECK(yk_length(d) == 13);
    CHECK(yk_undo(d) == 1);
    CHECK(yk_length(d) == 11);
    CHECK(yk_redo(d) == 1);
    CHECK(yk_length(d) == 13);

    /* delete -> undo restores the bytes -> redo removes again */
    yk_delete(d, 5, 2);
    CHECK(yk_length(d) == 11);
    CHECK(yk_undo(d) == 1);
    CHECK(yk_length(d) == 13);
    CHECK(yk_redo(d) == 1);
    CHECK(yk_length(d) == 11);

    /* verify content after the undo of the delete restored the bytes */
    yk_undo(d); /* undo the delete -> "hello?? world" */
    CHECK(yk_length(d) == 13);
    char buf[256]; size_t olen;
    yk_get_range(d, 0, 13, buf, sizeof buf, &olen);
    CHECK(olen == 13 && strncmp(buf, "hello?? world", 13) == 0);

    yk_destroy(d);

    /* multi-step undo then redo on an empty doc */
    d = yk_create();
    yk_load_text(d, "", 0);
    yk_insert(d, 0, "a", 1);
    yk_insert(d, 1, "b", 1);
    yk_insert(d, 2, "c", 1);
    CHECK(yk_length(d) == 3);
    CHECK(yk_undo(d) == 1);  /* remove c */
    CHECK(yk_length(d) == 2);
    CHECK(yk_undo(d) == 1);  /* remove b */
    CHECK(yk_length(d) == 1);
    CHECK(yk_undo(d) == 1);  /* remove a */
    CHECK(yk_length(d) == 0);
    CHECK(yk_undo(d) == 0);  /* nothing left */
    CHECK(yk_redo(d) == 1);  /* re-add a */
    CHECK(yk_length(d) == 1);
    CHECK(yk_redo(d) == 1);  /* re-add b */
    CHECK(yk_length(d) == 2);
    CHECK(yk_redo(d) == 1);  /* re-add c */
    CHECK(yk_length(d) == 3);

    /* a new edit invalidates redo */
    yk_undo(d); /* back to "ab" */
    CHECK(yk_length(d) == 2);
    yk_insert(d, 2, "z", 1); /* "abz" -> clears redo */
    CHECK(yk_redo(d) == 0);  /* redo cleared */

    /* delete of a whole line then undo restores the line bytes */
    yk_delete(d, 1, 1); /* remove 'b' -> "az" */
    CHECK(yk_length(d) == 2);
    yk_undo(d); /* restore 'b' -> "abz" */
    CHECK(yk_length(d) == 3);
    yk_get_range(d, 0, 3, buf, sizeof buf, &olen);
    CHECK(olen == 3 && strncmp(buf, "abz", 3) == 0);

    yk_destroy(d);

    /* undo limit: cap record count, keep most-recent edits undoable */
    d = yk_create();
    yk_load_text(d, "", 0);
    yk_set_undo_limit(d, 3, 0); /* max 3 undo records, unbounded payload */
    yk_insert(d, 0, "a", 1);
    yk_insert(d, 1, "b", 1);
    yk_insert(d, 2, "c", 1);
    yk_insert(d, 3, "d", 1);   /* 5 records now -> drop oldest 2 ("a","b") */
    CHECK(yk_length(d) == 4);
    /* only 'd','c','b' remain undoable in order; 'a','b'— the oldest two — dropped */
    CHECK(yk_undo(d) == 1);   /* d */
    CHECK(yk_length(d) == 3);
    CHECK(yk_undo(d) == 1);   /* c */
    CHECK(yk_length(d) == 2);
    CHECK(yk_undo(d) == 1);   /* b */
    CHECK(yk_length(d) == 1);
    CHECK(yk_undo(d) == 0);   /* 'a' already dropped, nothing left */
    CHECK(yk_length(d) == 1);
    yk_destroy(d);

    /* undo limit: cap retained payload by dropping oldest delete records */
    d = yk_create();
    yk_load_text(d, "ABCDEFGHIJ", 10);
    yk_set_undo_limit(d, 0, 4); /* max 4 bytes of removed payload held */
    yk_delete(d, 0, 3); /* remove "ABC" -> payload 3 */
    yk_delete(d, 0, 4); /* remove "DEFG" -> payload 7 > 4: drop "ABC" record */
    CHECK(yk_length(d) == 3);   /* "HIJ" remains */
    CHECK(yk_undo(d) == 1);     /* restores "DEFG" */
    CHECK(yk_length(d) == 7);
    CHECK(yk_undo(d) == 0);     /* the "ABC" undo was pruned away */
    CHECK(yk_length(d) == 7);
    yk_destroy(d);

    if (failures == 0) { printf("undo tests: ALL PASS\n"); return 0; }
    printf("undo tests: %d FAILURES\n", failures);
    return 1;
}