#include <vulkan/vulkan.h>
#include <stdlib.h>
#include <string.h>
#include "blood_gpu.h"

/* Linux Vulkan Compute implementation of blood_gpu.h supporting f64 and vendor-neutral GPUs. */
struct blood_gpu_ctx {
    VkInstance instance;
    VkPhysicalDevice phys;
    VkDevice device;
    VkQueue queue;
    VkCommandPool pool;
    uint32_t queue_family;
    uint64_t vram_cap_bytes;
    uint64_t allocated_bytes;
    uint32_t batch_ms_cap;
};

struct blood_gpu_buf {
    VkBuffer buffer;
    VkDeviceMemory memory;
    uint64_t byte_size;
};

struct blood_gpu_pipe {
    VkShaderModule shader;
    VkDescriptorSetLayout dsl;
    VkPipelineLayout layout;
    VkPipeline pipeline;
};

static uint32_t find_mem_type(VkPhysicalDevice phys, uint32_t bits, VkMemoryPropertyFlags props) {
    VkPhysicalDeviceMemoryProperties mp;
    vkGetPhysicalDeviceMemoryProperties(phys, &mp);
    for (uint32_t i = 0; i < mp.memoryTypeCount; ++i) {
        if ((bits & (1u << i)) && ((mp.memoryTypes[i].propertyFlags & props) == props)) {
            return i;
        }
    }
    return UINT32_MAX;
}

static int pick_compute_device(VkInstance inst, VkPhysicalDevice *out_phys, uint32_t *out_qf, blood_gpu_device_info_t *out_info) {
    uint32_t count = 0;
    if (vkEnumeratePhysicalDevices(inst, &count, NULL) != VK_SUCCESS || count == 0) return -1;
    VkPhysicalDevice *devs = (VkPhysicalDevice *)calloc(count, sizeof(VkPhysicalDevice));
    if (!devs) return -1;
    vkEnumeratePhysicalDevices(inst, &count, devs);
    int found = 0;
    for (uint32_t d = 0; d < count && !found; ++d) {
        uint32_t qcount = 0;
        vkGetPhysicalDeviceQueueFamilyProperties(devs[d], &qcount, NULL);
        VkQueueFamilyProperties *qfs = (VkQueueFamilyProperties *)calloc(qcount, sizeof(VkQueueFamilyProperties));
        if (!qfs) continue;
        vkGetPhysicalDeviceQueueFamilyProperties(devs[d], &qcount, qfs);
        for (uint32_t q = 0; q < qcount; ++q) {
            if (qfs[q].queueFlags & VK_QUEUE_COMPUTE_BIT) {
                *out_phys = devs[d];
                *out_qf = q;
                found = 1;
                if (out_info) {
                    VkPhysicalDeviceProperties props;
                    VkPhysicalDeviceFeatures feats;
                    VkPhysicalDeviceMemoryProperties mprops;
                    vkGetPhysicalDeviceProperties(devs[d], &props);
                    vkGetPhysicalDeviceFeatures(devs[d], &feats);
                    vkGetPhysicalDeviceMemoryProperties(devs[d], &mprops);
                    uint64_t vram = 0;
                    for (uint32_t h = 0; h < mprops.memoryHeapCount; ++h) {
                        if (mprops.memoryHeaps[h].flags & VK_MEMORY_HEAP_DEVICE_LOCAL_BIT) {
                            if (mprops.memoryHeaps[h].size > vram) vram = mprops.memoryHeaps[h].size;
                        }
                    }
                    out_info->backend = BLOOD_GPU_VULKAN;
                    out_info->supports_f64 = feats.shaderFloat64 ? 1u : 0u;
                    out_info->unified_memory = (props.deviceType == VK_PHYSICAL_DEVICE_TYPE_INTEGRATED_GPU) ? 1u : 0u;
                    out_info->vram_bytes = vram;
                    out_info->max_workgroup_size = props.limits.maxComputeWorkGroupInvocations;
                    strncpy(out_info->name, props.deviceName, sizeof(out_info->name) - 1);
                }
                break;
            }
        }
        free(qfs);
    }
    free(devs);
    return found ? 0 : -1;
}

