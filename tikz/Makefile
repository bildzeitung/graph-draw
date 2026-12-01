# Builds graph-draw's TikZ graph drawing library (research program 5.5).
#
#   make            pgf/gd/graphdraw/libgraph_draw_core.so: the Rust core, for the ffi backend
#   make install    the library into TEXMFHOME, beside pgf's own graph drawing libraries
#   make test
#
# The ffi backend needs lualatex --shell-escape; without it the library runs its Lua port.

TEXMFHOME ?= $(shell kpsewhich -var-value TEXMFHOME)
DEST := $(TEXMFHOME)/tex/generic/pgf/graphdrawing/lua/pgf/gd/graphdraw
UNAME := $(shell uname -s)
ifeq ($(UNAME),Darwin)
CORE_NAME := libgraph_draw_core.dylib
else
CORE_NAME := libgraph_draw_core.so
endif
CORE := ../rust/target/release/$(CORE_NAME)
LIB := pgf/gd/graphdraw/$(CORE_NAME)

all: $(LIB)

$(CORE): $(wildcard ../rust/src/*.rs) ../rust/Cargo.toml
	cd ../rust && cargo build --release --lib

$(LIB): $(CORE)
	cp $< $@

install: $(LIB)
	mkdir -p $(DEST)
	cp -r pgf/gd/graphdraw/* $(DEST)/

uninstall:
	rm -rf $(DEST)

test: $(LIB)
	cd .. && uv run --no-sync python tikz/test/run.py

clean:
	rm -f $(LIB)
	rm -rf test/.out

.PHONY: all install uninstall test clean
