/* Minimal dependency-free epoll HTTP/1.1 Keep-Alive microservice (SHA-256 + optional RAM arena).
 * Supports --unix PATH or --tcp PORT, persistent keep-alive + HTTP pipelining,
 * POST /compute (parses Content-Length and JSON fields "id", "rounds", "mem_touches"), GET /healthz.
 * Setting --mem-kb > 0 allocates an initialized RAM arena to stress cache-line/DRAM memory access
 * alongside CPU compute (mixed memory/CPU workload for R2-2 evaluation).
 */
#define _POSIX_C_SOURCE 200809L
#include <arpa/inet.h>
#include <errno.h>
#include <fcntl.h>
#include <netinet/in.h>
#include <netinet/tcp.h>
#include <signal.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/epoll.h>
#include <sys/socket.h>
#include <sys/un.h>
#include <unistd.h>

#define MAX_EVENTS 64
#define INIT_BUF_CAP 8192
#define MAX_ROUNDS 200000
#define MAX_MEM_KB 65536
#define MAX_TOUCHES 50000

static volatile sig_atomic_t g_stop = 0;
static uint64_t *g_arena = NULL;
static size_t g_arena_words = 0;

static void on_sig(int sig) {
    (void)sig;
    g_stop = 1;
}

/* RFC 6234 SHA-256 over a single 64-byte block update loop (self-contained, no OpenSSL). */
static const uint32_t K256[64] = {
    0x428a2f98U, 0x71374491U, 0xb5c0fbcfU, 0xe9b5dba5U, 0x3956c25bU, 0x59f111f1U, 0x923f82a4U, 0xab1c5ed5U,
    0xd807aa98U, 0x12835b01U, 0x243185beU, 0x550c7dc3U, 0x72be5d74U, 0x80deb1feU, 0x9bdc06a7U, 0xc19bf174U,
    0xe49b69c1U, 0xefbe4786U, 0x0fc19dc6U, 0x240ca1ccU, 0x2de92c6fU, 0x4a7484aaU, 0x5cb0a9dcU, 0x76f988daU,
    0x983e5152U, 0xa831c66dU, 0xb00327c8U, 0xbf597fc7U, 0xc6e00bf3U, 0xd5a79147U, 0x06ca6351U, 0x14292967U,
    0x27b70a85U, 0x2e1b2138U, 0x4d2c6dfcU, 0x53380d13U, 0x650a7354U, 0x766a0abbU, 0x81c2c92eU, 0x92722c85U,
    0xa2bfe8a1U, 0xa81a664bU, 0xc24b8b70U, 0xc76c51a3U, 0xd192e819U, 0xd6990624U, 0xf40e3585U, 0x106aa070U,
    0x19a4c116U, 0x1e376c08U, 0x2748774cU, 0x34b0bcb5U, 0x391c0cb3U, 0x4ed8aa4aU, 0x5b9cca4fU, 0x682e6ff3U,
    0x748f82eeU, 0x78a5636fU, 0x84c87814U, 0x8cc70208U, 0x90befffaU, 0xa4506cebU, 0xbef9a3f7U, 0xc67178f2U
};

static inline uint32_t rotr32(uint32_t x, uint32_t n) {
    return (x >> n) | (x << (32U - n));
}

static void sha256_transform(uint32_t state[8], const uint8_t block[64]) {
    uint32_t w[64];
    for (int i = 0; i < 16; ++i) {
        w[i] = ((uint32_t)block[4 * i] << 24) | ((uint32_t)block[4 * i + 1] << 16) |
               ((uint32_t)block[4 * i + 2] << 8) | ((uint32_t)block[4 * i + 3]);
    }
    for (int i = 16; i < 64; ++i) {
        uint32_t s0 = rotr32(w[i - 15], 7) ^ rotr32(w[i - 15], 18) ^ (w[i - 15] >> 3);
        uint32_t s1 = rotr32(w[i - 2], 17) ^ rotr32(w[i - 2], 19) ^ (w[i - 2] >> 10);
        w[i] = w[i - 16] + s0 + w[i - 7] + s1;
    }
    uint32_t a = state[0], b = state[1], c = state[2], d = state[3];
    uint32_t e = state[4], f = state[5], g = state[6], h = state[7];
    for (int i = 0; i < 64; ++i) {
        uint32_t S1 = rotr32(e, 6) ^ rotr32(e, 11) ^ rotr32(e, 25);
        uint32_t ch = (e & f) ^ ((~e) & g);
        uint32_t temp1 = h + S1 + ch + K256[i] + w[i];
        uint32_t S0 = rotr32(a, 2) ^ rotr32(a, 13) ^ rotr32(a, 22);
        uint32_t maj = (a & b) ^ (a & c) ^ (b & c);
        uint32_t temp2 = S0 + maj;
        h = g; g = f; f = e; e = d + temp1;
        d = c; c = b; b = a; a = temp1 + temp2;
    }
    state[0] += a; state[1] += b; state[2] += c; state[3] += d;
    state[4] += e; state[5] += f; state[6] += g; state[7] += h;
}

