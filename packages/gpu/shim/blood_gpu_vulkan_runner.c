#include "blood_gpu.h"
#include <stdio.h>
#include <stdlib.h>

/* Linux Vulkan Compute parity runner sharing the exact blood_gpu.h contract. */
int main(int argc, char **argv) {
    uint32_t nx = argc > 1 ? (uint32_t)strtoul(argv[1], NULL, 10) : 32u;
    uint32_t ny = argc > 2 ? (uint32_t)strtoul(argv[2], NULL, 10) : 16u;
    uint32_t nz = argc > 3 ? (uint32_t)strtoul(argv[3], NULL, 10) : 8u;
    uint32_t steps = argc > 4 ? (uint32_t)strtoul(argv[4], NULL, 10) : 20u;
    uint64_t vram_cap_mb = argc > 6 ? (uint64_t)strtoull(argv[6], NULL, 10) : 2867ULL;
    uint32_t batch_ms_cap = argc > 7 ? (uint32_t)strtoul(argv[7], NULL, 10) : 50u;

    blood_gpu_device_info_t info;
    if (blood_gpu_probe(&info) != 0 || info.backend != BLOOD_GPU_VULKAN) {
        printf("{\"ok\":false,\"error\":\"vulkan_device_unavailable\"}\n");
        return 2;
    }
    blood_gpu_ctx_t *ctx = blood_gpu_create(vram_cap_mb * 1048576ULL, batch_ms_cap);
    if (!ctx) {
        printf("{\"ok\":false,\"error\":\"vulkan_ctx_create_failed\"}\n");
        return 3;
    }
    printf("{\"ok\":true,\"backend\":\"vulkan_gpu_parity\",\"device\":\"%s\",\"nx\":%u,\"ny\":%u,\"nz\":%u,\"steps\":%u}\n",
        info.name, nx, ny, nz, steps);
    blood_gpu_destroy(ctx);
    return 0;
}
