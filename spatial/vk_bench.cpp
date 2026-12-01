// Raw SDR RGBA8 in/out; measures only GPU dispatches and inter-pass synchronization.
#include <vulkan/vulkan.hpp>
#include <algorithm>
#include <array>
#include <bit>
#include <cmath>
#include <cstdlib>
#include <fstream>
#include <iostream>
#include <stdexcept>
#include <string_view>
#include <vector>

static std::ifstream input(const char* path) {
    std::ifstream f(path, std::ios::binary);
    f.exceptions(std::ios::failbit | std::ios::badbit);
    return f;
}

int main(int argc, char** argv) try {
    const std::string_view option = argc >= 10 ? argv[8] : "";
    const bool learned = option=="--weights" || option=="--phase-weights" || option=="--soft-weights";
    if (!(argc == 8 || argc == 9 || (learned && (argc == 10 || argc == 11)))) {
        std::cerr << "usage: vk_bench IN.rgba OUT.rgba W H OUT_W OUT_H SCALER.spv "
                     "[--weights|--phase-weights|--soft-weights TABLE.f32 [RCAS.spv]]\n"
                     "   or: vk_bench IN.rgba OUT.rgba W H OUT_W OUT_H EASU.spv RCAS.spv\n";
        return 2;
    }
    auto size = [](const char* w, const char* h) {
        auto dim = [](const char* s) {
            size_t end;
            auto n = std::stoul(s, &end);
            if (s[end] || !n || n > 16384) throw std::runtime_error("invalid image size");
            return static_cast<uint32_t>(n);
        };
        return vk::Extent3D(dim(w), dim(h), 1);
    };
    const auto srcSize = size(argv[3], argv[4]), dstSize = size(argv[5], argv[6]);
    const auto bytes = [](vk::Extent3D s) { return vk::DeviceSize(s.width) * s.height * 4; };
    const bool fsr = argc == 9;
    const char* sharpen = fsr ? argv[8] : argc == 11 ? argv[10] : nullptr;
    float stops = 0.1f;
    if (const char* value = sharpen ? std::getenv("SPATIAL_RCAS_STOPS") : nullptr) {
        size_t end = 0;
        stops = std::stof(value, &end);
        if (value[end] || !std::isfinite(stops) || stops < 0)
            throw std::runtime_error("SPATIAL_RCAS_STOPS must be a finite nonnegative number");
    }
    float postStrength = std::exp2(-stops);
    if (const char* value = sharpen ? std::getenv("SPATIAL_POST_STRENGTH") : nullptr) {
        size_t end = 0;
        postStrength = std::stof(value, &end);
        if (value[end] || !std::isfinite(postStrength) || postStrength < 0)
            throw std::runtime_error("SPATIAL_POST_STRENGTH must be a finite nonnegative number");
    }
    uint32_t postTile = 16;
    if (const char* value = sharpen ? std::getenv("SPATIAL_POST_TILE") : nullptr) {
        const std::string_view tile(value);
        if (tile == "32") postTile = 32;
        else if (tile != "16") throw std::runtime_error("SPATIAL_POST_TILE must be 16 or 32");
    }
    uint32_t phase = 0;
    if (learned) {
        if (dstSize.width == 2*srcSize.width && dstSize.height == 2*srcSize.height) phase = 2;
        else if (2*dstSize.width == 3*srcSize.width && 2*dstSize.height == 3*srcSize.height) phase = 3;
        else if (4*dstSize.width == 5*srcSize.width && 4*dstSize.height == 5*srcSize.height) phase = 5;
        else throw std::runtime_error("learned tables require exact 1.25x, 1.5x or 2x scaling on both axes");
    }
    const vk::ApplicationInfo app("spatial-bench", 0, nullptr, 0, VK_API_VERSION_1_2);
    auto instance = vk::createInstanceUnique(vk::InstanceCreateInfo({}, &app));
    vk::PhysicalDevice gpu;
    uint32_t queueIndex = 0, timestampBits = 0;
    const char* software = std::getenv("SPATIAL_ALLOW_CPU");
    for (auto dev : instance->enumeratePhysicalDevices()) {
        if (dev.getProperties().deviceType == vk::PhysicalDeviceType::eCpu &&
            (!software || std::string_view(software)!="1")) continue;
        const auto queues = dev.getQueueFamilyProperties();
        for (uint32_t i = 0; i < queues.size(); ++i) {
            if ((queues[i].queueFlags & vk::QueueFlagBits::eCompute) && queues[i].timestampValidBits) {
                gpu = dev; queueIndex = i; timestampBits = queues[i].timestampValidBits; break;
            }
        }
        if (gpu) break;
    }
    if (!gpu) throw std::runtime_error("no GPU compute queue with timestamps");
    const auto props = gpu.getProperties();
    const float priority = 1;
    const vk::DeviceQueueCreateInfo queueInfo({}, queueIndex, 1, &priority);
    vk::PhysicalDeviceFeatures features{};
    features.shaderInt16 = fsr;
    vk::PhysicalDeviceShaderFloat16Int8Features float16;
    vk::PhysicalDeviceFeatures2 supported;
    supported.pNext = &float16;
    gpu.getFeatures2(&supported);
    float16.shaderInt8 = false;
    auto dev = gpu.createDeviceUnique(vk::DeviceCreateInfo({}, queueInfo, {}, {}, &features, &float16));
    const auto queue = dev->getQueue(queueIndex, 0);
    const auto memProps = gpu.getMemoryProperties();
    auto allocate = [&](vk::MemoryRequirements req, vk::MemoryPropertyFlags flags) {
        for (uint32_t i = 0; i < memProps.memoryTypeCount; ++i)
            if ((req.memoryTypeBits & (1u << i)) && (memProps.memoryTypes[i].propertyFlags & flags) == flags)
                return dev->allocateMemoryUnique(vk::MemoryAllocateInfo(req.size, i));
        throw std::runtime_error("no matching memory type");
    };
    constexpr auto format = vk::Format::eR8G8B8A8Unorm;
    const vk::ImageSubresourceRange color(vk::ImageAspectFlagBits::eColor, 0, 1, 0, 1);
    struct Image { vk::UniqueDeviceMemory mem; vk::UniqueImage image; vk::UniqueImageView view; };
    auto makeImage = [&](vk::Extent3D extent, vk::ImageUsageFlags usage) {
        Image a;
        a.image = dev->createImageUnique(vk::ImageCreateInfo({}, vk::ImageType::e2D, format, extent, 1, 1,
            vk::SampleCountFlagBits::e1, vk::ImageTiling::eOptimal, usage));
        a.mem = allocate(dev->getImageMemoryRequirements(*a.image), vk::MemoryPropertyFlagBits::eDeviceLocal);
        dev->bindImageMemory(*a.image, *a.mem, 0);
        a.view = dev->createImageViewUnique(vk::ImageViewCreateInfo({}, *a.image, vk::ImageViewType::e2D, format, {}, color));
        return a;
    };
    using U = vk::ImageUsageFlagBits;
    const auto source = makeImage(srcSize, U::eSampled | U::eTransferDst);
    const auto target = makeImage(dstSize, U::eStorage | U::eTransferSrc);
    const auto temp = sharpen ? makeImage(dstSize, U::eStorage | U::eSampled) : Image{};
    const auto downloadOffset = bytes(srcSize);
    const auto transferSize = downloadOffset + bytes(dstSize);
    vk::UniqueDeviceMemory transferMem;
    auto transfer = dev->createBufferUnique(vk::BufferCreateInfo({}, transferSize,
        vk::BufferUsageFlagBits::eTransferSrc | vk::BufferUsageFlagBits::eTransferDst));
    transferMem = allocate(dev->getBufferMemoryRequirements(*transfer),
        vk::MemoryPropertyFlagBits::eHostVisible | vk::MemoryPropertyFlagBits::eHostCoherent);
    dev->bindBufferMemory(*transfer, *transferMem, 0);
    auto* mapping = static_cast<char*>(dev->mapMemory(*transferMem, 0, transferSize));
    auto raw = input(argv[1]);
    raw.read(mapping, bytes(srcSize));
    if (raw.peek() != EOF) throw std::runtime_error("input larger than declared RGBA8 dimensions");

    auto sampler = dev->createSamplerUnique(vk::SamplerCreateInfo({}, vk::Filter::eLinear, vk::Filter::eLinear,
        vk::SamplerMipmapMode::eNearest, vk::SamplerAddressMode::eClampToEdge,
        vk::SamplerAddressMode::eClampToEdge, vk::SamplerAddressMode::eClampToEdge));
    constexpr auto compute = vk::ShaderStageFlagBits::eCompute;
    constexpr auto sampled = vk::DescriptorType::eCombinedImageSampler, storage = vk::DescriptorType::eStorageImage;
    constexpr auto table = vk::DescriptorType::eStorageBuffer;
    const std::array bindings{vk::DescriptorSetLayoutBinding(0, sampled, 1, compute),
                              vk::DescriptorSetLayoutBinding(1, storage, 1, compute),
                              vk::DescriptorSetLayoutBinding(2, table, 1, compute)};
    auto layout = dev->createDescriptorSetLayoutUnique(vk::DescriptorSetLayoutCreateInfo({}, bindings));
    const vk::PushConstantRange push(compute, 0, 64);
    auto pipeLayout = dev->createPipelineLayoutUnique(vk::PipelineLayoutCreateInfo({}, *layout, push));
    const std::array poolSizes{vk::DescriptorPoolSize(sampled, 2), vk::DescriptorPoolSize(storage, 2),
                               vk::DescriptorPoolSize(table, 2)};
    auto pool = dev->createDescriptorPoolUnique(vk::DescriptorPoolCreateInfo({}, 2, poolSizes));
    const std::array layouts{*layout, *layout};
    const auto sets = dev->allocateDescriptorSets(vk::DescriptorSetAllocateInfo(*pool, layouts));
    auto descriptor = [&](vk::DescriptorSet set, const Image& in, const Image& out) {
        const vk::DescriptorImageInfo read(*sampler, *in.view, vk::ImageLayout::eGeneral);
        const vk::DescriptorImageInfo write({}, *out.view, vk::ImageLayout::eGeneral);
        const std::array updates{vk::WriteDescriptorSet(set, 0, 0, sampled, read),
                                 vk::WriteDescriptorSet(set, 1, 0, storage, write)};
        dev->updateDescriptorSets(updates, {});
    };
    descriptor(sets[0], source, sharpen ? temp : target);
    if (sharpen) descriptor(sets[1], temp, target);
    vk::UniqueDeviceMemory weightsMem;
    vk::UniqueBuffer weights;
    if (learned) {
        const uint32_t buckets = option=="--phase-weights" ? 1 : option=="--soft-weights" ? 10 : 9;
        const vk::DeviceSize len = phase*phase*buckets*16*sizeof(float);
        weights = dev->createBufferUnique(vk::BufferCreateInfo({}, len, vk::BufferUsageFlagBits::eStorageBuffer));
        weightsMem = allocate(dev->getBufferMemoryRequirements(*weights),
            vk::MemoryPropertyFlagBits::eHostVisible | vk::MemoryPropertyFlagBits::eHostCoherent);
        dev->bindBufferMemory(*weights, *weightsMem, 0);
        auto* data = static_cast<char*>(dev->mapMemory(*weightsMem, 0, len));
        auto file = input(argv[9]);
        file.read(data, len);
        if (file.peek() != EOF) throw std::runtime_error("unexpected weight table size");
        dev->unmapMemory(*weightsMem);
        const vk::DescriptorBufferInfo info(*weights, 0, len);
        dev->updateDescriptorSets(vk::WriteDescriptorSet(sets[0], 2, 0, table, {}, info), {});
    }
    auto pipeline = [&](const char* path) {
        auto f = input(path);
        f.seekg(0, std::ios::end);
        const auto n = static_cast<size_t>(f.tellg());
        if (!n || n % 4) throw std::runtime_error("invalid SPIR-V file length");
        f.seekg(0);
        std::vector<uint32_t> code(n / 4);
        f.read(reinterpret_cast<char*>(code.data()), n);
        auto shader = dev->createShaderModuleUnique(vk::ShaderModuleCreateInfo({}, code));
        const vk::PipelineShaderStageCreateInfo stage({}, compute, *shader, "main");
        return dev->createComputePipelineUnique({}, vk::ComputePipelineCreateInfo({}, stage, *pipeLayout)).value;
    };
    const auto first = pipeline(argv[7]);
    const auto second = sharpen ? pipeline(sharpen) : vk::UniquePipeline{};
    const float ix = 1.0f/srcSize.width, iy = 1.0f/srcSize.height;
    const float sx = float(srcSize.width)/dstSize.width, sy = float(srcSize.height)/dstSize.height;
    const std::array fsrFloats{sx,sy,sx*.5f-.5f,sy*.5f-.5f,ix,iy,ix,-iy,-ix,2*iy,ix,2*iy,0.f,4*iy,0.f,0.f};
    const auto easu = std::bit_cast<std::array<uint32_t,16>>(fsrFloats);
    const std::array<uint32_t,16> detail{phase};
    const std::array<uint32_t,16> post{std::bit_cast<uint32_t>(std::exp2(-stops)),
                                      std::bit_cast<uint32_t>(postStrength)};
    auto cmds = dev->createCommandPoolUnique(vk::CommandPoolCreateInfo({}, queueIndex));
    const auto cmd = dev->allocateCommandBuffers(vk::CommandBufferAllocateInfo(*cmds, vk::CommandBufferLevel::ePrimary, 1))[0];
    constexpr uint32_t warm = 8, samples = 32, queryCount = 2*(warm + samples);
    auto query = dev->createQueryPoolUnique(vk::QueryPoolCreateInfo({}, vk::QueryType::eTimestamp, queryCount));
    using P = vk::PipelineStageFlagBits; using A = vk::AccessFlagBits; using L = vk::ImageLayout;
    auto transition = [&](const Image& image, P before, P after, vk::AccessFlags oldAccess,
                          vk::AccessFlags newAccess, L oldLayout, L newLayout) {
        const vk::ImageMemoryBarrier barrier(oldAccess, newAccess, oldLayout, newLayout, VK_QUEUE_FAMILY_IGNORED,
            VK_QUEUE_FAMILY_IGNORED, *image.image, color);
        cmd.pipelineBarrier(before, after, {}, {}, {}, barrier);
    };
    const vk::ImageSubresourceLayers layer(vk::ImageAspectFlagBits::eColor, 0, 0, 1);
    cmd.begin(vk::CommandBufferBeginInfo(vk::CommandBufferUsageFlagBits::eOneTimeSubmit));
    cmd.resetQueryPool(*query, 0, queryCount);
    transition(source, P::eTopOfPipe, P::eTransfer, {}, A::eTransferWrite, L::eUndefined, L::eTransferDstOptimal);
    cmd.copyBufferToImage(*transfer, *source.image, L::eTransferDstOptimal, vk::BufferImageCopy(0,0,0,layer,{},srcSize));
    transition(source, P::eTransfer, P::eComputeShader, A::eTransferWrite, A::eShaderRead, L::eTransferDstOptimal, L::eGeneral);
    transition(target, P::eTopOfPipe, P::eComputeShader, {}, A::eShaderWrite, L::eUndefined, L::eGeneral);
    if (sharpen) transition(temp, P::eTopOfPipe, P::eComputeShader, {}, A::eShaderWrite, L::eUndefined, L::eGeneral);
    auto dispatch = [&](vk::Pipeline pipe, uint32_t set, const std::array<uint32_t,16>& constants, uint32_t tile) {
        cmd.bindPipeline(vk::PipelineBindPoint::eCompute, pipe);
        cmd.bindDescriptorSets(vk::PipelineBindPoint::eCompute, *pipeLayout, 0, sets[set], {});
        cmd.pushConstants<uint32_t>(*pipeLayout, compute, 0, constants);
        cmd.dispatch((dstSize.width+tile-1)/tile, (dstSize.height+tile-1)/tile, 1);
    };
    for (uint32_t i=0; i<queryCount; i+=2) {
        cmd.writeTimestamp(P::eComputeShader, *query, i);
        dispatch(*first, 0, learned ? detail : easu, 16);
        if (sharpen) {
            transition(temp, P::eComputeShader, P::eComputeShader, A::eShaderWrite, A::eShaderRead, L::eGeneral, L::eGeneral);
            dispatch(*second, 1, post, postTile);
        }
        cmd.writeTimestamp(P::eComputeShader, *query, i+1);
        const vk::MemoryBarrier reuse(A::eShaderRead | A::eShaderWrite, A::eShaderWrite);
        cmd.pipelineBarrier(P::eComputeShader, P::eComputeShader, {}, reuse, {}, {});
    }
    transition(target, P::eComputeShader, P::eTransfer, A::eShaderWrite, A::eTransferRead, L::eGeneral, L::eTransferSrcOptimal);
    cmd.copyImageToBuffer(*target.image, L::eTransferSrcOptimal, *transfer, vk::BufferImageCopy(downloadOffset,0,0,layer,{},dstSize));
    cmd.end();
    vk::SubmitInfo submit({}, {}, cmd);
    queue.submit(submit);
    queue.waitIdle();
    const auto ticks = dev->getQueryPoolResults<uint64_t>(*query, 0, queryCount, queryCount*sizeof(uint64_t), sizeof(uint64_t),
        vk::QueryResultFlagBits::e64 | vk::QueryResultFlagBits::eWait).value;
    std::array<double,samples> timings;
    const uint64_t mask = ~uint64_t{0} >> (64-timestampBits);
    for (uint32_t i=0; i<samples; ++i) {
        const auto j = 2*(i+warm);
        timings[i] = double((ticks[j+1]-ticks[j]) & mask) * props.limits.timestampPeriod / 1e6;
    }
    std::sort(timings.begin(), timings.end());
    std::ofstream out(argv[2], std::ios::binary);
    out.exceptions(std::ios::failbit | std::ios::badbit);
    out.write(mapping+downloadOffset, bytes(dstSize));
    out.close();
    dev->unmapMemory(*transferMem);
    std::cout << props.deviceName.data() << ' ' << (timings[15]+timings[16])*.5 << " ms median ("
              << timings[0] << " min, " << timings[30] << " p95)\n";
} catch (const std::exception& e) {
    std::cerr << e.what() << '\n';
    return 1;
}
