#define _GNU_SOURCE
#include "api.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
static int failures=0;
#define CHECK(c) do{ if(!(c)){ printf("FAIL %s:%d: %s\n",__FILE__,__LINE__,#c); failures++;} }while(0)

int main(void){
    /* Build a doc larger than the 256KB search window so matches can span
     * window boundaries. Fill 600KB with 'a', put the needle straddling it. */
    const size_t N = 600 * 1024;
    char *buf = (char*)malloc(N);
    memset(buf, 'a', N);
    /* Needle crossing a window boundary near 256KB: put "ZQZ" at 260000. */
    size_t pos = 260000;
    buf[pos]='Z'; buf[pos+1]='Q'; buf[pos+2]='Z';
    yk_doc *d = yk_create();
    yk_load_text(d, buf, N);
    yk_match m;
    /* exact byte match */
    CHECK(yk_find(d, "ZQZ", 3, 0, (size_t)-1, 0, &m) == 1);
    CHECK(m.pos == pos && m.len == 3);
    /* case-insensitive match */
    CHECK(yk_find(d, "zqz", 3, 0, (size_t)-1, 1, &m) == 1 && m.pos == pos && m.len == 3);
    /* start after the match -> no match */
    CHECK(yk_find(d, "ZQZ", 3, pos+1, (size_t)-1, 0, &m) == 0);
    /* second occurrence found when a later one exists */
    buf[400000]='Z'; buf[400001]='Q'; buf[400002]='Z';
    /* reload so the tree sees the change */
    yk_destroy(d);
    d = yk_create();
    yk_load_text(d, buf, N);
    CHECK(yk_find(d, "ZQZ", 3, pos+1, (size_t)-1, 0, &m) == 1 && m.pos == 400000 && m.len == 3);
    /* no match at all */
    for (size_t i=0;i<N;i++) if (buf[i]=='Z') buf[i]='a';
    yk_destroy(d); d=yk_create(); yk_load_text(d, buf, N);
    CHECK(yk_find(d, "ZQZ", 3, 0, (size_t)-1, 0, &m) == 0);
    /* end-bound: a match inside [start,end) is found */
    yk_destroy(d); d=yk_create(); yk_load_text(d, buf, N);
    buf[2000]='X'; buf[2001]='Y'; buf[2002]='X';
    yk_destroy(d); d=yk_create(); yk_load_text(d, buf, N);
    CHECK(yk_find(d, "XYX", 3, 0, 4000, 0, &m) == 1 && m.pos == 2000);
    /* end-bound that excludes the match -> no match */
    CHECK(yk_find(d, "XYX", 3, 0, 2001, 0, &m) == 0);
    /* end-bound that truncates a straddling match -> no match */
    CHECK(yk_find(d, "XYX", 3, 0, 2002, 0, &m) == 0);
    /* end<-start -> no match */
    CHECK(yk_find(d, "XYX", 3, 3000, 2000, 0, &m) == 0);
    yk_destroy(d);
    free(buf);
    if (failures==0){ printf("search tests: ALL PASS\n"); return 0; }
    printf("search tests: %d FAILURES\n", failures);
    return 1;
}
