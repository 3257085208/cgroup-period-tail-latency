/* Continuous runnable CPU gap microbenchmark for Linux cgroup v2 quota periods & cpu.max.burst.
 * Zero external dependencies; POSIX/Linux C11 only.
 * Measures wall gaps between ~2-5 us busy-loop ticks over CLOCK_MONOTONIC.
 */
#define _POSIX_C_SOURCE 200809L
#include <errno.h>
#include <inttypes.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

static inline uint64_t mono_ns(void) {
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return (uint64_t)ts.tv_sec * 1000000000ULL + (uint64_t)ts.tv_nsec;
}

static inline uint64_t cpu_ns(void) {
    struct timespec ts;
    clock_gettime(CLOCK_PROCESS_CPUTIME_ID, &ts);
    return (uint64_t)ts.tv_sec * 1000000000ULL + (uint64_t)ts.tv_nsec;
}

static int cmp_u64(const void *a, const void *b) {
    uint64_t va = *(const uint64_t *)a;
    uint64_t vb = *(const uint64_t *)b;
    return (va > vb) - (va < vb);
}

static uint64_t spin_batch(uint64_t iters, volatile uint64_t *sink) {
    uint64_t x = *sink ^ 0x9e3779b97f4a7c15ULL;
    for (uint64_t i = 0; i < iters; ++i) {
        x ^= x << 13;
        x ^= x >> 7;
        x ^= x << 17;
        x += 0x517cc1b727220a95ULL;
    }
    *sink = x;
    return x;
}

static void usage(const char *prog) {
    fprintf(stderr, "Usage: %s [--warmup-ms N] [--run-ms N] [--thresh-us N] [--gaps-csv PATH]\n", prog);
}