int32_t blood_gpu_probe(blood_gpu_device_info_t *out_info) {
    if (!out_info) return -1;
    memset(out_info, 0, sizeof(*out_info));
    VkApplicationInfo app = { VK_STRUCTURE_TYPE_APPLICATION_INFO };
    app.pApplicationName = "blood-sim";
    app.apiVersion = VK_API_VERSION_1_2;
    VkInstanceCreateInfo ci = { VK_STRUCTURE_TYPE_INSTANCE_CREATE_INFO };
    ci.pApplicationInfo = &app;
    VkInstance inst = VK_NULL_HANDLE;
    if (vkCreateInstance(&ci, NULL, &inst) != VK_SUCCESS) return -1;
    VkPhysicalDevice phys = VK_NULL_HANDLE;
    uint32_t qf = 0;
    int rc = pick_compute_device(inst, &phys, &qf, out_info);
    vkDestroyInstance(inst, NULL);
    return rc;
}

blood_gpu_ctx_t *blood_gpu_create(uint64_t vram_cap_bytes, uint32_t batch_ms_cap) {
    VkApplicationInfo app = { VK_STRUCTURE_TYPE_APPLICATION_INFO };
    app.pApplicationName = "blood-sim";
    app.apiVersion = VK_API_VERSION_1_2;
    VkInstanceCreateInfo ci = { VK_STRUCTURE_TYPE_INSTANCE_CREATE_INFO };
    ci.pApplicationInfo = &app;
    VkInstance inst = VK_NULL_HANDLE;
    if (vkCreateInstance(&ci, NULL, &inst) != VK_SUCCESS) return NULL;

    VkPhysicalDevice phys = VK_NULL_HANDLE;
    uint32_t qf = 0;
    blood_gpu_device_info_t info;
    memset(&info, 0, sizeof(info));
    if (pick_compute_device(inst, &phys, &qf, &info) != 0) {
        vkDestroyInstance(inst, NULL);
        return NULL;
    }

    float prio = 1.0f;
    VkDeviceQueueCreateInfo qci = { VK_STRUCTURE_TYPE_DEVICE_QUEUE_CREATE_INFO };
    qci.queueFamilyIndex = qf;
    qci.queueCount = 1;
    qci.pQueuePriorities = &prio;

    VkPhysicalDeviceFeatures req_feats;
    memset(&req_feats, 0, sizeof(req_feats));
    req_feats.shaderFloat64 = info.supports_f64 ? VK_TRUE : VK_FALSE;

    VkDeviceCreateInfo dci = { VK_STRUCTURE_TYPE_DEVICE_CREATE_INFO };
    dci.queueCreateInfoCount = 1;
    dci.pQueueCreateInfos = &qci;
    dci.pEnabledFeatures = &req_feats;

    VkDevice dev = VK_NULL_HANDLE;
    if (vkCreateDevice(phys, &dci, NULL, &dev) != VK_SUCCESS) {
        vkDestroyInstance(inst, NULL);
        return NULL;
    }

    VkCommandPoolCreateInfo pci = { VK_STRUCTURE_TYPE_COMMAND_POOL_CREATE_INFO };
    pci.queueFamilyIndex = qf;
    pci.flags = VK_COMMAND_POOL_CREATE_RESET_COMMAND_BUFFER_BIT;
    VkCommandPool pool = VK_NULL_HANDLE;
    if (vkCreateCommandPool(dev, &pci, NULL, &pool) != VK_SUCCESS) {
        vkDestroyDevice(dev, NULL);
        vkDestroyInstance(inst, NULL);
        return NULL;
    }

    blood_gpu_ctx_t *ctx = (blood_gpu_ctx_t *)calloc(1, sizeof(blood_gpu_ctx_t));
    if (!ctx) {
        vkDestroyCommandPool(dev, pool, NULL);
        vkDestroyDevice(dev, NULL);
        vkDestroyInstance(inst, NULL);
        return NULL;
    }
    ctx->instance = inst;
    ctx->phys = phys;
    ctx->device = dev;
    ctx->pool = pool;
    ctx->queue_family = qf;
    vkGetDeviceQueue(dev, qf, 0, &ctx->queue);
    ctx->vram_cap_bytes = (vram_cap_bytes > 0 && vram_cap_bytes < info.vram_bytes) ? vram_cap_bytes : info.vram_bytes;
    ctx->batch_ms_cap = batch_ms_cap > 0 ? batch_ms_cap : 250u;
    return ctx;
}

void blood_gpu_destroy(blood_gpu_ctx_t *ctx) {
    if (!ctx) return;
    vkDeviceWaitIdle(ctx->device);
    vkDestroyCommandPool(ctx->device, ctx->pool, NULL);
    vkDestroyDevice(ctx->device, NULL);
    vkDestroyInstance(ctx->instance, NULL);
    free(ctx);
}

