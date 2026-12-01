# Builds graph-draw's Typst package (research program 5.4).
#
#   make            graph-draw/graph_draw.wasm: the Rust core as a Typst plugin
#   make install    the package as @local/graph-draw:0.1.0
#   make test
#
# The plugin is the core built for wasm32-unknown-unknown with the `typst` feature: it speaks
# Typst's plugin protocol directly, so no wasm-bindgen or WASI stubs are needed.

TYPST ?= typst
VERSION := $(shell sed -n 's/^version = "\(.*\)"/\1/p' graph-draw/typst.toml)
PACKAGES ?= $(shell $(TYPST) info 2>/dev/null | sed -n 's/^ *Package path *//p')
DEST := $(PACKAGES)/local/graph-draw/$(VERSION)

WASM := ../rust/target/typst/wasm32-unknown-unknown/release/graph_draw_core.wasm
PLUGIN := graph-draw/graph_draw.wasm

all: $(PLUGIN)

$(WASM): $(wildcard ../rust/src/*.rs) ../rust/Cargo.toml
	cd ../rust && cargo build --release --lib --target wasm32-unknown-unknown --features typst \
	  --target-dir target/typst

$(PLUGIN): $(WASM)
	cp $< $@

install: $(PLUGIN)
	@test -n "$(PACKAGES)" || { echo "can't find Typst's package path; set PACKAGES"; exit 1; }
	mkdir -p $(DEST)
	cp graph-draw/typst.toml graph-draw/lib.typ graph-draw/README.md graph-draw/LICENSE $(PLUGIN) $(DEST)/

uninstall:
	rm -rf $(DEST)

test: $(PLUGIN)
	cd .. && uv run --no-sync python typst/test/run.py

clean:
	rm -f $(PLUGIN)
	rm -rf test/.out

.PHONY: all install uninstall test clean