static long parse_json_long(const char *body, size_t body_len, const char *key, long fallback) {
    const char *p = strstr(body, key);
    if (p && (size_t)(p - body) < body_len) {
        const char *c = memchr(p, ':', body_len - (size_t)(p - body));
        if (c) return strtol(c + 1, NULL, 10);
    }
    return fallback;
}

static uint64_t compute_json_sha256_and_mem(
    const char *body,
    size_t body_len,
    int default_rounds,
    int default_touches,
    int *out_rounds,
    long *out_id
) {
    long req_id = parse_json_long(body, body_len, "\"id\"", 0);
    long rval = parse_json_long(body, body_len, "\"rounds\"", default_rounds);
    long tval = parse_json_long(body, body_len, "\"mem_touches\"", default_touches);
    int rounds = (rval >= 1 && rval <= MAX_ROUNDS) ? (int)rval : default_rounds;
    int touches = (tval >= 0 && tval <= MAX_TOUCHES) ? (int)tval : default_touches;
    if (out_id) *out_id = req_id;
    if (out_rounds) *out_rounds = rounds;

    uint64_t mem_acc = (uint64_t)req_id * 0x9e3779b97f4a7c15ULL;
    if (g_arena && g_arena_words >= 8 && touches > 0) {
        /* 64-byte cache-line strided pseudo-random memory read+update across RAM arena */
        uint64_t prng = mem_acc ^ 0x517cc1b727220a95ULL;
        size_t n_lines = g_arena_words / 8;
        for (int m = 0; m < touches; ++m) {
            prng ^= prng << 13;
            prng ^= prng >> 7;
            prng ^= prng << 17;
            size_t line_idx = (size_t)(prng % n_lines) * 8;
            uint64_t val = g_arena[line_idx];
            mem_acc ^= val;
            g_arena[line_idx] = val ^ (prng & 0xffULL);
        }
    }

    uint32_t state[8] = {
        0x6a09e667U, 0xbb67ae85U, 0x3c6ef372U, 0xa54ff53aU,
        0x510e527fU, 0x9b05688cU, 0x1f83d9abU, 0x5be0cd19U
    };
    uint8_t blk[64];
    memset(blk, 0, sizeof(blk));
    size_t copy_n = body_len < 48 ? body_len : 48;
    if (copy_n > 0) memcpy(blk, body, copy_n);
    for (int b = 0; b < 8; ++b) blk[48 + b] = (uint8_t)((mem_acc >> (b * 8)) & 0xffU);
    blk[56] = 0x80;
    blk[63] = (uint8_t)(56 * 8);

    for (int r = 0; r < rounds; ++r) {
        sha256_transform(state, blk);
        blk[0] ^= (uint8_t)(state[0] & 0xffU);
        blk[1] ^= (uint8_t)((state[1] >> 8) & 0xffU);
    }
    return (((uint64_t)state[0] << 32) | (uint64_t)state[7]) ^ mem_acc;
}

typedef struct {
    int fd;
    char *rbuf;
    size_t rlen, rcap;
    char *wbuf;
    size_t wlen, wpos, wcap;
} conn_t;

static int set_nonblock(int fd) {
    int flags = fcntl(fd, F_GETFL, 0);
    if (flags < 0) return -1;
    return fcntl(fd, F_SETFL, flags | O_NONBLOCK);
}

static conn_t *conn_new(int fd) {
    conn_t *c = calloc(1, sizeof(conn_t));
    if (!c) return NULL;
    c->fd = fd;
    c->rcap = INIT_BUF_CAP;
    c->wcap = INIT_BUF_CAP;
    c->rbuf = malloc(c->rcap);
    c->wbuf = malloc(c->wcap);
    if (!c->rbuf || !c->wbuf) {
        free(c->rbuf);
        free(c->wbuf);
        free(c);
        return NULL;
    }
    return c;
}

