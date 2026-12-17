/* Continuous runnable CPU gap, kernel effective burst, and controlled impulse worker.
 * Zero external dependencies; POSIX/Linux C11 only.
 * Modes:
 *   continuous (default): calibrate ~3 us busy step, measure wall gaps >= thresh-us.
 *   burst_probe: run light sub-quota trickle per 5 ms period to build burst bank, then continuous spin.
 *   oneshot: optionally burn --pre-work-us, then run exact calibrated --work-us CPU burst and report wall_ns.
 */
#define _POSIX_C_SOURCE 200809L
#include <errno.h>
#include <inttypes.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <unistd.h>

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

static void sleep_us(uint64_t us) {
    if (us == 0) return;
    struct timespec req;
    req.tv_sec = (time_t)(us / 1000000ULL);
    req.tv_nsec = (long)((us % 1000000ULL) * 1000ULL);
    while (nanosleep(&req, &req) == -1 && errno == EINTR) {
    }
}

static uint64_t calibrate_3us_iters(volatile uint64_t *sink) {
    uint64_t batch_iters = 512;
    for (int probe = 0; probe < 5; ++probe) {
        uint64_t t0 = mono_ns();
        spin_batch(batch_iters * 256, sink);
        uint64_t dt = mono_ns() - t0;
        if (dt == 0) {
            batch_iters *= 4;
            continue;
        }
        double per_batch_ns = (double)dt / 256.0;
        uint64_t next = (uint64_t)((double)batch_iters * (3000.0 / per_batch_ns));
        if (next < 64) next = 64;
        if (next > 65536) next = 65536;
        batch_iters = next;
    }
    return batch_iters;
}

static void spin_for_cpu_us(uint64_t target_cpu_us, volatile uint64_t *sink) {
    if (target_cpu_us == 0) return;
    uint64_t target_ns = target_cpu_us * 1000ULL;
    uint64_t start_c = cpu_ns();
    while ((cpu_ns() - start_c) < target_ns) {
        spin_batch(256, sink);
    }
}

static void usage(const char *prog) {
    fprintf(stderr,
            "Usage: %s [--mode continuous|burst_probe|oneshot|impulse] "
            "[--warmup-ms N] [--run-ms N] [--thresh-us N] [--gaps-csv PATH] "
            "[--trickle-ms N] [--trickle-us N] [--trickle-period-us N] "
            "[--pre-work-us N] [--work-us N] [--quota-us N] [--period-us N] "
            "[--phase-sleep-us N] [--repeats N]\n",
            prog);
}

