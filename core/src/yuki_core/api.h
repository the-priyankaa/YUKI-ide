/*
 * api.h — the stable C API contract for the YUKI core.
 *
 * This is the single header the ctypes binding (binding.py) consumes.
 * All positions are BYTE offsets into the logical document unless stated
 * otherwise. Grapheme/cursor character semantics live in the Python layer.
 *
 * Thread-safety: except yk_create/yk_destroy, all functions assume a single
 * writer thread. Concurrent reads (get_line/get_range/find) are safe only
 * when no write is in progress; the ctypes binding serialises writes.
 */
#ifndef YUKI_CORE_API_H
#define YUKI_CORE_API_H

#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

/* Opaque document handle. */
typedef struct yk_doc yk_doc;

/* A single match position (byte offsets). */
typedef struct {
    size_t pos;
    size_t len;
} yk_match;

/* Lifecycle ------------------------------------------------------------- */
/* Create an empty document. Never returns NULL. */
yk_doc *yk_create(void);

/* Free a document and all its resources. Safe on NULL. */
void yk_destroy(yk_doc *doc);

/* Loading ------------------------------------------------------------ */
/* Wrap an existing file read-only via mmap as the document's original
 * content. The file stays disk-backed (no f.read of the whole file).
 * Returns 0 on success, -1 on error (errno set). */
int yk_load_mmap(yk_doc *doc, const char *path);

/* Insert a raw byte buffer as the whole document content (small files). */
int yk_load_text(yk_doc *doc, const char *data, size_t len);

/* Metadata ------------------------------------------------------------ */
/* Total document length in bytes. */
size_t yk_length(yk_doc *doc);

/* Number of logical lines (each '\n' terminates a line; a trailing
 * newline ends the final line). A non-empty doc always has >=1 line. */
size_t yk_line_count(yk_doc *doc);

/* Byte offset where the given 0-based line starts. line < yk_line_count. */
size_t yk_line_offset(yk_doc *doc, size_t line);

/* The 0-based line containing byte position pos. */
size_t yk_byte_to_line(yk_doc *doc, size_t pos);

/* Editing (byte positions) ----------------------------------------- */
/* Insert len bytes of data at byte position pos. Returns 0/%d -1. */
int yk_insert(yk_doc *doc, size_t pos, const char *data, size_t len);

/* Delete len bytes starting at byte position pos. */
int yk_delete(yk_doc *doc, size_t pos, size_t len);

/* Reading ------------------------------------------------------------ */
/* Write line 'line' (without trailing newline) into out (NUL-terminated).
 * out must hold cap bytes. Returns the number of bytes written, or -1 if
 * cap was too small. */
int yk_get_line(yk_doc *doc, size_t line, char *out, size_t cap, size_t *out_len);

/* Write len bytes starting at pos into out. Returns bytes written or -1. */
int yk_get_range(yk_doc *doc, size_t pos, size_t len, char *out, size_t cap, size_t *out_len);

/* Search (streaming, incremental positions) -------------------------- */
/* Find the first occurrence of needle (needle_len bytes) at or after byte
 * position start and strictly before end (end == (size_t)-1 means "to EOF").
 * Fills *out. Returns 1 on match, 0 on no match, -1 error.
 * casefold: 0 = exact bytes, 1 = ASCII case-insensitive. */
int yk_find(yk_doc *doc, const char *needle, size_t needle_len,
            size_t start, size_t end, int casefold, yk_match *out);

/* Saving (streaming tree walk) ---------------------------------------- */
/* Write the whole document to path. Returns 0 on success, -1 on error. */
int yk_save(yk_doc *doc, const char *path);

/* Undo / redo (delta based) ------------------------------------------- */
/* Apply previous operation. Returns 1 if applied, 0 if nothing to undo. */
int yk_undo(yk_doc *doc);
int yk_redo(yk_doc *doc);

/* Bound the retained undo history so large-file edits don't accumulate an
 * unbounded removed-byte payload. 0 on either axis = unlimited on that axis.
 * The OLDEST undo record is dropped when a limit is exceeded. Returns 0. */
int yk_set_undo_limit(yk_doc *doc, size_t max_records, size_t max_payload);

#ifdef __cplusplus
}
#endif

#endif /* YUKI_CORE_API_H */
