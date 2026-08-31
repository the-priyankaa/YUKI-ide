#include "piecetree.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <assert.h>

static int failures = 0;
#define CHECK(cond) do { if (!(cond)) { printf("FAIL %s:%d: %s\n", __FILE__, __LINE__, #cond); failures++; } } while(0)

static void dump_flat(yk_piece_tree *t, char *buf, size_t bufsz) {
    (void)bufsz;
    size_t len = pt_copy(t, 0, pt_bytes(t), (uint8_t*)buf);
    buf[len] = 0;
}

static void test_basic(void) {
    yk_piece_tree t; pt_init(&t);
    static char buf[4096];
    pt_insert(&t, 0, (const uint8_t*)"hello", 5);
    dump_flat(&t, buf, sizeof buf);
    CHECK(strcmp(buf, "hello") == 0);
    CHECK(pt_bytes(&t) == 5);
    CHECK(pt_newlines(&t) == 0);

    pt_insert(&t, 5, (const uint8_t*)" world", 6);
    dump_flat(&t, buf, sizeof buf);
    CHECK(strcmp(buf, "hello world") == 0);

    pt_insert(&t, 0, (const uint8_t*)"<<", 2);
    dump_flat(&t, buf, sizeof buf);
    CHECK(strcmp(buf, "<<hello world") == 0);

    pt_insert(&t, pt_bytes(&t), (const uint8_t*)"!", 1);
    dump_flat(&t, buf, sizeof buf);
    CHECK(strcmp(buf, "<<hello world!") == 0);

    pt_free(&t);
}

static void test_delete(void) {
    yk_piece_tree t; pt_init(&t);
    static char buf[4096];
    pt_insert(&t, 0, (const uint8_t*)"0123456789", 10);
    pt_delete(&t, 2, 2);   /* remove "23" -> "01456789..." wait "0123456789" del 2,2 = "01456789" */
    dump_flat(&t, buf, sizeof buf);
    CHECK(strcmp(buf, "01456789") == 0);
    CHECK(pt_bytes(&t) == 8);

    pt_delete(&t, 0, 1); /* -> "1456789" */
    dump_flat(&t, buf, sizeof buf);
    CHECK(strcmp(buf, "1456789") == 0);

    pt_delete(&t, pt_bytes(&t)-1, 1); /* -> "145678" */
    dump_flat(&t, buf, sizeof buf);
    CHECK(strcmp(buf, "145678") == 0);

    /* delete everything */
    pt_delete(&t, 0, pt_bytes(&t));
    CHECK(pt_bytes(&t) == 0);
    CHECK(pt_newlines(&t) == 0);
    CHECK(pt_line_offset(&t, 0) == 0);
    pt_free(&t);
}

static void test_lines(void) {
    yk_piece_tree t; pt_init(&t);
    static char buf[4096];
    pt_insert(&t, 0, (const uint8_t*)"abc\ndef\nghi", 11);
    CHECK(pt_newlines(&t) == 2);
    CHECK(pt_bytes(&t) == 11);
    /* lines are: "abc","def","ghi" */
    CHECK(pt_line_offset(&t, 0) == 0);
    CHECK(pt_line_offset(&t, 1) == 4);
    CHECK(pt_line_offset(&t, 2) == 8);
    CHECK(pt_byte_to_line(&t, 0) == 0);
    CHECK(pt_byte_to_line(&t, 3) == 0);
    CHECK(pt_byte_to_line(&t, 4) == 1);
    CHECK(pt_byte_to_line(&t, 7) == 1);
    CHECK(pt_byte_to_line(&t, 8) == 2);
    CHECK(pt_byte_to_line(&t, 10) == 2);

    long n = pt_get_line(&t, 1, (uint8_t*)buf, sizeof buf);
    CHECK(n == 3);
    CHECK(strcmp(buf, "def") == 0);
    n = pt_get_line(&t, 2, (uint8_t*)buf, sizeof buf);
    CHECK(n == 3);
    CHECK(strcmp(buf, "ghi") == 0);
    n = pt_get_line(&t, 0, (uint8_t*)buf, sizeof buf);
    CHECK(n == 3 && strcmp(buf, "abc") == 0);

    /* trailing newline: "a\n" -> 2 lines "a", "" */
    pt_free(&t); pt_init(&t);
    pt_insert(&t, 0, (const uint8_t*)"a\n", 2);
    CHECK(pt_newlines(&t) == 1);
    CHECK(pt_line_offset(&t, 1) == 2);
    n = pt_get_line(&t, 1, (uint8_t*)buf, sizeof buf);
    CHECK(n == 0 && strcmp(buf, "") == 0);
    pt_free(&t);
}

