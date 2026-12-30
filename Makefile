CC      ?= cc
SRC     := src/kernel/pl_agc.c src/kernel/pl_dsp.c src/kernel/pl_cordic.c src/kernel/pl_ar.c src/kernel/pl_kernel.c src/kernel/pl_gate.c
HDR     := $(wildcard src/kernel/*.h)
WARN    := -Wall -Wextra -Wconversion -Werror
CFLAGS  := -O2 -std=c11 $(WARN)
SANFLAGS:= -O1 -g -std=c11 $(WARN) -fsanitize=address,undefined -fno-sanitize-recover=undefined -ftrapv -fno-omit-frame-pointer
# glibc hides M_PI and M_E under -std=c11; the C tests use both, the kernel uses neither.
TESTDEFS:= -D_DEFAULT_SOURCE
PY      := .venv/bin/python
TESTS   := test_stages test_kernel
LIB     := build/libphaselock.dylib

.PHONY: lib test bench bench-real wasm cfgs check-src clean check check-all web web-data web-test web-serve
lib: $(LIB)
$(LIB): $(SRC) $(HDR)
	@mkdir -p build
	$(CC) $(CFLAGS) -fPIC -shared -o $@ $(SRC)

cfgs:
	@mkdir -p build
	$(PY) tests/gen_cfg.py

check-src:
	@for f in src/kernel/*.c src/kernel/*.h; do $(CC) -fpreprocessed -dD -E -P $$f 2>/dev/null; done | \
	  grep -nwE 'malloc|calloc|realloc|free|float|double' && { echo "T10: forbidden token in src/kernel (comments excluded)"; exit 1; } || echo "T10 grep: ok"

build/%.san: tests/c/%.c $(SRC) $(HDR) tests/c/pl_test.h
	@mkdir -p build
	$(CC) $(SANFLAGS) $(TESTDEFS) -o $@ $< $(SRC) -lm
build/%.rel: tests/c/%.c $(SRC) $(HDR) tests/c/pl_test.h
	@mkdir -p build
	$(CC) $(CFLAGS) $(TESTDEFS) -o $@ $< $(SRC) -lm

test: check-src cfgs $(foreach t,$(TESTS),build/$(t).san build/$(t).rel)
	@set -e; for t in $(TESTS); do echo "== $$t (ASan+UBSan+ftrapv)"; ./build/$$t.san; echo "== $$t (release)"; ./build/$$t.rel; done

# check: everything CI needs (C tests + Python/WASM bit-exactness)
check: test $(LIB) build/golden_tool wasm
	$(PY) -m pytest tests/kernel -q

# check-all: check + the whole Python suite (T14 equal-treatment gate, T15 leakage, T16 baselines, stats ...) + T9 fidelity on real dev
# EEG (benchmarks/run_t9.py exits non-zero if the frozen config fails the SPEC 3.4 median-over-subjects rule). Reads dev data only.
check-all: check
	$(PY) -m pytest tests -q
	$(PY) benchmarks/run_t9.py

bench: $(LIB) cfgs
	$(CC) $(CFLAGS) -o build/bench_kernel benchmarks/bench_kernel.c $(SRC) -lm
	$(PY) benchmarks/run_kernel_bench.py

# T12 on real dev EEG with the frozen config (needs a clean tree for the record to be citable)
bench-real: $(LIB) cfgs
	$(CC) $(CFLAGS) -o build/bench_kernel benchmarks/bench_kernel.c $(SRC) -lm
	$(PY) benchmarks/run_kernel_bench.py --real

WASM_EXPORTS := _pl_state_size,_pl_init,_pl_reset,_pl_process_block,_pl_get_probe,_pl_notify_fire,_pl_gate_init,_pl_gate_step,_pl_gate_label,_malloc,_free
wasm: build/phaselock.mjs
build/phaselock.mjs: $(SRC) $(HDR)
	@mkdir -p build
	emcc -O2 -std=c11 -sMODULARIZE=1 -sEXPORT_ES6=1 -sALLOW_MEMORY_GROWTH=0 -sENVIRONMENT=node,web \
	  -sEXPORTED_FUNCTIONS=$(WASM_EXPORTS) -sEXPORTED_RUNTIME_METHODS=HEAPU8,HEAP32,HEAPU16,HEAP16 -o $@ $(SRC)

# ---- Gate 4 workbench (web/) ----
# web: copy the WASM build next to the page and record the kernel build info. web-data: the deterministic export
# (touches ONE test subject through data.load_reduced, action demo_export; see benchmarks/export_demo.py).
web: build/phaselock.mjs
	@mkdir -p web/wasm web/data
	cp build/phaselock.mjs build/phaselock.wasm web/wasm/
	$(PY) benchmarks/export_demo.py --build-info
web-data:
	$(PY) benchmarks/export_demo.py
web-test: $(LIB) web
	node --test tests/web/*.test.mjs
web-serve: web
	cd web && python3 -m http.server 8000

clean:
	rm -rf build/*.san build/*.rel build/*.dylib build/phaselock.* build/golden_tool build/*.dSYM

build/golden_tool: tests/c/golden_tool.c $(SRC) $(HDR)
	@mkdir -p build
	$(CC) $(CFLAGS) -o $@ tests/c/golden_tool.c $(SRC)
