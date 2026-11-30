/* A C caller: lay out a labelled 4-cycle with a tail, as boxes, with the diagram preset.
 *
 *   cargo build --release
 *   cc examples/layout.c -Iinclude target/release/libgraph_draw_core.a -lm -lpthread -ldl -o target/layout
 *   target/layout
 */
#include <stdio.h>

#include "graph_draw.h"

int main(void) {
    const uint32_t edges[] = {0, 1, 1, 2, 2, 3, 3, 0, 3, 4};
    const double sizes[] = {1.2, 0.5, 0.8, 0.5, 1.6, 0.5, 1.0, 0.5, 0.9, 0.5};
    double pos[10];
    char error[256];
    int code = gd_layout(5, edges, 5, sizes, "{\"preset\": \"diagram\", \"seed\": 1}", pos, error, sizeof error);
    if (code != 0) {
        fprintf(stderr, "error %d: %s\n", code, error);
        return 1;
    }
    for (int v = 0; v < 5; v++) printf("%d %.4f %.4f\n", v, pos[2 * v], pos[2 * v + 1]);
    const uint32_t loop[] = {0, 0};
    code = gd_layout(2, loop, 1, NULL, NULL, pos, error, sizeof error);
    printf("self-loop: code %d, %s\n", code, error);
    return 0;
}