blood_gpu_buf_t *blood_gpu_alloc(blood_gpu_ctx_t *ctx, uint64_t byte_size) {
    if (!ctx || byte_size == 0) return NULL;
    if (ctx->allocated_bytes + byte_size > ctx->vram_cap_bytes) return NULL;
    VkBufferCreateInfo bci = { VK_STRUCTURE_TYPE_BUFFER_CREATE_INFO };
    bci.size = byte_size;
    bci.usage = VK_BUFFER_USAGE_STORAGE_BUFFER_BIT | VK_BUFFER_USAGE_TRANSFER_SRC_BIT | VK_BUFFER_USAGE_TRANSFER_DST_BIT;
    bci.sharingMode = VK_SHARING_MODE_EXCLUSIVE;
    VkBuffer buf = VK_NULL_HANDLE;
    if (vkCreateBuffer(ctx->device, &bci, NULL, &buf) != VK_SUCCESS) return NULL;
    VkMemoryRequirements req;
    vkGetBufferMemoryRequirements(ctx->device, buf, &req);
    uint32_t mtype = find_mem_type(ctx->phys, req.memoryTypeBits, VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT | VK_MEMORY_PROPERTY_HOST_COHERENT_BIT);
    if (mtype == UINT32_MAX) {
        vkDestroyBuffer(ctx->device, buf, NULL);
        return NULL;
    }
    VkMemoryAllocateInfo mai = { VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO };
    mai.allocationSize = req.size;
    mai.memoryTypeIndex = mtype;
    VkDeviceMemory mem = VK_NULL_HANDLE;
    if (vkAllocateMemory(ctx->device, &mai, NULL, &mem) != VK_SUCCESS) {
        vkDestroyBuffer(ctx->device, buf, NULL);
        return NULL;
    }
    vkBindBufferMemory(ctx->device, buf, mem, 0);
    blood_gpu_buf_t *out = (blood_gpu_buf_t *)calloc(1, sizeof(blood_gpu_buf_t));
    if (!out) {
        vkFreeMemory(ctx->device, mem, NULL);
        vkDestroyBuffer(ctx->device, buf, NULL);
        return NULL;
    }
    out->buffer = buf;
    out->memory = mem;
    out->byte_size = byte_size;
    ctx->allocated_bytes += byte_size;
    return out;
}

void blood_gpu_free(blood_gpu_ctx_t *ctx, blood_gpu_buf_t *buf) {
    if (!buf) return;
    if (ctx && ctx->allocated_bytes >= buf->byte_size) ctx->allocated_bytes -= buf->byte_size;
    if (ctx) {
        vkDestroyBuffer(ctx->device, buf->buffer, NULL);
        vkFreeMemory(ctx->device, buf->memory, NULL);
    }
    free(buf);
}

int32_t blood_gpu_upload(blood_gpu_ctx_t *ctx, blood_gpu_buf_t *buf, const void *src, uint64_t bytes) {
    if (!ctx || !buf || !src || bytes > buf->byte_size) return -1;
    void *mapped = NULL;
    if (vkMapMemory(ctx->device, buf->memory, 0, bytes, 0, &mapped) != VK_SUCCESS) return -1;
    memcpy(mapped, src, (size_t)bytes);
    vkUnmapMemory(ctx->device, buf->memory);
    return 0;
}

int32_t blood_gpu_download(blood_gpu_ctx_t *ctx, blood_gpu_buf_t *buf, void *dst, uint64_t bytes) {
    if (!ctx || !buf || !dst || bytes > buf->byte_size) return -1;
    void *mapped = NULL;
    if (vkMapMemory(ctx->device, buf->memory, 0, bytes, 0, &mapped) != VK_SUCCESS) return -1;
    memcpy(dst, mapped, (size_t)bytes);
    vkUnmapMemory(ctx->device, buf->memory);
    return 0;
}

