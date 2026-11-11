/* fw_cluster.c -- the firmware's compute_cluster_ids() as host code.
 *
 * The article compares the clustering of the two regimes on different inputs (the
 * firmware clusters six broadcast neighbours per orb, the server ten reported ones),
 * so that comparison cannot separate a difference in the code from a difference in
 * the input. This program lets tools/cluster_parity_host.py give both routines the
 * same matrices, so that any disagreement comes from the code or the server's floor.
 *
 * The gap-detection, EWMA and flood-fill bodies below are copied verbatim from
 * client/main/hello_world_main.c compute_cluster_ids(). Only the RSSI plumbing
 * (mutex, esp_timer, rssi_matrix staleness) is replaced by stdin input, because
 * that plumbing is what supplies the matrix, not what clusters it.
 *
 * stdin : one frame per line, "n" then n*n raw sym bytes (0-255), whitespace sep
 * stdout: one line per frame, n cluster ids
 */
#include <stdio.h>
#include <stdint.h>
#include <stdbool.h>
#include <string.h>

#define MAX_ORBS 32

static uint8_t smoothed_sym[MAX_ORBS][MAX_ORBS] = {{0}};   /* static, as in firmware */

static int compute_cluster_ids_host(int n, uint8_t raw[MAX_ORBS][MAX_ORBS],
                                    bool known[MAX_ORBS], int cluster_id[MAX_ORBS],
                                    uint8_t out_sym[MAX_ORBS][MAX_ORBS])
{
    uint8_t sym[MAX_ORBS][MAX_ORBS];
    memcpy(sym, raw, sizeof(sym));

    /* --- verbatim: EWMA toward raw with symmetric rounding --- */
    for (int a = 0; a < MAX_ORBS; a++) {
        for (int b = a + 1; b < MAX_ORBS; b++) {
            int prev = smoothed_sym[a][b];
            int rawv = sym[a][b];
            int blend = (prev * 19 + rawv + 10) / 20;
            if (blend < 0) blend = 0;
            if (blend > 255) blend = 255;
            smoothed_sym[a][b] = smoothed_sym[b][a] = (uint8_t)blend;
            sym[a][b] = sym[b][a] = (uint8_t)blend;
        }
    }

    memcpy(out_sym, sym, sizeof(uint8_t) * MAX_ORBS * MAX_ORBS);  /* expose post-EWMA matrix */

    /* --- verbatim: collect pairwise strengths for gap detection --- */
    uint8_t strengths[MAX_ORBS * (MAX_ORBS - 1) / 2];
    int ns = 0;
    for (int a = 0; a < MAX_ORBS; a++) {
        if (!known[a]) continue;
        for (int b = a + 1; b < MAX_ORBS; b++) {
            if (!known[b]) continue;
            if (sym[a][b] > 0) strengths[ns++] = sym[a][b];
        }
    }
    for (int i = 1; i < ns; i++) {
        uint8_t x = strengths[i];
        int j = i;
        while (j > 0 && strengths[j - 1] > x) { strengths[j] = strengths[j - 1]; j--; }
        strengths[j] = x;
    }

    uint8_t cluster_thresh = 230;
    if (ns >= 4) {
        int mid = ns / 2;
        int best_gap = 0;
        for (int i = mid + 1; i < ns; i++) {
            int gap = strengths[i] - strengths[i - 1];
            if (gap > best_gap) {
                best_gap = gap;
                cluster_thresh = (strengths[i - 1] + strengths[i]) / 2;
            }
        }
        if (best_gap <= 5) cluster_thresh = strengths[mid];
    }

    /* --- verbatim: flood fill --- */
    for (int i = 0; i < MAX_ORBS; i++) cluster_id[i] = -1;
    int num_clusters = 0;
    int stack[MAX_ORBS];
    for (int v = 0; v < MAX_ORBS; v++) {
        if (!known[v] || cluster_id[v] >= 0) continue;
        int cid = num_clusters++;
        int top = 0;
        stack[top++] = v;
        while (top > 0) {
            int cur = stack[--top];
            if (cluster_id[cur] >= 0) continue;
            cluster_id[cur] = cid;
            for (int u = 0; u < MAX_ORBS; u++) {
                if (!known[u] || cluster_id[u] >= 0) continue;
                if (sym[cur][u] >= cluster_thresh) {
                    if (top < MAX_ORBS) stack[top++] = u;
                }
            }
        }
    }
    (void)num_clusters;
    return cluster_thresh;
}

int main(void)
{
    int n;
    while (scanf("%d", &n) == 1) {
        static uint8_t raw[MAX_ORBS][MAX_ORBS];
        static bool known[MAX_ORBS];
        memset(raw, 0, sizeof(raw));
        memset(known, 0, sizeof(known));
        for (int i = 0; i < n; i++) known[i] = true;
        for (int i = 0; i < n; i++)
            for (int j = 0; j < n; j++) { int v; if (scanf("%d", &v) != 1) return 1; raw[i][j] = (uint8_t)v; }
        int cid[MAX_ORBS];
        static uint8_t sm[MAX_ORBS][MAX_ORBS];
        int thr = compute_cluster_ids_host(n, raw, known, cid, sm);
        printf("%d", thr);
        for (int i = 0; i < n; i++) printf(" %d", cid[i]);
        /* post-EWMA upper triangle, so the server side can be driven by the
           SAME smoothed matrix rather than the raw one */
        for (int i = 0; i < n; i++)
            for (int j = i + 1; j < n; j++) printf(" %d", sm[i][j]);
        printf("\n");
        fflush(stdout);
    }
    return 0;
}
