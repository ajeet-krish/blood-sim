#import <Foundation/Foundation.h>
#import <Metal/Metal.h>
#include <string.h>
#include <stdlib.h>
#include <time.h>
#include "blood_gpu.h"

struct blood_gpu_ctx {
    id<MTLDevice> device;
    id<MTLCommandQueue> queue;
    id<MTLCommandBuffer> pending_cmd;
    uint64_t vram_cap_bytes;
    uint64_t allocated_bytes;
    uint32_t batch_ms_cap;
    uint64_t batch_start_ns;
};

struct blood_gpu_buf {
    id<MTLBuffer> buf;
    uint64_t byte_size;
};

struct blood_gpu_pipe {
    id<MTLComputePipelineState> pso;
    uint32_t max_threads;
};

static uint64_t now_ns(void) {
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return (uint64_t)ts.tv_sec * 1000000000ULL + (uint64_t)ts.tv_nsec;
}

int32_t blood_gpu_probe(blood_gpu_device_info_t *out_info) {
    if (!out_info) return -1;
    memset(out_info, 0, sizeof(*out_info));
    @autoreleasepool {
        id<MTLDevice> dev = MTLCreateSystemDefaultDevice();
        if (!dev) return -1;
        out_info->backend = BLOOD_GPU_METAL;
        out_info->supports_f64 = 0;
        out_info->unified_memory = dev.hasUnifiedMemory ? 1u : 0u;
        out_info->vram_bytes = (uint64_t)dev.recommendedMaxWorkingSetSize;
        out_info->max_workgroup_size = (uint32_t)dev.maxThreadsPerThreadgroup.width;
        const char *nm = dev.name ? [dev.name UTF8String] : "Apple Metal";
        strncpy(out_info->name, nm, sizeof(out_info->name) - 1);
        return 0;
    }
}

blood_gpu_ctx_t *blood_gpu_create(uint64_t vram_cap_bytes, uint32_t batch_ms_cap) {
    @autoreleasepool {
        id<MTLDevice> dev = MTLCreateSystemDefaultDevice();
        if (!dev) return NULL;
        id<MTLCommandQueue> q = [dev newCommandQueue];
        if (!q) return NULL;
        blood_gpu_ctx_t *ctx = (blood_gpu_ctx_t *)calloc(1, sizeof(blood_gpu_ctx_t));
        if (!ctx) return NULL;
        ctx->device = dev;
        ctx->queue = q;
        uint64_t hw_rec = (uint64_t)dev.recommendedMaxWorkingSetSize;
        ctx->vram_cap_bytes = (vram_cap_bytes > 0 && vram_cap_bytes < hw_rec) ? vram_cap_bytes : hw_rec;
        ctx->batch_ms_cap = batch_ms_cap > 0 ? batch_ms_cap : 50u;
        return ctx;
    }
}

void blood_gpu_destroy(blood_gpu_ctx_t *ctx) {
    if (!ctx) return;
    @autoreleasepool {
        if (ctx->pending_cmd) {
            [ctx->pending_cmd commit];
            [ctx->pending_cmd waitUntilCompleted];
            ctx->pending_cmd = nil;
        }
        ctx->queue = nil;
        ctx->device = nil;
        free(ctx);
    }
}

blood_gpu_buf_t *blood_gpu_alloc(blood_gpu_ctx_t *ctx, uint64_t byte_size) {
    if (!ctx || byte_size == 0) return NULL;
    if (ctx->allocated_bytes + byte_size > ctx->vram_cap_bytes) {
        return NULL;
    }
    @autoreleasepool {
        id<MTLBuffer> mb = [ctx->device newBufferWithLength:(NSUInteger)byte_size
                                                    options:MTLResourceStorageModeShared];
        if (!mb) return NULL;
        blood_gpu_buf_t *b = (blood_gpu_buf_t *)calloc(1, sizeof(blood_gpu_buf_t));
        if (!b) return NULL;
        b->buf = mb;
        b->byte_size = byte_size;
        ctx->allocated_bytes += byte_size;
        return b;
    }
}

void blood_gpu_free(blood_gpu_ctx_t *ctx, blood_gpu_buf_t *buf) {
    if (!buf) return;
    @autoreleasepool {
        if (ctx && ctx->allocated_bytes >= buf->byte_size) {
            ctx->allocated_bytes -= buf->byte_size;
        }
        buf->buf = nil;
        free(buf);
    }
}