static void test_edits_through_lines(void) {
    /* Insert/delete mid-document, maintaining line structure */
    yk_piece_tree t; pt_init(&t);
    static char buf[4096];
    pt_insert(&t, 0, (const uint8_t*)"line1\nline2\nline3", 18);
    /* insert "XXX" at start of line2 (offset 6) */
    pt_insert(&t, 6, (const uint8_t*)"XXX", 3);
    dump_flat(&t, buf, sizeof buf);
    CHECK(strcmp(buf, "line1\nXXXline2\nline3") == 0);
    long n = pt_get_line(&t, 1, (uint8_t*)buf, sizeof buf);
    CHECK(n == 8 && strcmp(buf, "XXXline2") == 0);
    pt_free(&t);
}

/* Each leaf must carry a correct nl_off index: monotone, matches nl count,
 * and each offset really points at a '\n' in base. */
static void walk_check_nl_off(yk_node *n, int *fails, const char *base_of_doc) {
    (void)base_of_doc;
    if (!n)
        return;
    if (n->is_leaf) {
        yk_leaf *L = &n->leaf;
        if (L->nl == 0) {
            if (L->nl_off != NULL) { printf("FAIL nl_off should be NULL for no-nl leaf\n"); (*fails)++; }
        } else {
            if (L->nl_off == NULL) { printf("FAIL nl_off NULL but nl>0\n"); (*fails)++; return; }
            for (size_t i = 0; i < L->nl; i++) {
                if (L->nl_off[i] >= L->len) { printf("FAIL nl_off out of range\n"); (*fails)++; }
                if (i && L->nl_off[i] <= L->nl_off[i-1]) { printf("FAIL nl_off not ascending\n"); (*fails)++; }
                if (L->base[L->nl_off[i]] != '\n') { printf("FAIL nl_off not a newline\n"); (*fails)++; }
            }
        }
        return;
    }
    walk_check_nl_off(n->left, fails, base_of_doc);
    walk_check_nl_off(n->right, fails, base_of_doc);
}

static void test_nl_off_invariant(void) {
    yk_piece_tree t; pt_init(&t);
    char data[16384];
    size_t len = 0;
    /* Build a doc with a mix of newlines, spanning multiple leaves (>CHUNK_MAX
     * via load_heap chunks, plus edits exercising the split path). */
    for (int i = 0; i < 2000; i++) {
        const char *row = "line %d with some content\n";
        int w = snprintf(data + len, sizeof(data) - len, row, i);
        if (w < 0 || (size_t)w >= sizeof(data) - len) break;
        len += (size_t)w;
    }
    pt_load_heap(&t, (const uint8_t *)data, len);
    walk_check_nl_off(t.root, &failures, data);
    /* edits must keep the index coherent */
    pt_insert(&t, 0, (const uint8_t*)"head\n", 5);
    pt_insert(&t, pt_bytes(&t)/2, (const uint8_t*)"mid\n", 4);
    pt_delete(&t, 3, 6);
    walk_check_nl_off(t.root, &failures, data);
    /* cross-check lookups against brute force over the whole doc */
    uint8_t *flat = malloc(pt_bytes(&t) + 1);
    size_t fl = pt_copy(&t, 0, pt_bytes(&t), flat);
    flat[fl] = 0;
    size_t flat_nl = 0;
    for (size_t i = 0; i < fl; i++) if (flat[i] == '\n') flat_nl++;
    CHECK(pt_bytes(&t) == fl);
    CHECK(pt_newlines(&t) == flat_nl);
    /* line offsets must match a brute-force scan */
    size_t expect_off = 0;
    for (size_t i = 0; i <= flat_nl; i++) {
        size_t got = pt_line_offset(&t, i);
        if (got != expect_off) { printf("FAIL line_offset(%zu)=%zu expect %zu\n", i, got, expect_off); failures++; }
        if (i < flat_nl) {
            expect_off = (size_t)((uint8_t *)memchr(flat + expect_off, '\n', fl - expect_off) - flat) + 1;
        }
    }
    /* byte_to_line for every byte */
    size_t line = 0;
    for (size_t i = 0; i < fl; i++) {
        if (pt_byte_to_line(&t, i) != line) { printf("FAIL byte_to_line(%zu)=%zu expect %zu\n", i, pt_byte_to_line(&t, i), line); failures++; }
        if (flat[i] == '\n') line++;
    }
    free(flat);
    pt_free(&t);
}

