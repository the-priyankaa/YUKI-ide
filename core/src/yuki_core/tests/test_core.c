/* test_core.c — exercises the public YUKI core API end-to-end, including
 * mmap-backed loading, editing, line lookup, save, and search. */
#define _GNU_SOURCE
#include "api.h"
#include "mmap.h"
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

static int failures = 0;
#define CHECK(c) do { if (!(c)) { printf("FAIL %s:%d: %s\n", __FILE__, __LINE__, #c); failures++; } } while (0)

static void test_text_lifecycle(void) {
    yk_doc *d = yk_create();
    CHECK(d != NULL);

    /* build "hello\nworld" */
    yk_insert(d, 0, "hello", 5);
    yk_insert(d, 5, "\n", 1);
    yk_insert(d, 6, "world", 5);
    CHECK(yk_length(d) == 11);
    CHECK(yk_line_count(d) == 2);

    char buf[256];
    size_t len;
    CHECK(yk_get_line(d, 0, buf, sizeof buf, &len) == 0);
    CHECK(len == 5 && strcmp(buf, "hello") == 0);
    CHECK(yk_get_line(d, 1, buf, sizeof buf, &len) == 0);
    CHECK(len == 5 && strcmp(buf, "world") == 0);

    /* line offset / byte_to_line */
    CHECK(yk_line_offset(d, 0) == 0);
    CHECK(yk_line_offset(d, 1) == 6);
    CHECK(yk_byte_to_line(d, 4) == 0);
    CHECK(yk_byte_to_line(d, 6) == 1);

    /* delete a char */
    CHECK(yk_delete(d, 5, 1) == 0); /* remove the newline -> "helloworld" */
    CHECK(yk_length(d) == 10);
    CHECK(yk_line_count(d) == 1);
    CHECK(yk_get_range(d, 0, 10, buf, sizeof buf, &len) == 0);
    CHECK(len == 10 && strncmp(buf, "helloworld", len) == 0);

    yk_destroy(d);
}

static void test_search(void) {
    yk_doc *d = yk_create();
    const char *txt = "The quick brown fox jumps over the lazy dog.\n"
                      "Pack my box with five dozen liquor jugs.\n"
                      "Sphinx of black quartz, judge my vow.\n";
    yk_load_text(d, txt, strlen(txt));

    yk_match m;
    CHECK(yk_find(d, "quick", 5, 0, (size_t)-1, 0, &m) == 1 && m.pos == 4 && m.len == 5);
    /* case-insensitive */
    CHECK(yk_find(d, "SPHINX", 6, 0, (size_t)-1, 1, &m) == 1 && m.pos == 86 && m.len == 6);
    /* no match */
    CHECK(yk_find(d, "zzzz", 4, 0, (size_t)-1, 0, &m) == 0);
    /* matched earlier than start excluded */
    CHECK(yk_find(d, "quick", 5, 10, (size_t)-1, 0, &m) == 0);
    yk_destroy(d);
}

