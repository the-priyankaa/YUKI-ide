# Working on YUKI

YUKI is a terminal editor for Linux and macOS. The Python package is named
`stdedit`. Keep it compatible with Python 3.9+ and free of third-party runtime
dependencies. See `core/docs/STDLIB.md` for the standard-library choices.

## Run and test

Run these commands from `core/`. No installation is needed for source runs.

```sh
make run ARGS=--version
make run FILE=src/stdedit/main.py
PYTHONPATH=src python3 -m unittest discover -s tests -p 'test_languages.py'
PYTHONPATH=src python3 -m unittest discover -s tests
```

Replace `test_languages.py` with the relevant test filename. Add regression
tests under `core/tests/` using `unittest`. Run the full suite after changes
to shared editor behavior. For interactive changes, also try the affected
keys in a terminal and check the help overlay.

## Where to start

Paths below are relative to `core/src/stdedit/`.

| Task | Start here |
| --- | --- |
| CLI and startup | `main.py` parses arguments, prepares the buffer and calls `tui.run()`. |
| Key handling and display | `tui.py` owns the curses loop and overlays. `render.py` handles display widths. `dashboard.py` draws the start screen. |
| Editing and persistence | `buffer.py` owns edits, cursor state, indentation, bracket matching and file I/O. Check `undo.py` and `storage/` before changing how lines are stored. |
| Language support | `languages/schema.py` handles detection, labels and tokenization. `languages/extra.py` holds additional definitions. `languages/hl_cache.py` caches highlighting. |
| Quick Open | `quick_open.py` manages file search and ranking. `rustcore/loader.py` loads the optional Rust library. |
| Extensions and execution | `extensions/loader.py` discovers and loads extensions. `runner.py` runs files. Adding highlighting does not add a runner. |

For new languages, reuse existing token types and the lazy regex cache.
Test special filenames alongside extensions, including cases like
`tsconfig.json` that override a generic suffix. Check keyword suggestions,
token spans and indentation. Use the definitions and tests for current
coverage; the README language list is incomplete.

## Native backends

- C storage lives in `core/src/yuki_core/`. Check `binding.py`, `cstore.py`
  and `core/tests/test_core_diff.py` together. Set `YUKI_CORE=0` to exercise
  Python storage.
- Rust Quick Open lives in `core/src/yuki_rust/`. Keep it standard-library
  only. Preserve the batched C ABI, `ctypes` signatures and Python fallback
  for missing libraries, disabled acceleration (`YUKI_RUST=0`) and non-ASCII
  queries. Check `core/tests/test_quick_open_rust_parity.py`.
- From `core/`, run `make test` to build C and run Python tests. Run
  `make test-c` separately for C unit tests. Run `make build-rust` and
  `make test-rust` before the Python suite when changing Rust. Check for
  skips when Cargo is unavailable.
- Profile before moving work into native code. Use `make bench-rust` for
  Quick Open. Compare the same workload before and after, recording the
  active backend, latency, startup time, CPU and memory where measured.

## Documentation and releases

Update `README.md` for feature or keybinding changes. For version bumps,
check `core/src/stdedit/version.py`, CLI and dashboard strings, both package
manifests, the README badge and version tests.

`.github/workflows/ci.yml` runs on Ubuntu and macOS. Avoid hardcoded temp
paths in tests. `.github/workflows/release.yml` packages standalone binaries
and checksums. Keep packaging tools build-only and preserve checksum
verification, user-local installation and the source fallback in `install.sh`.