#include <time.h>
static double now_ms(void) {
    struct timespec ts; clock_gettime(CLOCK_MONOTONIC, &ts);
    return ts.tv_sec * 1000.0 + ts.tv_nsec / 1e6;
}

/* Single-leaf (≤ CHUNK_MAX heap) doc: line lookups must be near-constant (via
 * nl_off binary search), NOT O(leaf). A quadratic impl spends ~tens of ms on
 * a 4000-line loop; the fixed impl is well under 5ms. */
static void test_lookup_complexity(void) {
    yk_piece_tree t; pt_init(&t);
    static char data[CHUNK_MAX];
    size_t len = 0;
    for (size_t i = 0; i < 4000; i++) {
        int w = snprintf(data + len, sizeof(data) - len, "row %zu abcdefghijklmnop\n", i);
        if (w < 0 || (size_t)w >= sizeof(data) - len) break;
        len += (size_t)w;
    }
    pt_load_heap(&t, (const uint8_t *)data, len);
    CHECK(pt_bytes(&t) <= CHUNK_MAX); /* single leaf */
    size_t nl = pt_newlines(&t);
    double t0 = now_ms();
    size_t sum = 0;
    for (size_t i = 0; i <= nl; i++)
        sum += pt_line_offset(&t, i);
    double t_line = now_ms() - t0;
    t0 = now_ms();
    for (size_t i = 0; i < pt_bytes(&t); i += 7)
        sum += pt_byte_to_line(&t, i);
    double t_btl = now_ms() - t0;
    t0 = now_ms();
    static uint8_t linebuf[256];
    for (size_t i = 0; i <= nl; i++)
        sum += (size_t)pt_get_line(&t, i, linebuf, sizeof linebuf);
    double t_get = now_ms() - t0;
    (void)sum;
    if (t_line > 5.0 || t_btl > 5.0 || t_get > 5.0) {
        printf("FAIL lookup too slow: line_offset loop %.2fms, byte_to_line loop %.2fms, get_line loop %.2fms (single leaf)\n", t_line, t_btl, t_get);
        failures++;
    }
    pt_free(&t);
}

static void test_many_ops(void) {
    yk_piece_tree t; pt_init(&t);
    char acc[8192]; size_t acclen = 0;
    unsigned seed = 12345;
    char buf[8192];
    for (int it = 0; it < 2000; it++) {
        int op = rand_r(&seed) % 3;
        if (op == 0 && acclen < 7000) {
            size_t pos = acclen ? (size_t)(rand_r(&seed) % (acclen+1)) : 0;
            size_t ln = (size_t)(1 + rand_r(&seed) % 8);
            char *ins = malloc(ln+1);
            for (size_t i=0;i<ln;i++) ins[i] = (char)('a'+ (rand_r(&seed)%26));
            ins[ln]=0;
            pt_insert(&t, pos, (const uint8_t*)ins, ln);
            /* apply to acc */
            memmove(acc+pos+ln, acc+pos, acclen-pos);
            memcpy(acc+pos, ins, ln);
            acclen += ln;
            free(ins);
        } else if (op == 1 && acclen > 0) {
            size_t pos = (size_t)(rand_r(&seed) % acclen);
            size_t ln = (size_t)(1 + rand_r(&seed) % (acclen-pos < 8 ? acclen-pos : 8));
            pt_delete(&t, pos, ln);
            memmove(acc+pos, acc+pos+ln, acclen-pos-ln);
            acclen -= ln;
        } else {
            /* verify against acc copy */
            if (pt_bytes(&t) != acclen) { printf("FAIL len %zu vs %zu\n", pt_bytes(&t), acclen); failures++; break; }
            size_t got = pt_copy(&t, 0, acclen, (uint8_t*)buf);
            if (got != acclen || memcmp(buf, acc, acclen) != 0) {
                printf("FAIL content mismatch at iter %d (len %zu vs %zu)\n", it, got, acclen);
                failures++; break;
            }
        }
    }
    /* final compare */
    size_t got = pt_copy(&t, 0, acclen, (uint8_t*)buf);
    if (got != acclen || memcmp(buf, acc, acclen) != 0) { printf("FAIL final\n"); failures++; }
    pt_free(&t);
}

int main(void) {
    test_basic();
    test_delete();
    test_lines();
    test_edits_through_lines();
    test_nl_off_invariant();
    test_lookup_complexity();
    test_many_ops();
    if (failures == 0) printf("rope tests: ALL PASS\n");
    else printf("rope tests: %d FAILURES\n", failures);
    return failures ? 1 : 0;
}