int32_t blood_gpu_upload(blood_gpu_ctx_t *ctx, blood_gpu_buf_t *buf, const void *src, uint64_t bytes) {
    (void)ctx;
    if (!buf || !src || bytes > buf->byte_size) return -1;
    memcpy([buf->buf contents], src, (size_t)bytes);
    return 0;
}

int32_t blood_gpu_download(blood_gpu_ctx_t *ctx, blood_gpu_buf_t *buf, void *dst, uint64_t bytes) {
    if (!buf || !dst || bytes > buf->byte_size) return -1;
    if (ctx && ctx->pending_cmd) {
        if (blood_gpu_sync(ctx) != 0) return -1;
    }
    memcpy(dst, [buf->buf contents], (size_t)bytes);
    return 0;
}

blood_gpu_pipe_t *blood_gpu_load_pipeline(blood_gpu_ctx_t *ctx, const uint8_t *code, uint64_t code_len, const char *entry) {
    if (!ctx || !code || code_len == 0 || !entry) return NULL;
    @autoreleasepool {
        NSString *src = [[NSString alloc] initWithBytes:code length:(NSUInteger)code_len encoding:NSUTF8StringEncoding];
        if (!src) return NULL;
        NSError *err = nil;
        id<MTLLibrary> lib = [ctx->device newLibraryWithSource:src options:nil error:&err];
        if (!lib) return NULL;
        NSString *fn_name = [NSString stringWithUTF8String:entry];
        id<MTLFunction> fn = [lib newFunctionWithName:fn_name];
        if (!fn) return NULL;
        id<MTLComputePipelineState> pso = [ctx->device newComputePipelineStateWithFunction:fn error:&err];
        if (!pso) return NULL;
        blood_gpu_pipe_t *p = (blood_gpu_pipe_t *)calloc(1, sizeof(blood_gpu_pipe_t));
        if (!p) return NULL;
        p->pso = pso;
        p->max_threads = (uint32_t)pso.maxTotalThreadsPerThreadgroup;
        return p;
    }
}

void blood_gpu_free_pipeline(blood_gpu_ctx_t *ctx, blood_gpu_pipe_t *pipe) {
    (void)ctx;
    if (!pipe) return;
    @autoreleasepool {
        pipe->pso = nil;
        free(pipe);
    }
}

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
) {
    if (!ctx || !pipe) return -1;
    @autoreleasepool {
        if (!ctx->pending_cmd) {
            ctx->pending_cmd = [ctx->queue commandBuffer];
            ctx->batch_start_ns = now_ns();
        }
        id<MTLComputeCommandEncoder> enc = [ctx->pending_cmd computeCommandEncoder];
        if (!enc) return -1;
        [enc setComputePipelineState:pipe->pso];
        for (uint32_t i = 0; i < n_buffers; ++i) {
            if (buffers && buffers[i]) {
                [enc setBuffer:buffers[i]->buf offset:0 atIndex:i];
            }
        }
        if (push_params && push_bytes > 0) {
            [enc setBytes:push_params length:push_bytes atIndex:n_buffers];
        }
        NSUInteger tg_x = pipe->max_threads >= 64 ? 64 : pipe->max_threads;
        if (tg_x == 0) tg_x = 1;
        MTLSize grid = MTLSizeMake(gx, gy > 0 ? gy : 1, gz > 0 ? gz : 1);
        MTLSize tgs = MTLSizeMake(tg_x, 1, 1);
        [enc dispatchThreads:grid threadsPerThreadgroup:tgs];
        [enc endEncoding];

        uint64_t elapsed_ms = (now_ns() - ctx->batch_start_ns) / 1000000ULL;
        if (elapsed_ms >= ctx->batch_ms_cap) {
            return blood_gpu_sync(ctx);
        }
        return 0;
    }
}

int32_t blood_gpu_sync(blood_gpu_ctx_t *ctx) {
    if (!ctx) return -1;
    @autoreleasepool {
        if (!ctx->pending_cmd) return 0;
        [ctx->pending_cmd commit];
        [ctx->pending_cmd waitUntilCompleted];
        BOOL ok = (ctx->pending_cmd.status == MTLCommandBufferStatusCompleted);
        ctx->pending_cmd = nil;
        return ok ? 0 : -1;
    }
}
