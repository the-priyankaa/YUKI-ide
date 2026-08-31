# make file
.PHONY: run test test-c build-c proof clean install uninstall deps deps-fix bench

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

proof:
	bash scripts/deps-proof.sh

clean:
	find . -name '__pycache__' -type d -exec rm -rf {} + 2>/dev/null || true
	rm -f deps-proof.txt scripts/deps-proof.txt
	rm -f src/yuki_core/libyuki.so src/yuki_core/*.o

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