int main(int argc, char **argv) {
    const char *mode = "continuous";
    uint64_t warmup_ms = 2000;
    uint64_t run_ms = 10000;
    uint64_t thresh_us = 200;
    const char *gaps_csv = NULL;
    uint64_t trickle_ms = 150;
    uint64_t trickle_us = 400;
    uint64_t trickle_period_us = 5000;
    uint64_t pre_work_us = 0;
    uint64_t work_us = 20000;
    uint64_t quota_us = 5100;
    uint64_t period_us = 10000;
    uint64_t phase_sleep_us = 0;
    uint64_t repeats = 5;

    for (int i = 1; i < argc; ++i) {
        if (strcmp(argv[i], "--mode") == 0 && i + 1 < argc) {
            mode = argv[++i];
        } else if (strcmp(argv[i], "--warmup-ms") == 0 && i + 1 < argc) {
            warmup_ms = strtoull(argv[++i], NULL, 10);
        } else if (strcmp(argv[i], "--run-ms") == 0 && i + 1 < argc) {
            run_ms = strtoull(argv[++i], NULL, 10);
        } else if (strcmp(argv[i], "--thresh-us") == 0 && i + 1 < argc) {
            thresh_us = strtoull(argv[++i], NULL, 10);
        } else if (strcmp(argv[i], "--gaps-csv") == 0 && i + 1 < argc) {
            gaps_csv = argv[++i];
        } else if (strcmp(argv[i], "--trickle-ms") == 0 && i + 1 < argc) {
            trickle_ms = strtoull(argv[++i], NULL, 10);
        } else if (strcmp(argv[i], "--trickle-us") == 0 && i + 1 < argc) {
            trickle_us = strtoull(argv[++i], NULL, 10);
        } else if (strcmp(argv[i], "--trickle-period-us") == 0 && i + 1 < argc) {
            trickle_period_us = strtoull(argv[++i], NULL, 10);
        } else if (strcmp(argv[i], "--pre-work-us") == 0 && i + 1 < argc) {
            pre_work_us = strtoull(argv[++i], NULL, 10);
        } else if (strcmp(argv[i], "--work-us") == 0 && i + 1 < argc) {
            work_us = strtoull(argv[++i], NULL, 10);
        } else if (strcmp(argv[i], "--quota-us") == 0 && i + 1 < argc) {
            quota_us = strtoull(argv[++i], NULL, 10);
        } else if (strcmp(argv[i], "--period-us") == 0 && i + 1 < argc) {
            period_us = strtoull(argv[++i], NULL, 10);
        } else if (strcmp(argv[i], "--phase-sleep-us") == 0 && i + 1 < argc) {
            phase_sleep_us = strtoull(argv[++i], NULL, 10);
        } else if (strcmp(argv[i], "--repeats") == 0 && i + 1 < argc) {
            repeats = strtoull(argv[++i], NULL, 10);
            if (repeats < 1) repeats = 1;
            if (repeats > 32) repeats = 32;
        } else {
            usage(argv[0]);
            return 2;
        }
    }

    volatile uint64_t sink = 0x123456789abcdef0ULL;

    if (strcmp(mode, "oneshot") == 0) {
        if (pre_work_us > 0) {
            spin_for_cpu_us(pre_work_us, &sink);
        }
        uint64_t w0 = mono_ns();
        uint64_t c0 = cpu_ns();
        spin_for_cpu_us(work_us, &sink);
        uint64_t w1 = mono_ns();
        uint64_t c1 = cpu_ns();
        printf("{\"mode\": \"oneshot\", \"pre_work_us\": %" PRIu64 ", \"work_us\": %" PRIu64
               ", \"wall_ns\": %" PRIu64 ", \"cpu_ns\": %" PRIu64 ", \"sink\": %" PRIu64 "}\n",
               pre_work_us, work_us, w1 - w0, c1 - c0, (uint64_t)sink);
        return 0;
    }

    if (strcmp(mode, "impulse") == 0) {
        /* Synchronize each repeat to the kernel quota replenishment edge by waiting for throttle wakeup,
         * unless quota >= period (unthrottled). */
        uint64_t batch_iters = calibrate_3us_iters(&sink);
        uint64_t sync_timeout_ns = (period_us > 0 ? period_us * 4000ULL : 200000000ULL) + 50000000ULL;
        printf("{\"mode\": \"impulse\", \"quota_us\": %" PRIu64 ", \"period_us\": %" PRIu64
               ", \"phase_sleep_us\": %" PRIu64 ", \"pre_work_us\": %" PRIu64 ", \"work_us\": %" PRIu64
               ", \"trials\": [",
               quota_us, period_us, phase_sleep_us, pre_work_us, work_us);
        for (uint64_t rep = 0; rep < repeats; ++rep) {
            int synced = 0;
            if (quota_us > 0 && quota_us < period_us) {
                /* Wait past one idle period first, then spin until >= 0.45 ms stall detects refill tick */
                uint64_t s0 = mono_ns();
                uint64_t prev = s0;
                while ((prev - s0) < sync_timeout_ns) {
                    spin_batch(batch_iters, &sink);
                    uint64_t cur = mono_ns();
                    if ((cur - prev) >= 450000ULL) {
                        synced = 1;
                        break;
                    }
                    prev = cur;
                }
            }
            if (phase_sleep_us > 0) {
                sleep_us(phase_sleep_us);
            }
            if (pre_work_us > 0) {
                spin_for_cpu_us(pre_work_us, &sink);
            }
            uint64_t w0 = mono_ns();
            uint64_t c0 = cpu_ns();
            spin_for_cpu_us(work_us, &sink);
            uint64_t w1 = mono_ns();
            uint64_t c1 = cpu_ns();
            /* Sleep cleanly across >= 1 full period before next repeat */
            sleep_us(period_us > 0 ? period_us + 2000ULL : 10000ULL);
            printf("%s{\"rep\": %" PRIu64 ", \"synced\": %d, \"wall_ns\": %" PRIu64 ", \"cpu_ns\": %" PRIu64 "}",
                   rep > 0 ? ", " : "", rep, synced, w1 - w0, c1 - c0);
        }
        printf("], \"sink\": %" PRIu64 "}\n", (uint64_t)sink);
        return 0;
    }

    if (strcmp(mode, "burst_probe") == 0) {
        /* Phase 1: trickle low CPU fraction every period so cgroup timer stays active and accumulates burst buffer */
        uint64_t trickle_iters = (trickle_ms * 1000ULL) / (trickle_period_us > 0 ? trickle_period_us : 5000ULL);
        for (uint64_t p = 0; p < trickle_iters; ++p) {
            uint64_t pt0 = mono_ns();
            spin_for_cpu_us(trickle_us, &sink);
            uint64_t elapsed_us = (mono_ns() - pt0) / 1000ULL;
            if (elapsed_us < trickle_period_us) {
                sleep_us(trickle_period_us - elapsed_us);
            }
        }
        /* Wait briefly before continuous spin to isolate Phase 2 onset */
        uint64_t batch_iters = calibrate_3us_iters(&sink);
        uint64_t start_wall = mono_ns();
        uint64_t start_cpu = cpu_ns();
        uint64_t spin_end = start_wall + run_ms * 1000000ULL;
        uint64_t prev = start_wall;
        uint64_t first_stall_rel_ns = 0;
        uint64_t first_stall_cpu_ns = 0;
        uint64_t first_stall_gap_ns = 0;
        uint64_t max_gap_ns = 0;
        while (1) {
            spin_batch(batch_iters, &sink);
            uint64_t cur = mono_ns();
            uint64_t dt = cur - prev;
            if (dt > max_gap_ns) max_gap_ns = dt;
            if (first_stall_rel_ns == 0 && dt >= 500000ULL) { /* >= 0.5 ms stall marks first throttle */
                first_stall_rel_ns = prev - start_wall;
                first_stall_cpu_ns = cpu_ns() - start_cpu;
                first_stall_gap_ns = dt;
            }
            prev = cur;
            if (cur >= spin_end) break;
        }
        uint64_t wall_ns = prev - start_wall;
        uint64_t used_cpu_ns = cpu_ns() - start_cpu;
        printf("{\"mode\": \"burst_probe\", \"wall_ns\": %" PRIu64 ", \"cpu_ns\": %" PRIu64
               ", \"first_stall_rel_ns\": %" PRIu64 ", \"first_stall_cpu_ns\": %" PRIu64
               ", \"first_stall_gap_ns\": %" PRIu64 ", \"max_gap_ms\": %.4f, \"sink\": %" PRIu64 "}\n",
               wall_ns, used_cpu_ns, first_stall_rel_ns, first_stall_cpu_ns, first_stall_gap_ns,
               (double)max_gap_ns / 1e6, (uint64_t)sink);
        return 0;
    }

    if (strcmp(mode, "continuous") != 0) {
        usage(argv[0]);
        return 2;
    }

    uint64_t batch_iters = calibrate_3us_iters(&sink);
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
