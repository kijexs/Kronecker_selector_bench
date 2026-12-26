#define _POSIX_C_SOURCE 200809L
#include "common.h"

#include <errno.h>
#include <inttypes.h>
#include <limits.h>
#include <malloc.h>
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

#define CHECK(call) do { \
    GrB_Info info = (call); \
    if (info != GrB_SUCCESS) { \
        fprintf(stderr, "%s:%d: %s failed (%d)\n", __FILE__, __LINE__, #call, info); \
        goto cleanup; \
    } \
} while (0)

static bool read_metadata(const char *path, GrB_Index *graph_size, GrB_Index *rsa_size)
{
    FILE *f = fopen(path, "r");
    if (!f) { perror(path); return false; }
    unsigned n_bits, t_bits;
    bool ok = fscanf(f, "%u%u%" SCNu64 "%" SCNu64,
                     &n_bits, &t_bits, graph_size, rsa_size) == 4;
    fclose(f);
    if (!ok || !*graph_size || !*rsa_size || *graph_size > UINT64_MAX / *rsa_size) {
        fprintf(stderr, "Invalid matrix metadata: %s\n", path);
        return false;
    }
    return true;
}

static bool read_matrix(GrB_Matrix *matrix, const char *path, GrB_Index size)
{
    FILE *f = fopen(path, "r");
    if (!f) { perror(path); return false; }
    GrB_Index *rows = NULL, *cols = NULL;
    double *values = NULL;
    size_t count = 0, capacity = 0;
    bool ok = false;
    for (;;) {
        GrB_Index i, j;
        double x;
        int fields = fscanf(f, " %" SCNu64 ",%" SCNu64 ",%lf", &i, &j, &x);
        if (fields == EOF && !ferror(f)) break;
        if (fields != 3 || i >= size || j >= size || !isfinite(x)) {
            fprintf(stderr, "%s: invalid tuple %zu\n", path, count + 1);
            goto cleanup;
        }
        if (count == capacity) {
            if (capacity > SIZE_MAX / 2 / sizeof(GrB_Index) ||
                capacity > SIZE_MAX / 2 / sizeof(double)) goto cleanup;
            capacity = capacity ? capacity * 2 : 256;
            // Commit each successful realloc independently.
            GrB_Index *r = realloc(rows, capacity * sizeof(*rows));
            if (!r) goto cleanup;
            rows = r;
            GrB_Index *c = realloc(cols, capacity * sizeof(*cols));
            if (!c) goto cleanup;
            cols = c;
            double *v = realloc(values, capacity * sizeof(*values));
            if (!v) goto cleanup;
            values = v;
        }
        rows[count] = i;
        cols[count] = j;
        values[count++] = x;
    }
    CHECK(GrB_Matrix_new(matrix, GrB_FP64, size, size));
    if (count) {
        CHECK(GrB_Matrix_build_FP64(*matrix, rows, cols, values, count, GxB_IGNORE_DUP));
    }
    CHECK(GrB_Matrix_wait(*matrix, GrB_MATERIALIZE));
    ok = true;
cleanup:
    if (!ok) fprintf(stderr, "Cannot load matrix: %s\n", path);
    free(rows);
    free(cols);
    free(values);
    fclose(f);
    return ok;
}

static bool memory_status(size_t *rss, size_t *hwm)
{
    FILE *f = fopen("/proc/self/status", "r");
    if (!f) { perror("/proc/self/status"); return false; }
    char line[256];
    bool got_rss = false, got_hwm = false;
    while (fgets(line, sizeof(line), f)) {
        if (sscanf(line, "VmRSS: %zu kB", rss) == 1) got_rss = true;
        if (sscanf(line, "VmHWM: %zu kB", hwm) == 1) got_hwm = true;
    }
    fclose(f);
    return got_rss && got_hwm;
}

static bool reset_hwm(void)
{
    FILE *f = fopen("/proc/self/clear_refs", "w");
    if (!f) { perror("/proc/self/clear_refs"); return false; }
    bool ok = fputs("5\n", f) != EOF;
    if (fclose(f) != 0) ok = false;
    if (!ok) fprintf(stderr, "Cannot reset RSS high-water mark\n");
    return ok;
}

double monotonic_seconds(void)
{
    struct timespec now;
    if (clock_gettime(CLOCK_MONOTONIC, &now) != 0) {
        perror("clock_gettime");
        exit(EXIT_FAILURE);
    }
    return (double) now.tv_sec + (double) now.tv_nsec * 1e-9;
}

static bool parse_count(const char *s, unsigned *out)
{
    char *end;
    errno = 0;
    if (*s < '0' || *s > '9') return false;
    unsigned long n = strtoul(s, &end, 10);
    if (errno || *end || n > INT_MAX) return false;
    *out = (unsigned) n;
    return true;
}

