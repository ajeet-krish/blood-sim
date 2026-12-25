#ifndef BLOOD_GPU_H
#define BLOOD_GPU_H

#include <stdint.h>
#include <stddef.h>

#ifdef __cplusplus
extern "C" {
#endif

/* Frozen lightweight C-FFI ABI for Direct Metal (macOS) and Vulkan Compute (Linux). */
typedef enum {
    BLOOD_GPU_NONE = 0,
    BLOOD_GPU_METAL = 1,
    BLOOD_GPU_VULKAN = 2
} blood_gpu_backend_t;

typedef struct {
    uint32_t backend;
    uint32_t supports_f64;
    uint32_t unified_memory;
    uint64_t vram_bytes;
    uint32_t max_workgroup_size;
    char name[128];
} blood_gpu_device_info_t;

typedef struct blood_gpu_ctx blood_gpu_ctx_t;
typedef struct blood_gpu_buf blood_gpu_buf_t;
typedef struct blood_gpu_pipe blood_gpu_pipe_t;

int32_t blood_gpu_probe(blood_gpu_device_info_t *out_info);
blood_gpu_ctx_t *blood_gpu_create(uint64_t vram_cap_bytes, uint32_t batch_ms_cap);
void blood_gpu_destroy(blood_gpu_ctx_t *ctx);

blood_gpu_buf_t *blood_gpu_alloc(blood_gpu_ctx_t *ctx, uint64_t byte_size);
void blood_gpu_free(blood_gpu_ctx_t *ctx, blood_gpu_buf_t *buf);
int32_t blood_gpu_upload(blood_gpu_ctx_t *ctx, blood_gpu_buf_t *buf, const void *src, uint64_t bytes);
int32_t blood_gpu_download(blood_gpu_ctx_t *ctx, blood_gpu_buf_t *buf, void *dst, uint64_t bytes);

blood_gpu_pipe_t *blood_gpu_load_pipeline(blood_gpu_ctx_t *ctx, const uint8_t *code, uint64_t code_len, const char *entry);
void blood_gpu_free_pipeline(blood_gpu_ctx_t *ctx, blood_gpu_pipe_t *pipe);
int32_t blood_gpu_dispatch(
    blood_gpu_ctx_t *ctx,
    blood_gpu_pipe_t *pipe,
    blood_gpu_buf_t *const *buffers,
    uint32_t n_buffers,
    const void *push_params,
    uint32_t push_bytes,
    uint32_t gx,
    uint32_t gy,
    uint32_t gz
);
int32_t blood_gpu_sync(blood_gpu_ctx_t *ctx);

#ifdef __cplusplus
}
#endif

#endif