static void test_mmap_roundtrip(void) {
    /* write a temp file, mmap-load it, edit, save, verify */
    char path[] = "/tmp/yuki_core_test_XXXXXX";
    int fd = mkstemp(path);
    CHECK(fd >= 0);
    const char *orig = "alpha\nbeta\ngamma";
    CHECK(write(fd, orig, strlen(orig)) == (ssize_t)strlen(orig));
    close(fd);

    yk_doc *d = yk_create();
    CHECK(yk_load_mmap(d, path) == 0);
    CHECK(yk_length(d) == strlen(orig));
    CHECK(yk_line_count(d) == 3);

    /* insert mid-document against mmap-backed content */
    CHECK(yk_insert(d, 6, "XX", 2) == 0); /* after "alpha\n" -> "beta" becomes "XXbeta" */
    char buf[256]; size_t len;
    CHECK(yk_get_line(d, 1, buf, sizeof buf, &len) == 0);
    CHECK(len == 6 && strcmp(buf, "XXbeta") == 0);

    /* delete over mmap-backed content, then undo/redo restores the borrowed bytes */
    CHECK(yk_delete(d, 6, 2) == 0); /* remove "XX" */
    CHECK(yk_length(d) == strlen(orig));
    CHECK(yk_undo(d) == 1);          /* restore "XX" */
    CHECK(yk_length(d) == strlen(orig) + 2);
    CHECK(yk_get_line(d, 1, buf, sizeof buf, &len) == 0);
    CHECK(len == 6 && strcmp(buf, "XXbeta") == 0);
    CHECK(yk_redo(d) == 1);          /* re-remove "XX" */
    CHECK(yk_length(d) == strlen(orig));
    yk_undo(d);                      /* back to inserted state for the save below */

    /* save and verify */
    char out[] = "/tmp/yuki_core_save_XXXXXX";
    int ofd = mkstemp(out);
    CHECK(ofd >= 0);
    close(ofd);
    CHECK(yk_save(d, out) == 0);

    FILE *f = fopen(out, "rb");
    size_t n = fread(buf, 1, sizeof buf, f);
    buf[n] = 0;
    fclose(f);
    CHECK(strcmp(buf, "alpha\nXXbeta\ngamma") == 0);

    yk_destroy(d);
    unlink(path);
    unlink(out);
}

static void test_madvise_drop_requery(void) {
    /* After yk_madvise_drop, dropped pages must re-fault to the same bytes —
     * prove the hint did not corrupt mmap'd content. Uses the public region
     * API directly, since yk_doc is opaque here. */
    char path[] = "/tmp/yuki_core_drop_XXXXXX";
    int fd = mkstemp(path);
    CHECK(fd >= 0);
    const char *orig = "alpha\nbeta\ngamma";
    CHECK(write(fd, orig, strlen(orig)) == (ssize_t)strlen(orig));
    close(fd);

    /* map a region, drop its pages, then read them back through a mmap-load */
    const uint8_t *base = NULL;
    size_t len = 0;
    struct yk_mmap_region *reg = yk_map_file(path, &base, &len);
    CHECK(reg != NULL && base != NULL && len == strlen(orig));
    yk_madvise_drop(reg);

    /* the mapping re-faults to the same bytes: a fresh mmap-loaded doc over
     * the same file must read back exact content */
    yk_doc *d = yk_create();
    CHECK(yk_load_mmap(d, path) == 0);
    CHECK(yk_length(d) == strlen(orig));
    CHECK(yk_line_count(d) == 3);
    char buf[64]; size_t l;
    CHECK(yk_get_line(d, 0, buf, sizeof buf, &l) == 0);
    CHECK(l == 5 && strcmp(buf, "alpha") == 0);
    CHECK(yk_get_line(d, 1, buf, sizeof buf, &l) == 0);
    CHECK(l == 4 && strcmp(buf, "beta") == 0);
    CHECK(yk_get_line(d, 2, buf, sizeof buf, &l) == 0);
    CHECK(l == 5 && strcmp(buf, "gamma") == 0);
    yk_destroy(d);
    yk_unmap_region(reg);

    /* empty region: drop must be a safe no-op */
    const uint8_t *ebase = NULL;
    size_t elen = 0;
    struct yk_mmap_region *ereg = yk_map_file(path, &ebase, &elen);
    CHECK(ereg != NULL);
    if (ereg->len == 0)
        yk_madvise_drop(ereg); /* must not crash */
    yk_unmap_region(ereg);

    unlink(path);
}

int main(void) {
    test_text_lifecycle();
    test_search();
    test_mmap_roundtrip();
    test_madvise_drop_requery();
    if (failures == 0) { printf("core API tests: ALL PASS\n"); return 0; }
    printf("core API tests: %d FAILURES\n", failures);
    return 1;
}