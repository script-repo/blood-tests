#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "vendor/yyjson.h"

typedef struct {
    uint64_t id;
    uint64_t timestamp;
    char *service;
    char *level;
    uint32_t status;
    uint64_t latency_us;
    uint64_t bytes_in;
    uint64_t bytes_out;
    bool ok;
    double score;
    char **tags;
    size_t tags_len;
    char *message;
} Event;

typedef struct {
    char *batch_id;
    char *region;
    Event *events;
    size_t events_len;
} Batch;

static char *dup_str(yyjson_val *v) {
    const char *s = yyjson_get_str(v);
    size_t n = yyjson_get_len(v);
    char *out = (char *)malloc(n + 1);
    if (!out) { perror("malloc"); exit(1); }
    memcpy(out, s, n);
    out[n] = '\0';
    return out;
}

static void parse_event_obj(yyjson_val *obj, Event *ev) {
    ev->id = yyjson_get_uint(yyjson_obj_get(obj, "id"));
    ev->timestamp = yyjson_get_uint(yyjson_obj_get(obj, "timestamp"));
    ev->service = dup_str(yyjson_obj_get(obj, "service"));
    ev->level = dup_str(yyjson_obj_get(obj, "level"));
    ev->status = (uint32_t)yyjson_get_uint(yyjson_obj_get(obj, "status"));
    ev->latency_us = yyjson_get_uint(yyjson_obj_get(obj, "latency_us"));
    ev->bytes_in = yyjson_get_uint(yyjson_obj_get(obj, "bytes_in"));
    ev->bytes_out = yyjson_get_uint(yyjson_obj_get(obj, "bytes_out"));
    ev->ok = yyjson_get_bool(yyjson_obj_get(obj, "ok"));
    ev->score = yyjson_get_real(yyjson_obj_get(obj, "score"));
    yyjson_val *tags = yyjson_obj_get(obj, "tags");
    size_t tn = yyjson_arr_size(tags);
    ev->tags_len = tn;
    ev->tags = (char **)malloc(tn * sizeof(char *));
    size_t idx, max;
    yyjson_val *tv;
    yyjson_arr_foreach(tags, idx, max, tv) {
        ev->tags[idx] = dup_str(tv);
    }
    ev->message = dup_str(yyjson_obj_get(obj, "message"));
}

static void free_event(Event *ev) {
    free(ev->service);
    free(ev->level);
    for (size_t i = 0; i < ev->tags_len; i++) free(ev->tags[i]);
    free(ev->tags);
    free(ev->message);
}

static yyjson_mut_val *serialize_event_obj(yyjson_mut_doc *doc, const Event *ev) {
    yyjson_mut_val *obj = yyjson_mut_obj(doc);
    yyjson_mut_obj_add_uint(doc, obj, "id", ev->id);
    yyjson_mut_obj_add_uint(doc, obj, "timestamp", ev->timestamp);
    yyjson_mut_obj_add_str(doc, obj, "service", ev->service);
    yyjson_mut_obj_add_str(doc, obj, "level", ev->level);
    yyjson_mut_obj_add_uint(doc, obj, "status", ev->status);
    yyjson_mut_obj_add_uint(doc, obj, "latency_us", ev->latency_us);
    yyjson_mut_obj_add_uint(doc, obj, "bytes_in", ev->bytes_in);
    yyjson_mut_obj_add_uint(doc, obj, "bytes_out", ev->bytes_out);
    yyjson_mut_obj_add_bool(doc, obj, "ok", ev->ok);
    yyjson_mut_obj_add_real(doc, obj, "score", ev->score);
    yyjson_mut_val *tags = yyjson_mut_arr(doc);
    for (size_t i = 0; i < ev->tags_len; i++) {
        yyjson_mut_arr_add_str(doc, tags, ev->tags[i]);
    }
    yyjson_mut_obj_add_val(doc, obj, "tags", tags);
    yyjson_mut_obj_add_str(doc, obj, "message", ev->message);
    return obj;
}

static char *read_file(const char *path, size_t *out_len) {
    FILE *f = fopen(path, "rb");
    if (!f) { perror(path); exit(1); }
    fseek(f, 0, SEEK_END);
    long sz = ftell(f);
    fseek(f, 0, SEEK_SET);
    char *buf = (char *)malloc((size_t)sz + 1);
    if (!buf) { perror("malloc"); exit(1); }
    size_t n = fread(buf, 1, (size_t)sz, f);
    fclose(f);
    buf[n] = '\0';
    *out_len = n;
    return buf;
}

