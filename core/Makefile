# make file
.PHONY: run test test-c build-c build-rust test-rust bench-rust proof clean install uninstall deps deps-fix bench

run:
	PYTHONPATH=src python3 -m stdedit.main $(FILE) $(ARGS)

# Python test suite. The native core is built first so the differential
# tests (test_core_diff.py) can exercise the C backend.
test: build-c
	PYTHONPATH=src python3 -m unittest discover -s tests -v

# Build the native YUKI core shared library (libyuki.so).
build-c:
	bash scripts/build-c.sh

# Build and run the native C unit tests.
test-c: build-c
	bash scripts/test-c.sh

# Build the Rust acceleration shared library (libyuki_rust.*), if cargo exists.
build-rust:
	bash scripts/build-rust.sh

# Run Rust unit tests (skips if cargo missing).
test-rust:
	bash scripts/test-rust.sh

# Quick Open / Rust-path benchmarks (stdlib only).
bench-rust: build-rust
	bash scripts/bench-rust.sh

proof:
	bash scripts/deps-proof.sh

clean:
	find . -name '__pycache__' -type d -exec rm -rf {} + 2>/dev/null || true
	rm -f deps-proof.txt scripts/deps-proof.txt
	rm -f src/yuki_core/libyuki.so src/yuki_core/*.o
	rm -f src/yuki_core/libyuki_rust.so src/yuki_core/libyuki_rust.dylib src/yuki_core/yuki_rust.dll
	rm -rf src/yuki_rust/target

install:
	PYTHONPATH=src python3 -m stdedit.install install

uninstall:
	PYTHONPATH=src python3 -m stdedit.install uninstall

deps:
	PYTHONPATH=src python3 -m stdedit.install deps

deps-fix:
	PYTHONPATH=src python3 -m stdedit.install deps --fix

# Performance benchmarks (requires the native core built).
bench:
	bash scripts/bench.sh