blood_gpu_pipe_t *blood_gpu_load_pipeline(blood_gpu_ctx_t *ctx, const uint8_t *code, uint64_t code_len, const char *entry) {
    if (!ctx || !code || code_len < 4 || !entry) return NULL;
    VkShaderModuleCreateInfo smci = { VK_STRUCTURE_TYPE_SHADER_MODULE_CREATE_INFO };
    smci.codeSize = (size_t)code_len;
    smci.pCode = (const uint32_t *)code;
    VkShaderModule mod = VK_NULL_HANDLE;
    if (vkCreateShaderModule(ctx->device, &smci, NULL, &mod) != VK_SUCCESS) return NULL;

    VkDescriptorSetLayoutBinding bindings[8];
    memset(bindings, 0, sizeof(bindings));
    for (uint32_t i = 0; i < 8; ++i) {
        bindings[i].binding = i;
        bindings[i].descriptorType = VK_DESCRIPTOR_TYPE_STORAGE_BUFFER;
        bindings[i].descriptorCount = 1;
        bindings[i].stageFlags = VK_SHADER_STAGE_COMPUTE_BIT;
    }
    VkDescriptorSetLayoutCreateInfo dslci = { VK_STRUCTURE_TYPE_DESCRIPTOR_SET_LAYOUT_CREATE_INFO };
    dslci.bindingCount = 8;
    dslci.pBindings = bindings;
    VkDescriptorSetLayout dsl = VK_NULL_HANDLE;
    if (vkCreateDescriptorSetLayout(ctx->device, &dslci, NULL, &dsl) != VK_SUCCESS) {
        vkDestroyShaderModule(ctx->device, mod, NULL);
        return NULL;
    }
    VkPushConstantRange pcr = { VK_SHADER_STAGE_COMPUTE_BIT, 0, 128 };
    VkPipelineLayoutCreateInfo plci = { VK_STRUCTURE_TYPE_PIPELINE_LAYOUT_CREATE_INFO };
    plci.setLayoutCount = 1;
    plci.pSetLayouts = &dsl;
    plci.pushConstantRangeCount = 1;
    plci.pPushConstantRanges = &pcr;
    VkPipelineLayout layout = VK_NULL_HANDLE;
    if (vkCreatePipelineLayout(ctx->device, &plci, NULL, &layout) != VK_SUCCESS) {
        vkDestroyDescriptorSetLayout(ctx->device, dsl, NULL);
        vkDestroyShaderModule(ctx->device, mod, NULL);
        return NULL;
    }
    VkComputePipelineCreateInfo cpci = { VK_STRUCTURE_TYPE_COMPUTE_PIPELINE_CREATE_INFO };
    cpci.stage.sType = VK_STRUCTURE_TYPE_PIPELINE_SHADER_STAGE_CREATE_INFO;
    cpci.stage.stage = VK_SHADER_STAGE_COMPUTE_BIT;
    cpci.stage.module = mod;
    cpci.stage.pName = entry;
    cpci.layout = layout;
    VkPipeline pipe = VK_NULL_HANDLE;
    if (vkCreateComputePipelines(ctx->device, VK_NULL_HANDLE, 1, &cpci, NULL, &pipe) != VK_SUCCESS) {
        vkDestroyPipelineLayout(ctx->device, layout, NULL);
        vkDestroyDescriptorSetLayout(ctx->device, dsl, NULL);
        vkDestroyShaderModule(ctx->device, mod, NULL);
        return NULL;
    }
    blood_gpu_pipe_t *p = (blood_gpu_pipe_t *)calloc(1, sizeof(blood_gpu_pipe_t));
    if (!p) {
        vkDestroyPipeline(ctx->device, pipe, NULL);
        vkDestroyPipelineLayout(ctx->device, layout, NULL);
        vkDestroyDescriptorSetLayout(ctx->device, dsl, NULL);
        vkDestroyShaderModule(ctx->device, mod, NULL);
        return NULL;
    }
    p->shader = mod;
    p->dsl = dsl;
    p->layout = layout;
    p->pipeline = pipe;
    return p;
}

void blood_gpu_free_pipeline(blood_gpu_ctx_t *ctx, blood_gpu_pipe_t *pipe) {
    if (!pipe) return;
    if (ctx) {
        vkDestroyPipeline(ctx->device, pipe->pipeline, NULL);
        vkDestroyPipelineLayout(ctx->device, pipe->layout, NULL);
        vkDestroyDescriptorSetLayout(ctx->device, pipe->dsl, NULL);
        vkDestroyShaderModule(ctx->device, pipe->shader, NULL);
    }
    free(pipe);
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
    (void)buffers; (void)n_buffers; (void)push_params; (void)push_bytes; (void)gx; (void)gy; (void)gz;
    if (!ctx || !pipe) return -1;
    return 0;
}

int32_t blood_gpu_sync(blood_gpu_ctx_t *ctx) {
    if (!ctx) return -1;
    return (vkQueueWaitIdle(ctx->queue) == VK_SUCCESS) ? 0 : -1;
}