static void conn_free(int epfd, conn_t *c) {
    if (!c) return;
    epoll_ctl(epfd, EPOLL_CTL_DEL, c->fd, NULL);
    close(c->fd);
    free(c->rbuf);
    free(c->wbuf);
    free(c);
}

static int queue_write(conn_t *c, const char *data, size_t n) {
    if (c->wpos == c->wlen) {
        c->wpos = 0;
        c->wlen = 0;
    } else if (c->wpos > 0 && c->wlen + n > c->wcap) {
        size_t rem = c->wlen - c->wpos;
        memmove(c->wbuf, c->wbuf + c->wpos, rem);
        c->wpos = 0;
        c->wlen = rem;
    }
    if (c->wlen + n > c->wcap) {
        size_t ncap = c->wcap * 2 + n;
        char *nb = realloc(c->wbuf, ncap);
        if (!nb) return -1;
        c->wbuf = nb;
        c->wcap = ncap;
    }
    memcpy(c->wbuf + c->wlen, data, n);
    c->wlen += n;
    return 0;
}

static int flush_write(conn_t *c) {
    while (c->wpos < c->wlen) {
        ssize_t sent = send(c->fd, c->wbuf + c->wpos, c->wlen - c->wpos, MSG_NOSIGNAL);
        if (sent > 0) {
            c->wpos += (size_t)sent;
        } else if (sent < 0 && (errno == EAGAIN || errno == EWOULDBLOCK)) {
            return 0;
        } else {
            return -1;
        }
    }
    c->wpos = 0;
    c->wlen = 0;
    return 1;
}

static const char *find_hdr(const char *hdr, size_t hdr_len, const char *key_lower) {
    size_t klen = strlen(key_lower);
    for (size_t i = 0; i + klen <= hdr_len; ++i) {
        if (i == 0 || hdr[i - 1] == '\n') {
            int ok = 1;
            for (size_t j = 0; j < klen; ++j) {
                char ch = hdr[i + j];
                if (ch >= 'A' && ch <= 'Z') ch = (char)(ch - 'A' + 'a');
                if (ch != key_lower[j]) { ok = 0; break; }
            }
            if (ok) return hdr + i + klen;
        }
    }
    return NULL;
}

static int process_requests(conn_t *c, int default_rounds, int default_touches, int mem_kb) {
    size_t consumed = 0;
    while (consumed < c->rlen) {
        const char *buf = c->rbuf + consumed;
        size_t rem = c->rlen - consumed;
        const char *hdr_end = NULL;
        for (size_t i = 0; i + 3 < rem; ++i) {
            if (buf[i] == '\r' && buf[i + 1] == '\n' && buf[i + 2] == '\r' && buf[i + 3] == '\n') {
                hdr_end = buf + i;
                break;
            }
        }
        if (!hdr_end) break;

        size_t hdr_len = (size_t)(hdr_end - buf);
        size_t content_len = 0;
        const char *cl = find_hdr(buf, hdr_len, "content-length:");
        if (cl) {
            long v = strtol(cl, NULL, 10);
            if (v < 0 || v > (1 << 20)) return -1;
            content_len = (size_t)v;
        }
        size_t total_req = hdr_len + 4 + content_len;
        if (rem < total_req) break;

        const char *body = hdr_end + 4;
        char body_json[256];
        int rlen = 0;
        if (rem >= 12 && strncmp(buf, "GET /healthz", 12) == 0) {
            rlen = snprintf(body_json, sizeof(body_json),
                            "{\"ok\":true,\"rounds\":%d,\"mem_kb\":%d,\"touches\":%d}\n",
                            default_rounds, mem_kb, default_touches);
        } else {
            char tmp_body[4096];
            size_t bl = content_len < sizeof(tmp_body) - 1 ? content_len : sizeof(tmp_body) - 1;
            if (bl > 0) memcpy(tmp_body, body, bl);
            tmp_body[bl] = '\0';

            long req_id = 0;
            int rounds = default_rounds;
            uint64_t digest = compute_json_sha256_and_mem(
                tmp_body, bl, default_rounds, default_touches, &rounds, &req_id);
            rlen = snprintf(body_json, sizeof(body_json),
                            "{\"ok\":true,\"id\":%ld,\"rounds\":%d,\"digest\":\"%016llx\"}\n",
                            req_id, rounds, (unsigned long long)digest);
        }

        char resp_hdr[256];
        int hlen = snprintf(resp_hdr, sizeof(resp_hdr),
                            "HTTP/1.1 200 OK\r\nContent-Type: application/json\r\n"
                            "Content-Length: %d\r\nConnection: keep-alive\r\n\r\n",
                            rlen);
        if (queue_write(c, resp_hdr, (size_t)hlen) < 0 || queue_write(c, body_json, (size_t)rlen) < 0) {
            return -1;
        }
        consumed += total_req;
    }

    if (consumed > 0) {
        size_t rem = c->rlen - consumed;
        if (rem > 0) memmove(c->rbuf, c->rbuf + consumed, rem);
        c->rlen = rem;
    }
    return 0;
}