int main(int argc, char **argv) {
    uint64_t warmup_ms = 2000;
    uint64_t run_ms = 10000;
    uint64_t thresh_us = 200;
    const char *gaps_csv = NULL;

    for (int i = 1; i < argc; ++i) {
        if (strcmp(argv[i], "--warmup-ms") == 0 && i + 1 < argc) {
            warmup_ms = strtoull(argv[++i], NULL, 10);
        } else if (strcmp(argv[i], "--run-ms") == 0 && i + 1 < argc) {
            run_ms = strtoull(argv[++i], NULL, 10);
        } else if (strcmp(argv[i], "--thresh-us") == 0 && i + 1 < argc) {
            thresh_us = strtoull(argv[++i], NULL, 10);
        } else if (strcmp(argv[i], "--gaps-csv") == 0 && i + 1 < argc) {
            gaps_csv = argv[++i];
        } else {
            usage(argv[0]);
            return 2;
        }
    }

    volatile uint64_t sink = 0x123456789abcdef0ULL;

    /* Calibrate batch size so each busy step takes ~3 us on the host CPU. */
    uint64_t batch_iters = 512;
    for (int probe = 0; probe < 5; ++probe) {
        uint64_t t0 = mono_ns();
        spin_batch(batch_iters * 256, &sink);
        uint64_t dt = mono_ns() - t0;
        if (dt == 0) {
            batch_iters *= 4;
            continue;
        }
        /* Target 3000 ns per batch */
        double per_batch_ns = (double)dt / 256.0;
        uint64_t next = (uint64_t)((double)batch_iters * (3000.0 / per_batch_ns));
        if (next < 64) next = 64;
        if (next > 65536) next = 65536;
        batch_iters = next;
    }

    uint64_t warm_end = mono_ns() + warmup_ms * 1000000ULL;
    while (mono_ns() < warm_end) {
        spin_batch(batch_iters, &sink);
    }

    size_t cap = 16384;
    size_t n_gaps = 0;
    uint64_t *gap_ts = malloc(cap * sizeof(uint64_t));
    uint64_t *gap_ns = malloc(cap * sizeof(uint64_t));
    if (!gap_ts || !gap_ns) {
        fprintf(stderr, "oom\n");
        return 1;
    }

    uint64_t thresh_ns = thresh_us * 1000ULL;
    uint64_t start_wall = mono_ns();
    uint64_t start_cpu = cpu_ns();
    uint64_t run_end = start_wall + run_ms * 1000000ULL;
    uint64_t prev = start_wall;
    uint64_t batches = 0;
    uint64_t ge_1ms = 0, ge_2ms = 0, ge_5ms = 0, ge_10ms = 0, ge_20ms = 0, ge_50ms = 0;
    uint64_t max_gap_ns = 0;

    while (1) {
        spin_batch(batch_iters, &sink);
        uint64_t cur = mono_ns();
        uint64_t dt = cur - prev;
        batches++;
        if (dt >= thresh_ns) {
            if (dt > max_gap_ns) max_gap_ns = dt;
            if (dt >= 1000000ULL) ge_1ms++;
            if (dt >= 2000000ULL) ge_2ms++;
            if (dt >= 5000000ULL) ge_5ms++;
            if (dt >= 10000000ULL) ge_10ms++;
            if (dt >= 20000000ULL) ge_20ms++;
            if (dt >= 50000000ULL) ge_50ms++;
            if (n_gaps == cap) {
                if (cap < 2000000U) {
                    cap *= 2;
                    uint64_t *nts = realloc(gap_ts, cap * sizeof(uint64_t));
                    uint64_t *nns = realloc(gap_ns, cap * sizeof(uint64_t));
                    if (nts && nns) {
                        gap_ts = nts;
                        gap_ns = nns;
                    }
                }
            }
            if (n_gaps < cap) {
                gap_ts[n_gaps] = cur - start_wall;
                gap_ns[n_gaps] = dt;
                n_gaps++;
            }
        }
        prev = cur;
        if (cur >= run_end) break;
    }

    uint64_t end_wall = prev;
    uint64_t end_cpu = cpu_ns();
    uint64_t wall_ns = end_wall - start_wall;
    uint64_t used_cpu_ns = end_cpu - start_cpu;

    if (gaps_csv) {
        FILE *fp = fopen(gaps_csv, "w");
        if (!fp) {
            fprintf(stderr, "open %s failed: %s\n", gaps_csv, strerror(errno));
            free(gap_ts);
            free(gap_ns);
            return 1;
        }
        fprintf(fp, "t_rel_ns,gap_ns\n");
        for (size_t i = 0; i < n_gaps; ++i) {
            fprintf(fp, "%" PRIu64 ",%" PRIu64 "\n", gap_ts[i], gap_ns[i]);
        }
        fclose(fp);
    }

    double p50_ms = 0.0, p95_ms = 0.0, p99_ms = 0.0;
    if (n_gaps > 0) {
        qsort(gap_ns, n_gaps, sizeof(uint64_t), cmp_u64);
        p50_ms = (double)gap_ns[(n_gaps - 1) * 50 / 100] / 1e6;
        p95_ms = (double)gap_ns[(n_gaps - 1) * 95 / 100] / 1e6;
        p99_ms = (double)gap_ns[(n_gaps - 1) * 99 / 100] / 1e6;
    }

    printf("{\"batch_iters\": %" PRIu64 ", \"batches\": %" PRIu64 ", \"iters\": %" PRIu64
           ", \"wall_ns\": %" PRIu64 ", \"cpu_ns\": %" PRIu64 ", \"cpu_ratio\": %.6f"
           ", \"throughput_mops\": %.4f, \"thresh_us\": %" PRIu64 ", \"n_gaps\": %zu"
           ", \"max_gap_ms\": %.4f, \"gap_p50_ms\": %.4f, \"gap_p95_ms\": %.4f, \"gap_p99_ms\": %.4f"
           ", \"ge_1ms\": %" PRIu64 ", \"ge_2ms\": %" PRIu64 ", \"ge_5ms\": %" PRIu64
           ", \"ge_10ms\": %" PRIu64 ", \"ge_20ms\": %" PRIu64 ", \"ge_50ms\": %" PRIu64
           ", \"sink\": %" PRIu64 "}\n",
           batch_iters, batches, batches * batch_iters, wall_ns, used_cpu_ns,
           wall_ns > 0 ? (double)used_cpu_ns / (double)wall_ns : 0.0,
           wall_ns > 0 ? (double)(batches * batch_iters) / ((double)wall_ns / 1e3) : 0.0,
           thresh_us, n_gaps, (double)max_gap_ns / 1e6, p50_ms, p95_ms, p99_ms,
           ge_1ms, ge_2ms, ge_5ms, ge_10ms, ge_20ms, ge_50ms, (uint64_t)sink);

    free(gap_ts);
    free(gap_ns);
    return 0;
}
