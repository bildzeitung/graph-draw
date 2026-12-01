# Builds graph-draw's Graphviz layout plugin (research program 5.6).
#
#   make                  libgvplugin_graphdraw.so.8, against the Graphviz pkg-config finds
#   make install          into Graphviz's plugin directory, then `dot -c` registers it
#   make test
#
# GRAPHVIZ=prefix uses a Graphviz installed there (its lib/pkgconfig). The Rust core is built
# as a static library by cargo in ../rust, so the plugin needs nothing beyond Graphviz.

GRAPHVIZ ?=
ifneq ($(GRAPHVIZ),)
PKG_CONFIG := PKG_CONFIG_PATH=$(GRAPHVIZ)/lib/pkgconfig:$(PKG_CONFIG_PATH) pkg-config
DOT := $(GRAPHVIZ)/bin/dot
else
PKG_CONFIG := pkg-config
DOT := dot
endif

CC ?= cc
CFLAGS ?= -O2 -g -Wall -Wextra
GV_CFLAGS := $(shell $(PKG_CONFIG) --cflags libgvc)
GV_LIBS := $(shell $(PKG_CONFIG) --libs libgvc)
GV_LIBDIR := $(shell $(PKG_CONFIG) --variable=libdir libgvc)
GV_PLUGINS := $(shell $(PKG_CONFIG) --variable=plugins libgvc)
PLUGIN_DIR ?= $(GV_LIBDIR)/graphviz

CORE := ../rust/target/release/libgraph_draw_core.a
LIB := libgvplugin_graphdraw.so.$(GV_PLUGINS)

all: $(LIB)

$(CORE): $(wildcard ../rust/src/*.rs) ../rust/Cargo.toml
	cd ../rust && cargo build --release

# Only the plugin's library record is exported; the core's symbols stay inside.
$(LIB): gvplugin_graphdraw.c exports.map $(CORE)
	$(CC) $(CFLAGS) -fPIC -fvisibility=hidden -shared -I../rust/include $(GV_CFLAGS) \
	  -o $@ gvplugin_graphdraw.c $(CORE) $(GV_LIBS) -lm -lpthread -ldl \
	  -Wl,--version-script=exports.map -Wl,-soname,$(LIB)

install: $(LIB)
	install -m 755 $(LIB) $(PLUGIN_DIR)/$(LIB)
	$(DOT) -c

uninstall:
	rm -f $(PLUGIN_DIR)/$(LIB)
	$(DOT) -c

test: install
	DOT=$(DOT) sh test.sh

clean:
	rm -f libgvplugin_graphdraw.so.*

.PHONY: all install uninstall test clean