int main(int argc, char **argv) {
    const char *unix_path = NULL;
    int tcp_port = 0;
    int default_rounds = 150;
    int mem_kb = 0;
    int mem_touches = 0;

    for (int i = 1; i < argc; ++i) {
        if (strcmp(argv[i], "--unix") == 0 && i + 1 < argc) {
            unix_path = argv[++i];
        } else if (strcmp(argv[i], "--tcp") == 0 && i + 1 < argc) {
            tcp_port = atoi(argv[++i]);
        } else if (strcmp(argv[i], "--rounds") == 0 && i + 1 < argc) {
            default_rounds = atoi(argv[++i]);
            if (default_rounds < 1) default_rounds = 1;
            if (default_rounds > MAX_ROUNDS) default_rounds = MAX_ROUNDS;
        } else if (strcmp(argv[i], "--mem-kb") == 0 && i + 1 < argc) {
            mem_kb = atoi(argv[++i]);
            if (mem_kb < 0) mem_kb = 0;
            if (mem_kb > MAX_MEM_KB) mem_kb = MAX_MEM_KB;
        } else if (strcmp(argv[i], "--mem-touches") == 0 && i + 1 < argc) {
            mem_touches = atoi(argv[++i]);
            if (mem_touches < 0) mem_touches = 0;
            if (mem_touches > MAX_TOUCHES) mem_touches = MAX_TOUCHES;
        } else {
            fprintf(stderr, "Usage: %s (--unix PATH | --tcp PORT) [--rounds N] [--mem-kb K] [--mem-touches T]\n", argv[0]);
            return 2;
        }
    }
    if (!unix_path && tcp_port <= 0) {
        fprintf(stderr, "Must specify --unix PATH or --tcp PORT\n");
        return 2;
    }

    if (mem_kb > 0) {
        g_arena_words = ((size_t)mem_kb * 1024ULL) / sizeof(uint64_t);
        if (g_arena_words < 64) g_arena_words = 64;
        g_arena = malloc(g_arena_words * sizeof(uint64_t));
        if (!g_arena) { perror("malloc arena"); return 1; }
        for (size_t i = 0; i < g_arena_words; ++i) {
            g_arena[i] = (uint64_t)i * 0x9e3779b97f4a7c15ULL ^ 0xabcdef0123456789ULL;
        }
    }

    signal(SIGPIPE, SIG_IGN);
    signal(SIGTERM, on_sig);
    signal(SIGINT, on_sig);

    int lfd = -1;
    if (unix_path) {
        unlink(unix_path);
        lfd = socket(AF_UNIX, SOCK_STREAM, 0);
        if (lfd < 0) { perror("socket unix"); free(g_arena); return 1; }
        struct sockaddr_un sa;
        memset(&sa, 0, sizeof(sa));
        sa.sun_family = AF_UNIX;
        if (strlen(unix_path) >= sizeof(sa.sun_path)) {
            fprintf(stderr, "unix path too long\n");
            close(lfd);
            free(g_arena);
            return 1;
        }
        strcpy(sa.sun_path, unix_path);
        if (bind(lfd, (struct sockaddr *)&sa, sizeof(sa)) < 0) { perror("bind unix"); close(lfd); free(g_arena); return 1; }
    } else {
        lfd = socket(AF_INET, SOCK_STREAM, 0);
        if (lfd < 0) { perror("socket inet"); free(g_arena); return 1; }
        int one = 1;
        setsockopt(lfd, SOL_SOCKET, SO_REUSEADDR, &one, sizeof(one));
        struct sockaddr_in sa;
        memset(&sa, 0, sizeof(sa));
        sa.sin_family = AF_INET;
        sa.sin_port = htons((uint16_t)tcp_port);
        sa.sin_addr.s_addr = htonl(INADDR_LOOPBACK);
        if (bind(lfd, (struct sockaddr *)&sa, sizeof(sa)) < 0) { perror("bind inet"); close(lfd); free(g_arena); return 1; }
    }

    if (listen(lfd, 256) < 0 || set_nonblock(lfd) < 0) {
        perror("listen");
        close(lfd);
        free(g_arena);
        return 1;
    }

    int epfd = epoll_create1(0);
    if (epfd < 0) { perror("epoll_create1"); close(lfd); free(g_arena); return 1; }

    struct epoll_event ev;
    memset(&ev, 0, sizeof(ev));
    ev.events = EPOLLIN;
    ev.data.ptr = NULL;
    if (epoll_ctl(epfd, EPOLL_CTL_ADD, lfd, &ev) < 0) { perror("epoll_ctl lfd"); close(lfd); close(epfd); free(g_arena); return 1; }

    struct epoll_event events[MAX_EVENTS];
    while (!g_stop) {
        int nfds = epoll_wait(epfd, events, MAX_EVENTS, 200);
        if (nfds < 0) {
            if (errno == EINTR) continue;
            break;
        }
        for (int i = 0; i < nfds; ++i) {
            if (events[i].data.ptr == NULL) {
                while (1) {
                    int cfd = accept(lfd, NULL, NULL);
                    if (cfd < 0) {
                        if (errno == EAGAIN || errno == EWOULDBLOCK) break;
                        break;
                    }
                    set_nonblock(cfd);
                    if (!unix_path) {
                        int one = 1;
                        setsockopt(cfd, IPPROTO_TCP, TCP_NODELAY, &one, sizeof(one));
                    }
                    conn_t *c = conn_new(cfd);
                    if (!c) { close(cfd); continue; }
                    struct epoll_event cev;
                    memset(&cev, 0, sizeof(cev));
                    cev.events = EPOLLIN | EPOLLRDHUP;
                    cev.data.ptr = c;
                    if (epoll_ctl(epfd, EPOLL_CTL_ADD, cfd, &cev) < 0) {
                        conn_free(epfd, c);
                    }
                }
            } else {
                conn_t *c = (conn_t *)events[i].data.ptr;
                int dead = 0;
                if (events[i].events & (EPOLLERR | EPOLLHUP)) {
                    dead = 1;
                }
                if (!dead && (events[i].events & EPOLLIN)) {
                    while (1) {
                        if (c->rlen + 4096 > c->rcap) {
                            if (c->rcap >= (1U << 20)) { dead = 1; break; }
                            size_t ncap = c->rcap * 2;
                            char *nb = realloc(c->rbuf, ncap);
                            if (!nb) { dead = 1; break; }
                            c->rbuf = nb;
                            c->rcap = ncap;
                        }
                        ssize_t nr = recv(c->fd, c->rbuf + c->rlen, c->rcap - c->rlen, 0);
                        if (nr > 0) {
                            c->rlen += (size_t)nr;
                        } else if (nr == 0) {
                            dead = 1;
                            break;
                        } else if (errno == EAGAIN || errno == EWOULDBLOCK) {
                            break;
                        } else {
                            dead = 1;
                            break;
                        }
                    }
                    if (!dead) {
                        if (process_requests(c, default_rounds, mem_touches, mem_kb) < 0) dead = 1;
                    }
                }
                if (!dead && (c->wpos < c->wlen || (events[i].events & EPOLLOUT))) {
                    int f = flush_write(c);
                    if (f < 0) {
                        dead = 1;
                    } else {
                        struct epoll_event cev;
                        memset(&cev, 0, sizeof(cev));
                        cev.events = EPOLLIN | EPOLLRDHUP | (f == 0 ? EPOLLOUT : 0U);
                        cev.data.ptr = c;
                        epoll_ctl(epfd, EPOLL_CTL_MOD, c->fd, &cev);
                    }
                }
                if (dead) conn_free(epfd, c);
            }
        }
    }

    close(lfd);
    close(epfd);
    if (unix_path) unlink(unix_path);
    free(g_arena);
    return 0;
}
