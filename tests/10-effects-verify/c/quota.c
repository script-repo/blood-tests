#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

typedef struct {
    bool allowed;
    uint64_t remaining;
    uint64_t retry_after_s;
} Decision;

// SCAFFOLD:BEGIN
typedef struct {
    void *ctx;
    int (*read_text)(void *ctx, const char *path, char *buf, size_t cap);
    int (*write_text)(void *ctx, const char *path, const char *content);
} FsOps;

typedef struct {
    void *ctx;
    uint64_t (*now_sec)(void *ctx);
} ClockOps;

static int real_read_text(void *ctx, const char *path, char *buf, size_t cap) {
    (void)ctx;
    FILE *f = fopen(path, "rb");
    if (!f) return -1;
    size_t n = fread(buf, 1, cap - 1, f);
    fclose(f);
    buf[n] = '\0';
    return 0;
}

static int real_write_text(void *ctx, const char *path, const char *content) {
    (void)ctx;
    FILE *f = fopen(path, "wb");
    if (!f) return -1;
    fputs(content, f);
    fclose(f);
    return 0;
}

static uint64_t real_now_sec(void *ctx) {
    (void)ctx;
    return (uint64_t)time(NULL);
}

static FsOps make_real_fs(void) { return (FsOps){NULL, real_read_text, real_write_text}; }
static ClockOps make_real_clock(void) { return (ClockOps){NULL, real_now_sec}; }
// SCAFFOLD:END

static int check_quota(FsOps fs, ClockOps clk, const char *cfg_path, const char *log_path, Decision *out) {
    char cfg[256];
    if (fs.read_text(fs.ctx, cfg_path, cfg, sizeof(cfg)) != 0) return -1;
    uint64_t max_req = 0, window_s = 0;
    if (sscanf(cfg, "%llu,%llu", (unsigned long long *)&max_req, (unsigned long long *)&window_s) != 2) return -1;
    uint64_t now_s = clk.now_sec(clk.ctx);

    char existing[4096];
    existing[0] = '\0';
    fs.read_text(fs.ctx, log_path, existing, sizeof(existing));

    uint64_t kept[256];
    size_t kept_n = 0;
    uint64_t oldest = now_s;
    char *p = existing;
    while (*p) {
        char *nl = strchr(p, '\n');
        if (nl) *nl = '\0';
        if (*p) {
            uint64_t ts = strtoull(p, NULL, 10);
            if (now_s >= ts && (now_s - ts) < window_s && kept_n < 256) {
                kept[kept_n++] = ts;
                if (ts < oldest) oldest = ts;
            }
        }
        p = nl ? (nl + 1) : (p + strlen(p));
    }

    if (kept_n < max_req) {
        kept[kept_n++] = now_s;
        char buf[4096];
        size_t pos = 0;
        for (size_t i = 0; i < kept_n; i++) {
            pos += (size_t)snprintf(buf + pos, sizeof(buf) - pos, "%llu\n", (unsigned long long)kept[i]);
        }
        if (fs.write_text(fs.ctx, log_path, buf) != 0) return -1;
        *out = (Decision){true, max_req - kept_n, 0};
        return 0;
    }
    uint64_t elapsed = now_s - oldest;
    uint64_t retry = (window_s > elapsed) ? (window_s - elapsed) : 1;
    *out = (Decision){false, 0, retry};
    return 0;
}

// SCAFFOLD:BEGIN
typedef struct {
    char keys[8][64];
    char vals[8][4096];
    size_t count;
} MemFs;

static int mem_read_text(void *ctx, const char *path, char *buf, size_t cap) {
    MemFs *m = (MemFs *)ctx;
    for (size_t i = 0; i < m->count; i++) {
        if (strcmp(m->keys[i], path) == 0) {
            snprintf(buf, cap, "%s", m->vals[i]);
            return 0;
        }
    }
    return -1;
}

static int mem_write_text(void *ctx, const char *path, const char *content) {
    MemFs *m = (MemFs *)ctx;
    for (size_t i = 0; i < m->count; i++) {
        if (strcmp(m->keys[i], path) == 0) {
            snprintf(m->vals[i], sizeof(m->vals[i]), "%s", content);
            return 0;
        }
    }
    if (m->count >= 8) return -1;
    snprintf(m->keys[m->count], sizeof(m->keys[0]), "%s", path);
    snprintf(m->vals[m->count], sizeof(m->vals[0]), "%s", content);
    m->count++;
    return 0;
}

static uint64_t fixed_now_sec(void *ctx) { return *(uint64_t *)ctx; }
// SCAFFOLD:END

int main(void) {
    (void)make_real_fs;
    (void)make_real_clock;
    MemFs mfs = {0};
    uint64_t now = 1000;
    FsOps fs = {&mfs, mem_read_text, mem_write_text};
    ClockOps clk = {&now, fixed_now_sec};
    assert(fs.write_text(fs.ctx, "quota.cfg", "3,60\n") == 0);

    Decision d;
    assert(check_quota(fs, clk, "quota.cfg", "hits.log", &d) == 0 && d.allowed && d.remaining == 2);
    assert(check_quota(fs, clk, "quota.cfg", "hits.log", &d) == 0 && d.allowed && d.remaining == 1);
    assert(check_quota(fs, clk, "quota.cfg", "hits.log", &d) == 0 && d.allowed && d.remaining == 0);
    assert(check_quota(fs, clk, "quota.cfg", "hits.log", &d) == 0 && !d.allowed && d.retry_after_s == 60);
    printf("c_quota_test PASS\n");
    return 0;
}