int main(int argc, char **argv) {
    if (argc < 3) {
        fprintf(stderr, "usage: c_json <events.json> <small_docs.ndjson> [--verify-out <path>]\n");
        return 1;
    }
    const char *large_path = argv[1];
    const char *small_path = argv[2];
    const char *verify_out = (argc >= 5 && strcmp(argv[3], "--verify-out") == 0) ? argv[4] : NULL;

    size_t large_len = 0;
    char *large_buf = read_file(large_path, &large_len);
    yyjson_doc *doc = yyjson_read(large_buf, large_len, 0);
    if (!doc) { fprintf(stderr, "yyjson_read failed\n"); return 1; }
    yyjson_val *root = yyjson_doc_get_root(doc);

    Batch batch;
    batch.batch_id = dup_str(yyjson_obj_get(root, "batch_id"));
    batch.region = dup_str(yyjson_obj_get(root, "region"));
    yyjson_val *arr = yyjson_obj_get(root, "events");
    batch.events_len = yyjson_arr_size(arr);
    batch.events = (Event *)malloc(batch.events_len * sizeof(Event));
    size_t idx, max;
    yyjson_val *item;
    yyjson_arr_foreach(arr, idx, max, item) {
        parse_event_obj(item, &batch.events[idx]);
    }
    yyjson_doc_free(doc);
    free(large_buf);

    uint64_t large_bytes_in = 0, large_bytes_out = 0, large_latency_us = 0, large_errors = 0, large_score_q = 0;
    for (size_t i = 0; i < batch.events_len; i++) {
        const Event *ev = &batch.events[i];
        large_bytes_in += ev->bytes_in;
        large_bytes_out += ev->bytes_out;
        large_latency_us += ev->latency_us;
        if (ev->status >= 500) large_errors++;
        large_score_q += (uint64_t)(ev->score * 4.0 + 0.5);
    }

    yyjson_mut_doc *mdoc = yyjson_mut_doc_new(NULL);
    yyjson_mut_val *mroot = yyjson_mut_obj(mdoc);
    yyjson_mut_doc_set_root(mdoc, mroot);
    yyjson_mut_obj_add_str(mdoc, mroot, "batch_id", batch.batch_id);
    yyjson_mut_obj_add_str(mdoc, mroot, "region", batch.region);
    yyjson_mut_val *marr = yyjson_mut_arr(mdoc);
    for (size_t i = 0; i < batch.events_len; i++) {
        yyjson_mut_arr_append(marr, serialize_event_obj(mdoc, &batch.events[i]));
    }
    yyjson_mut_obj_add_val(mdoc, mroot, "events", marr);
    size_t reser_len = 0;
    char *reser = yyjson_mut_write(mdoc, 0, &reser_len);
    if (!reser) { fprintf(stderr, "yyjson_mut_write failed\n"); return 1; }
    if (verify_out) {
        FILE *vf = fopen(verify_out, "wb");
        if (!vf) { perror(verify_out); return 1; }
        fwrite(reser, 1, reser_len, vf);
        fclose(vf);
    }
    free(reser);
    yyjson_mut_doc_free(mdoc);

    for (size_t i = 0; i < batch.events_len; i++) free_event(&batch.events[i]);
    free(batch.events);
    free(batch.batch_id);
    free(batch.region);

    size_t small_len = 0;
    char *small_buf = read_file(small_path, &small_len);
    uint64_t small_count = 0, small_bytes_in = 0, small_errors = 0, small_reserialized_bytes = 0;
    char *p = small_buf;
    char *end = small_buf + small_len;
    while (p < end) {
        char *nl = (char *)memchr(p, '\n', (size_t)(end - p));
        size_t llen = nl ? (size_t)(nl - p) : (size_t)(end - p);
        if (llen > 0) {
            yyjson_doc *sdoc = yyjson_read(p, llen, 0);
            if (!sdoc) { fprintf(stderr, "small yyjson_read failed\n"); return 1; }
            Event ev;
            parse_event_obj(yyjson_doc_get_root(sdoc), &ev);
            yyjson_doc_free(sdoc);
            small_count++;
            small_bytes_in += ev.bytes_in;
            if (ev.status >= 500) small_errors++;
            yyjson_mut_doc *smdoc = yyjson_mut_doc_new(NULL);
            yyjson_mut_doc_set_root(smdoc, serialize_event_obj(smdoc, &ev));
            size_t slen = 0;
            char *sres = yyjson_mut_write(smdoc, 0, &slen);
            small_reserialized_bytes += slen;
            free(sres);
            yyjson_mut_doc_free(smdoc);
            free_event(&ev);
        }
        p = nl ? (nl + 1) : end;
    }
    free(small_buf);

    printf("large_count=%zu large_bytes_in=%llu large_bytes_out=%llu large_latency_us=%llu large_errors=%llu large_score_q=%llu large_reserialized_bytes=%zu small_count=%llu small_bytes_in=%llu small_errors=%llu small_reserialized_bytes=%llu\n",
        batch.events_len,
        (unsigned long long)large_bytes_in,
        (unsigned long long)large_bytes_out,
        (unsigned long long)large_latency_us,
        (unsigned long long)large_errors,
        (unsigned long long)large_score_q,
        reser_len,
        (unsigned long long)small_count,
        (unsigned long long)small_bytes_in,
        (unsigned long long)small_errors,
        (unsigned long long)small_reserialized_bytes);
    return 0;
}
