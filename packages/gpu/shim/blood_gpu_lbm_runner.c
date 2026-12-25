#include "blood_gpu.h"
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

typedef struct {
    uint32_t nx;
    uint32_t ny;
    uint32_t nz;
    float omega;
} LbmParams;

static uint64_t monotonic_ns(void) {
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return (uint64_t)ts.tv_sec * 1000000000ULL + (uint64_t)ts.tv_nsec;
}

static uint8_t *read_entire_file(const char *path, uint64_t *out_len) {
    FILE *f = fopen(path, "rb");
    if (!f) return NULL;
    if (fseek(f, 0, SEEK_END) != 0) { fclose(f); return NULL; }
    long sz = ftell(f);
    if (sz <= 0) { fclose(f); return NULL; }
    rewind(f);
    uint8_t *buf = (uint8_t *)malloc((size_t)sz);
    if (!buf) { fclose(f); return NULL; }
    size_t rd = fread(buf, 1, (size_t)sz, f);
    fclose(f);
    if (rd != (size_t)sz) { free(buf); return NULL; }
    *out_len = (uint64_t)sz;
    return buf;
}

int main(int argc, char **argv) {
    uint32_t nx = argc > 1 ? (uint32_t)strtoul(argv[1], NULL, 10) : 32u;
    uint32_t ny = argc > 2 ? (uint32_t)strtoul(argv[2], NULL, 10) : 16u;
    uint32_t nz = argc > 3 ? (uint32_t)strtoul(argv[3], NULL, 10) : 8u;
    uint32_t steps = argc > 4 ? (uint32_t)strtoul(argv[4], NULL, 10) : 20u;
    float omega = argc > 5 ? (float)atof(argv[5]) : 1.2f;
    uint64_t vram_cap_mb = argc > 6 ? (uint64_t)strtoull(argv[6], NULL, 10) : 2867ULL;
    uint32_t batch_ms_cap = argc > 7 ? (uint32_t)strtoul(argv[7], NULL, 10) : 50u;
    const char *lib_path = argc > 8 ? argv[8] : "packages/gpu/shim/lbm_d3q19.metal";

    blood_gpu_device_info_t info;
    if (blood_gpu_probe(&info) != 0 || info.backend != BLOOD_GPU_METAL) {
        printf("{\"ok\":false,\"error\":\"metal_device_unavailable\"}\n");
        return 2;
    }

    uint64_t lib_len = 0;
    uint8_t *lib_bytes = read_entire_file(lib_path, &lib_len);
    if (!lib_bytes) {
        printf("{\"ok\":false,\"error\":\"metallib_not_found\"}\n");
        return 2;
    }

    blood_gpu_ctx_t *ctx = blood_gpu_create(vram_cap_mb * 1048576ULL, batch_ms_cap);
    if (!ctx) {
        free(lib_bytes);
        printf("{\"ok\":false,\"error\":\"ctx_create_failed\"}\n");
        return 3;
    }

    blood_gpu_pipe_t *pipe = blood_gpu_load_pipeline(ctx, lib_bytes, lib_len, "lbm_d3q19_step");
    free(lib_bytes);
    if (!pipe) {
        blood_gpu_destroy(ctx);
        printf("{\"ok\":false,\"error\":\"pipeline_load_failed\"}\n");
        return 3;
    }

    uint64_t n_cells = (uint64_t)nx * (uint64_t)ny * (uint64_t)nz;
    uint64_t f_bytes = n_cells * 19ULL * sizeof(float);
    uint64_t solid_bytes = n_cells * sizeof(uint8_t);
    uint64_t macro_bytes = n_cells * 4ULL * sizeof(float);

    blood_gpu_buf_t *b_fa = blood_gpu_alloc(ctx, f_bytes);
    blood_gpu_buf_t *b_fb = blood_gpu_alloc(ctx, f_bytes);
    blood_gpu_buf_t *b_solid = blood_gpu_alloc(ctx, solid_bytes);
    blood_gpu_buf_t *b_macro = blood_gpu_alloc(ctx, macro_bytes);
    if (!b_fa || !b_fb || !b_solid || !b_macro) {
        if (b_fa) blood_gpu_free(ctx, b_fa);
        if (b_fb) blood_gpu_free(ctx, b_fb);
        if (b_solid) blood_gpu_free(ctx, b_solid);
        if (b_macro) blood_gpu_free(ctx, b_macro);
        blood_gpu_free_pipeline(ctx, pipe);
        blood_gpu_destroy(ctx);
        printf("{\"ok\":false,\"error\":\"vram_budget_exceeded\"}\n");
        return 4;
    }

    float *host_f = (float *)malloc((size_t)f_bytes);
    uint8_t *host_s = (uint8_t *)calloc((size_t)n_cells, 1);
    float *host_m = (float *)malloc((size_t)macro_bytes);

    static const int CX[19] = { 0, 1, -1, 0, 0, 0, 0, 1, -1, 1, -1, 1, -1, 1, -1, 0, 0, 0, 0 };
    static const float W[19] = {
        1.0f / 3.0f,
        1.0f / 18.0f, 1.0f / 18.0f, 1.0f / 18.0f, 1.0f / 18.0f, 1.0f / 18.0f, 1.0f / 18.0f,
        1.0f / 36.0f, 1.0f / 36.0f, 1.0f / 36.0f, 1.0f / 36.0f,
        1.0f / 36.0f, 1.0f / 36.0f, 1.0f / 36.0f, 1.0f / 36.0f,
        1.0f / 36.0f, 1.0f / 36.0f, 1.0f / 36.0f, 1.0f / 36.0f
    };

    float ux0 = 0.02f;
    float u2 = ux0 * ux0;
    for (uint64_t c = 0; c < n_cells; ++c) {
        uint64_t base = c * 19ULL;
        for (int q = 0; q < 19; ++q) {
            float cu = (float)CX[q] * ux0;
            host_f[base + (uint64_t)q] = W[q] * (1.0f + 3.0f * cu + 4.5f * cu * cu - 1.5f * u2);
        }
    }

    blood_gpu_upload(ctx, b_fa, host_f, f_bytes);
    blood_gpu_upload(ctx, b_fb, host_f, f_bytes);
    blood_gpu_upload(ctx, b_solid, host_s, solid_bytes);

    LbmParams params = { nx, ny, nz, omega };
    uint64_t t0 = monotonic_ns();
    for (uint32_t s = 0; s < steps; ++s) {
        blood_gpu_buf_t *bufs[4] = {
            (s & 1u) == 0u ? b_fa : b_fb,
            (s & 1u) == 0u ? b_fb : b_fa,
            b_solid,
            b_macro
        };
        if (blood_gpu_dispatch(ctx, pipe, bufs, 4u, &params, (uint32_t)sizeof(params), nx, ny, nz) != 0) {
            printf("{\"ok\":false,\"error\":\"dispatch_failed\"}\n");
            return 3;
        }
    }
    blood_gpu_sync(ctx);
    uint64_t t1 = monotonic_ns();

    blood_gpu_download(ctx, b_macro, host_m, macro_bytes);
    double total_mass = 0.0;
    for (uint64_t c = 0; c < n_cells; ++c) {
        total_mass += (double)host_m[c * 4ULL];
    }

    double elapsed_ms = (double)(t1 - t0) / 1.0e6;
    double total_lups = (double)n_cells * (double)steps;
    double mlups = elapsed_ms > 0.0 ? (total_lups / (elapsed_ms * 1.0e3)) : 0.0;

    printf("{\"ok\":true,\"backend\":\"metal_gpu_hardware\",\"device\":\"%s\",\"nx\":%u,\"ny\":%u,\"nz\":%u,\"steps\":%u,\"elapsed_ms\":%.3f,\"mlups\":%.2f,\"total_mass\":%.6f}\n",
        info.name, nx, ny, nz, steps, elapsed_ms, mlups, total_mass);

    free(host_f);
    free(host_s);
    free(host_m);
    blood_gpu_free(ctx, b_fa);
    blood_gpu_free(ctx, b_fb);
    blood_gpu_free(ctx, b_solid);
    blood_gpu_free(ctx, b_macro);
    blood_gpu_free_pipeline(ctx, pipe);
    blood_gpu_destroy(ctx);
    return 0;
}