int run_benchmark(int argc, char **argv, kron_function compute, bool separate_select)
{
    unsigned warmups, runs, threads;
    if (argc != 9 || !parse_count(argv[4], &warmups) ||
        !parse_count(argv[5], &runs) || !runs ||
        !parse_count(argv[6], &threads) ||
        (strcmp(argv[7], "on") && strcmp(argv[7], "off"))) {
        fprintf(stderr, "Usage: %s RSA.csv GRAPH.csv TYPES.txt WARMUPS RUNS THREADS on|off OUT.csv\n", argv[0]);
        return EXIT_FAILURE;
    }
    bool jit = strcmp(argv[7], "on") == 0;
    if (jit && !warmups) {
        fprintf(stderr, "JIT-on measurements require at least one warmup\n");
        return EXIT_FAILURE;
    }
    GrB_Index graph_size = 0, rsa_size = 0;
    if (!read_metadata(argv[3], &graph_size, &rsa_size)) return EXIT_FAILURE;
    GrB_Matrix A = NULL, B = NULL, C = NULL;
    GrB_Scalar zero = NULL;
    FILE *out = NULL;
    int rc = EXIT_FAILURE;
    bool initialized = false;
    CHECK(GrB_init(GrB_NONBLOCKING));
    initialized = true;
    CHECK(GxB_Global_Option_set_INT32(GxB_JIT_C_CONTROL, jit ? GxB_JIT_ON : GxB_JIT_OFF));
    if (threads > 0) {
        CHECK(GxB_Global_Option_set_INT32(GxB_GLOBAL_NTHREADS, (int32_t) threads));
    }
    // Burble is intentionally disabled during measurements.
    if (!read_matrix(&A, argv[1], rsa_size) || !read_matrix(&B, argv[2], graph_size)) goto cleanup;
    CHECK(GrB_Scalar_new(&zero, GrB_BOOL));
    CHECK(GrB_Scalar_setElement_BOOL(zero, false));
    CHECK(GrB_Scalar_wait(zero, GrB_MATERIALIZE));
    GrB_Index a_nnz, b_nnz;
    CHECK(GrB_Matrix_nvals(&a_nnz, A));
    CHECK(GrB_Matrix_nvals(&b_nnz, B));
    struct timespec resolution;
    if (clock_getres(CLOCK_MONOTONIC, &resolution) != 0) goto cleanup;
    double resolution_s = (double) resolution.tv_sec + (double) resolution.tv_nsec * 1e-9;
    out = fopen(argv[8], "w");
    if (!out) { perror(argv[8]); goto cleanup; }
    if (fputs("run,nnz_a,nnz_b,nnz,time_kron_s,time_select_s,time_total_s,rss_before_kib,peak_rss_kib,rss_after_kib,peak_extra_kib,clock_resolution_s\n", out) == EOF || fflush(out)) goto cleanup;

    for (uint64_t i = 0; i < (uint64_t) warmups + runs; ++i) {
        CHECK(GrB_Matrix_new(&C, GrB_BOOL, rsa_size * graph_size, rsa_size * graph_size));
        bool measure = i >= warmups;
        size_t before = 0, ignored = 0, peak = 0, after = 0;
        malloc_trim(0);
        if (measure && (!memory_status(&before, &ignored) || !reset_hwm())) goto cleanup;
        double kron_seconds = 0;
        double start = monotonic_seconds();
        CHECK(compute(C, A, B, zero, start, &kron_seconds));
        CHECK(GrB_Matrix_wait(C, GrB_MATERIALIZE));
        double total = monotonic_seconds() - start;
        if (measure) {
            // Read HWM before freeing C or trimming the allocator.
            if (!memory_status(&after, &peak)) goto cleanup;
            GrB_Index nnz;
            CHECK(GrB_Matrix_nvals(&nnz, C));
            size_t extra = peak > before ? peak - before : 0;
            if (!separate_select) kron_seconds = total;
            if (fprintf(out, "%" PRIu64 ",%" PRIu64 ",%" PRIu64 ",%" PRIu64 ",%.9f,%.9f,%.9f,%zu,%zu,%zu,%zu,%.9g\n",
                        i - warmups, a_nnz, b_nnz, nnz, kron_seconds,
                        separate_select ? total - kron_seconds : 0.0, total,
                        before, peak, after, extra, resolution_s) < 0 || fflush(out)) goto cleanup;
        }
        CHECK(GrB_Matrix_free(&C));
    }
    rc = EXIT_SUCCESS;
cleanup:
    if (out && fclose(out)) rc = EXIT_FAILURE;
    if (initialized) {
        GrB_Matrix_free(&C);
        GrB_Matrix_free(&B);
        GrB_Matrix_free(&A);
        GrB_Scalar_free(&zero);
        GrB_finalize();
    }
    return rc;
}
