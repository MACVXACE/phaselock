CC      ?= cc
SRC     := src/kernel/pl_agc.c src/kernel/pl_dsp.c src/kernel/pl_cordic.c src/kernel/pl_ar.c src/kernel/pl_kernel.c src/kernel/pl_gate.c
HDR     := $(wildcard src/kernel/*.h)
WARN    := -Wall -Wextra -Wconversion -Werror
CFLAGS  := -O2 -std=c11 $(WARN)
SANFLAGS:= -O1 -g -std=c11 $(WARN) -fsanitize=address,undefined -fno-sanitize-recover=undefined -ftrapv -fno-omit-frame-pointer
PY      := .venv/bin/python
TESTS   := test_stages test_kernel
LIB     := build/libphaselock.dylib

.PHONY: lib test bench wasm cfgs check-src clean check
lib: $(LIB)
$(LIB): $(SRC) $(HDR)
	@mkdir -p build
	$(CC) $(CFLAGS) -fPIC -dynamiclib -o $@ $(SRC)

cfgs:
	@mkdir -p build
	$(PY) tests/gen_cfg.py

check-src:
	@for f in src/kernel/*.c src/kernel/*.h; do $(CC) -fpreprocessed -dD -E -P $$f 2>/dev/null; done | \
	  grep -nwE 'malloc|calloc|realloc|free|float|double' && { echo "T10: forbidden token in src/kernel (comments excluded)"; exit 1; } || echo "T10 grep: ok"

build/%.san: tests/c/%.c $(SRC) $(HDR) tests/c/pl_test.h
	@mkdir -p build
	$(CC) $(SANFLAGS) -o $@ $< $(SRC) -lm
build/%.rel: tests/c/%.c $(SRC) $(HDR) tests/c/pl_test.h
	@mkdir -p build
	$(CC) $(CFLAGS) -o $@ $< $(SRC) -lm

test: check-src cfgs $(foreach t,$(TESTS),build/$(t).san build/$(t).rel)
	@set -e; for t in $(TESTS); do echo "== $$t (ASan+UBSan+ftrapv)"; ./build/$$t.san; echo "== $$t (release)"; ./build/$$t.rel; done

# check: everything CI needs (C tests + Python/WASM bit-exactness)
check: test $(LIB) build/golden_tool wasm
	$(PY) -m pytest tests/kernel -q

bench: $(LIB) cfgs
	$(CC) $(CFLAGS) -o build/bench_kernel benchmarks/bench_kernel.c $(SRC) -lm
	$(PY) benchmarks/run_kernel_bench.py

WASM_EXPORTS := _pl_state_size,_pl_init,_pl_reset,_pl_process_block,_pl_get_probe,_pl_notify_fire,_pl_gate_init,_pl_gate_step,_pl_gate_label,_malloc,_free
wasm: build/phaselock.mjs
build/phaselock.mjs: $(SRC) $(HDR)
	@mkdir -p build
	emcc -O2 -std=c11 -sMODULARIZE=1 -sEXPORT_ES6=1 -sALLOW_MEMORY_GROWTH=0 -sENVIRONMENT=node,web \
	  -sEXPORTED_FUNCTIONS=$(WASM_EXPORTS) -sEXPORTED_RUNTIME_METHODS=HEAPU8,HEAP32,HEAPU16,HEAP16 -o $@ $(SRC)

clean:
	rm -rf build/*.san build/*.rel build/*.dylib build/phaselock.* build/golden_tool build/*.dSYM

build/golden_tool: tests/c/golden_tool.c $(SRC) $(HDR)
	@mkdir -p build
	$(CC) $(CFLAGS) -o $@ tests/c/golden_tool.c $(SRC)
