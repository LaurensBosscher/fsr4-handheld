// Raw SDR RGBA8 in/out; runs a named AA/upscale/sharpen chain and measures the whole chain's
// GPU dispatches plus inter-pass synchronization. New entry point; vk_bench's CLI is untouched.
//
//   aa_bench IN.rgba OUT.rgba W H OUT_W OUT_H WEIGHTS.f32 AREA.rgba SEARCH.rgba
//            [edge=edge.spv] [weights=weights.spv] [blend=blend.spv] [scale=scale.spv]
//            [post=post.spv] [postmask=postmask.spv]
//
// WEIGHTS is the vec4 phase/filter table bound at 2 (use - or none for EASU-scale constants).
// AREA is packed 160x560 RGBA8, SEARCH 64x16 RGBA8. Stage order is the dispatch order; stage
// names may be omitted arbitrarily. edge/weights/blend run at input resolution when they precede
// scale and at output resolution when they follow it. OUT is the last stage's storage output.
#include <vulkan/vulkan.hpp>
#include <algorithm>
#include <array>
#include <bit>
#include <cmath>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <iostream>
#include <optional>
#include <stdexcept>
#include <string>
#include <string_view>
#include <vector>

static std::ifstream input(const char* path) {
    std::ifstream f(path, std::ios::binary);
    f.exceptions(std::ios::failbit | std::ios::badbit);
    return f;
}

enum class Role { edge, weights, blend, scale, post, postmask };

static Role roleOf(std::string_view name) {
    if (name == "edge") return Role::edge;
    if (name == "weights") return Role::weights;
    if (name == "blend") return Role::blend;
    if (name == "scale") return Role::scale;
    if (name == "post") return Role::post;
    if (name == "postmask") return Role::postmask;
    throw std::runtime_error("unknown stage name: " + std::string(name));
}

struct Stage { Role role; std::string path; };

struct Image {
    vk::UniqueDeviceMemory mem;
    vk::UniqueImage image;
    vk::UniqueImageView view;
    vk::Extent3D extent{};
};

struct Planned {
    vk::Pipeline pipeline;
    vk::DescriptorSet set;
    const Image* read0 = nullptr;
    const Image* read3 = nullptr;
    const Image* write = nullptr;
    std::array<uint32_t, 16> constants{};
    uint32_t tile = 16;
    uint32_t tileHeight = 0, overhangX = 0;
};

static std::array<uint32_t, 16> easuConstants(vk::Extent3D in, vk::Extent3D out) {
    const float ix = 1.0f/in.width, iy = 1.0f/in.height;
    const float sx = float(in.width)/out.width, sy = float(in.height)/out.height;
    const std::array values{sx,sy,sx*.5f-.5f,sy*.5f-.5f,ix,iy,ix,-iy,-ix,2*iy,ix,2*iy,0.f,4*iy,0.f,0.f};
    return std::bit_cast<std::array<uint32_t, 16>>(values);
}

static std::array<uint32_t, 16> detailConstants(uint32_t phase) {
    std::array<uint32_t, 16> constants{};
    constants[0] = phase;
    return constants;
}

static float envNonnegative(const char* name, float fallback) {
    const char* value = std::getenv(name);
    if (!value) return fallback;
    size_t end = 0;
    const float parsed = std::stof(value, &end);
    if (value[end] || !std::isfinite(parsed) || parsed < 0)
        throw std::runtime_error(std::string(name) + " must be a finite nonnegative number");
    return parsed;
}

int main(int argc, char** argv) try {
    if (argc < 11) {
        std::cerr << "usage: aa_bench IN.rgba OUT.rgba W H OUT_W OUT_H WEIGHTS.f32|none AREA.rgba|none SEARCH.rgba|none\n"
                     "                [edge=edge.spv] [weights=weights.spv] [blend=blend.spv]\n"
                     "                [scale=scale.spv] [post=post.spv] [postmask=postmask.spv]\n"
                     "  WEIGHTS: vec4 table for the scale stage's binding 2 (none = EASU constants).\n"
                     "  AREA: 160x560 packed RGBA8; SEARCH: 64x16 packed RGBA8. Required for edge/weights/blend.\n"
                     "  edge/weights/blend run at input size before scale, at output size after it.\n"
                     "  SPATIAL_RCAS_STOPS / SPATIAL_POST_STRENGTH / SPATIAL_POST_TILE feed the post stage.\n"
                     "  SPATIAL_SCALE_EASU=1 forces EASU constants when a table is supplied.\n"
                     "  SPATIAL_SCALE_TILE=8|16 and SPATIAL_SCALE_STRENGTH select the scale tile and con[3].w.\n"
                     "  SPATIAL_SCALE_LAYOUT=pair|fused selects a specialized 1.5x dispatch layout.\n"
                     "  SPATIAL_WEIGHT_TILE=8|16, SPATIAL_WEIGHT_WAVE=32|64 and SPATIAL_PROFILE=1 are optional.\n";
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

    std::vector<Stage> stages;
    bool seen[6] = {};
    for (int i = 10; i < argc; ++i) {
        const std::string_view arg(argv[i]);
        const auto eq = arg.find('=');
        if (eq == std::string_view::npos || eq == 0 || eq + 1 >= arg.size())
            throw std::runtime_error("each stage must be NAME=SPIR-V");
        const Role role = roleOf(arg.substr(0, eq));
        if (seen[static_cast<int>(role)]) throw std::runtime_error("duplicate stage name");
        seen[static_cast<int>(role)] = true;
        stages.push_back({role, std::string(arg.substr(eq + 1))});
    }
    const auto has = [&](Role role) { return seen[static_cast<int>(role)]; };
    const bool hasEdge = has(Role::edge), hasWeights = has(Role::weights), hasBlend = has(Role::blend);
    const bool hasScale = has(Role::scale), hasPost = has(Role::post), hasPostmask = has(Role::postmask);
    const bool hasAA = hasEdge || hasWeights || hasBlend;

    if (hasWeights && !hasEdge) throw std::runtime_error("weights requires an edge stage");
    if (hasBlend && (!hasEdge || !hasWeights))
        throw std::runtime_error("blend requires edge and weights stages");
    if (hasPostmask && !hasWeights)
        throw std::runtime_error("postmask requires a weights stage");
    if (!hasScale && (srcSize.width != dstSize.width || srcSize.height != dstSize.height))
        throw std::runtime_error("without a scale stage the input and output sizes must match");

    int scaleIndex = -1;
    for (size_t i = 0; i < stages.size(); ++i)
        if (stages[i].role == Role::scale) scaleIndex = static_cast<int>(i);
    bool aaPreScale = false;
    if (hasAA) {
        bool pre = false, post = false;
        for (size_t i = 0; i < stages.size(); ++i) {
            const auto role = stages[i].role;
            if (role != Role::edge && role != Role::weights && role != Role::blend) continue;
            (scaleIndex >= 0 && static_cast<int>(i) < scaleIndex ? pre : post) = true;
        }
        if (pre && post) throw std::runtime_error("edge/weights/blend must all run before or all after scale");
        aaPreScale = pre;
    }
    const vk::Extent3D aaSize = aaPreScale ? srcSize : dstSize;

    const float stops = envNonnegative("SPATIAL_RCAS_STOPS", 0.1f);
    const float postStrength = envNonnegative("SPATIAL_POST_STRENGTH", std::exp2(-stops));
    uint32_t postTile = 16;
    if (const char* value = std::getenv("SPATIAL_POST_TILE")) {
        const std::string_view tile(value);
        if (tile == "32") postTile = 32;
        else if (tile != "16") throw std::runtime_error("SPATIAL_POST_TILE must be 16 or 32");
    }
    std::array<uint32_t, 16> postConstants{std::bit_cast<uint32_t>(std::exp2(-stops)),
                                           std::bit_cast<uint32_t>(postStrength)};
    const char* easuEnv = std::getenv("SPATIAL_SCALE_EASU");
    const bool forceEasu = easuEnv && std::string_view(easuEnv) == "1";
    const auto scaleStrength = std::bit_cast<uint32_t>(envNonnegative("SPATIAL_SCALE_STRENGTH", 0.f));
    uint32_t scaleTile = 16;
    if (const char* value = std::getenv("SPATIAL_SCALE_TILE")) {
        const std::string_view tile(value);
        if (tile == "8") scaleTile = 8;
        else if (tile != "16") throw std::runtime_error("SPATIAL_SCALE_TILE must be 8 or 16");
    }
    const char* layoutEnv = std::getenv("SPATIAL_SCALE_LAYOUT");
    const std::string_view scaleLayout = layoutEnv ? layoutEnv : "";
    const bool pairScale = scaleLayout == "pair", fusedScale = scaleLayout == "fused";
    if (!scaleLayout.empty() && !pairScale && !fusedScale)
        throw std::runtime_error("SPATIAL_SCALE_LAYOUT must be pair or fused");
    uint32_t weightTile = 16, weightWave = 0;
    if (const char* value = std::getenv("SPATIAL_WEIGHT_TILE")) {
        const std::string_view tile(value);
        if (tile == "8") weightTile = 8;
        else if (tile != "16") throw std::runtime_error("SPATIAL_WEIGHT_TILE must be 8 or 16");
    }
    if (const char* value = std::getenv("SPATIAL_WEIGHT_WAVE")) {
        const std::string_view wave(value);
        if (wave == "32") weightWave = 32;
        else if (wave == "64") weightWave = 64;
        else throw std::runtime_error("SPATIAL_WEIGHT_WAVE must be 32 or 64");
    }
    if (!hasWeights && (weightTile != 16 || weightWave))
        throw std::runtime_error("weight scheduling requires a weights stage");

    std::vector<char> weightData;
    if (const std::string_view path(argv[7]); path != "-" && path != "none") {
        auto f = input(argv[7]);
        f.seekg(0, std::ios::end);
        const auto n = static_cast<size_t>(f.tellg());
        if (!n || n % 16) throw std::runtime_error("weight table must be a nonzero multiple of 16 bytes");
        f.seekg(0);
        weightData.resize(n);
        f.read(weightData.data(), n);
        if (f.peek() != EOF) throw std::runtime_error("unexpected weight table size");
    }
    const vk::DeviceSize weightBytes = weightData.empty() ? 16 : weightData.size();
    const bool learned = !weightData.empty() && hasScale && !forceEasu;
    if ((pairScale || fusedScale) && (!learned ||
        2 * dstSize.width != 3 * srcSize.width || 2 * dstSize.height != 3 * srcSize.height))
        throw std::runtime_error("specialized dispatch requires learned 1.5x scaling");
    if (fusedScale && (!hasWeights || !aaPreScale || hasBlend))
        throw std::runtime_error("fused scaling requires pre-scale weights and no separate blend");

    const bool hasArea = std::string_view(argv[8]) != "-" && std::string_view(argv[8]) != "none";
    const bool hasSearch = std::string_view(argv[9]) != "-" && std::string_view(argv[9]) != "none";
    if (hasAA && (!hasArea || !hasSearch))
        throw std::runtime_error("edge/weights/blend need area and search textures");
    constexpr vk::Extent3D areaSize(160, 560, 1), searchSize(64, 16, 1);
    const char* rg8 = std::getenv("SPATIAL_SMAA_RG8");
    const bool packedEdges = hasEdge && rg8 && std::string_view(rg8) == "1";
    if (packedEdges && stages.back().role == Role::edge)
        throw std::runtime_error("RG8 edge images cannot be read back as RGBA8");
    const char* guidance = std::getenv("SPATIAL_SMAA_GUIDANCE_ALPHA");
    const bool guidanceAlpha = guidance && std::string_view(guidance) == "1";
    if (guidanceAlpha && (!hasBlend || !aaPreScale || !hasPostmask))
        throw std::runtime_error("alpha guidance requires pre-scale SMAA and postmask");

    const vk::ApplicationInfo app("aa-bench", 0, nullptr, 0, weightWave ? VK_API_VERSION_1_3 : VK_API_VERSION_1_2);
    auto instance = vk::createInstanceUnique(vk::InstanceCreateInfo({}, &app));
    vk::PhysicalDevice gpu;
    uint32_t queueIndex = 0, timestampBits = 0;
    const char* software = std::getenv("SPATIAL_ALLOW_CPU");
    for (auto dev : instance->enumeratePhysicalDevices()) {
        if (dev.getProperties().deviceType == vk::PhysicalDeviceType::eCpu &&
            (!software || std::string_view(software) != "1")) continue;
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
    const auto supportedFeatures = gpu.getFeatures();
    const float priority = 1;
    const vk::DeviceQueueCreateInfo queueInfo({}, queueIndex, 1, &priority);
    vk::PhysicalDeviceFeatures features{};
    features.shaderInt16 = supportedFeatures.shaderInt16;
    if (packedEdges) {
        if (!supportedFeatures.shaderStorageImageExtendedFormats)
            throw std::runtime_error("RG8 storage images are not supported");
        features.shaderStorageImageExtendedFormats = true;
    }
    vk::PhysicalDeviceShaderFloat16Int8Features float16;
    vk::PhysicalDeviceSubgroupSizeControlFeatures subgroupControl;
    if (weightWave) {
        if (props.apiVersion < VK_API_VERSION_1_3)
            throw std::runtime_error("explicit wave size requires Vulkan 1.3");
        vk::PhysicalDeviceSubgroupSizeControlProperties sizes;
        vk::PhysicalDeviceProperties2 deviceProps;
        deviceProps.pNext = &sizes;
        gpu.getProperties2(&deviceProps);
        if (!(sizes.requiredSubgroupSizeStages & vk::ShaderStageFlagBits::eCompute) ||
            weightWave < sizes.minSubgroupSize || weightWave > sizes.maxSubgroupSize)
            throw std::runtime_error("requested compute wave size not supported");
        float16.pNext = &subgroupControl;
    }
    vk::PhysicalDeviceFeatures2 supported;
    supported.pNext = &float16;
    gpu.getFeatures2(&supported);
    if (weightWave && !subgroupControl.subgroupSizeControl)
        throw std::runtime_error("explicit wave size requires subgroup size control");
    subgroupControl.computeFullSubgroups = false;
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
    const vk::ImageSubresourceRange color(vk::ImageAspectFlagBits::eColor, 0, 1, 0, 1);
    auto makeImage = [&](vk::Extent3D extent, vk::ImageUsageFlags usage,
                         vk::Format format = vk::Format::eR8G8B8A8Unorm) {
        Image a;
        a.extent = extent;
        a.image = dev->createImageUnique(vk::ImageCreateInfo({}, vk::ImageType::e2D, format, extent, 1, 1,
            vk::SampleCountFlagBits::e1, vk::ImageTiling::eOptimal, usage));
        a.mem = allocate(dev->getImageMemoryRequirements(*a.image), vk::MemoryPropertyFlagBits::eDeviceLocal);
        dev->bindImageMemory(*a.image, *a.mem, 0);
        a.view = dev->createImageViewUnique(vk::ImageViewCreateInfo({}, *a.image, vk::ImageViewType::e2D, format, {}, color));
        return a;
    };
    using U = vk::ImageUsageFlagBits;
    const auto workUsage = U::eSampled | U::eStorage | U::eTransferSrc;
    Image source = makeImage(srcSize, U::eSampled | U::eTransferDst);
    std::array<Image, 2> outImages{makeImage(dstSize, workUsage), makeImage(dstSize, workUsage)};
    std::array<Image, 2> aaImages;
    if (hasBlend) {
        aaImages[0] = makeImage(aaSize, workUsage);
        aaImages[1] = makeImage(aaSize, workUsage);
    }
    std::optional<Image> edges, weightsImage, temp, areaImage, searchImage;
    if (hasEdge)
        edges = makeImage(aaSize, workUsage, packedEdges ? vk::Format::eR8G8Unorm : vk::Format::eR8G8B8A8Unorm);
    if (hasWeights) weightsImage = makeImage(aaSize, workUsage);
    if (hasPost) temp = makeImage(dstSize, workUsage);
    if (hasAA && hasArea) areaImage = makeImage(areaSize, U::eSampled | U::eTransferDst);
    if (hasAA && hasSearch) searchImage = makeImage(searchSize, U::eSampled | U::eTransferDst);

    vk::DeviceSize offset = bytes(srcSize);
    const vk::DeviceSize areaOffset = offset;
    if (areaImage) offset += bytes(areaSize);
    const vk::DeviceSize searchOffset = offset;
    if (searchImage) offset += bytes(searchSize);
    const vk::DeviceSize downloadOffset = offset;
    const vk::DeviceSize transferSize = downloadOffset + bytes(dstSize);
    vk::UniqueDeviceMemory transferMem;
    auto transfer = dev->createBufferUnique(vk::BufferCreateInfo({}, transferSize,
        vk::BufferUsageFlagBits::eTransferSrc | vk::BufferUsageFlagBits::eTransferDst));
    transferMem = allocate(dev->getBufferMemoryRequirements(*transfer),
        vk::MemoryPropertyFlagBits::eHostVisible | vk::MemoryPropertyFlagBits::eHostCoherent);
    dev->bindBufferMemory(*transfer, *transferMem, 0);
    auto* mapping = static_cast<char*>(dev->mapMemory(*transferMem, 0, transferSize));
    auto fileSize = [](const char* path) {
        auto f = input(path);
        f.seekg(0, std::ios::end);
        return static_cast<vk::DeviceSize>(f.tellg());
    };
    if (fileSize(argv[1]) != bytes(srcSize))
        throw std::runtime_error("input size does not match the declared RGBA8 dimensions");
    if (areaImage && fileSize(argv[8]) != bytes(areaSize))
        throw std::runtime_error("area texture must be exactly 160x560 RGBA8");
    if (searchImage && fileSize(argv[9]) != bytes(searchSize))
        throw std::runtime_error("search texture must be exactly 64x16 RGBA8");
    {
        auto raw = input(argv[1]);
        raw.read(mapping, bytes(srcSize));
    }
    if (areaImage) {
        auto f = input(argv[8]);
        f.read(mapping + areaOffset, bytes(areaSize));
    }
    if (searchImage) {
        auto f = input(argv[9]);
        f.read(mapping + searchOffset, bytes(searchSize));
    }

    vk::UniqueBuffer weights;
    vk::UniqueDeviceMemory weightsMem;
    weights = dev->createBufferUnique(vk::BufferCreateInfo({}, weightBytes, vk::BufferUsageFlagBits::eStorageBuffer));
    weightsMem = allocate(dev->getBufferMemoryRequirements(*weights),
        vk::MemoryPropertyFlagBits::eHostVisible | vk::MemoryPropertyFlagBits::eHostCoherent);
    dev->bindBufferMemory(*weights, *weightsMem, 0);
    {
        auto* data = static_cast<char*>(dev->mapMemory(*weightsMem, 0, weightBytes));
        if (weightData.empty()) std::memset(data, 0, weightBytes);
        else std::memcpy(data, weightData.data(), weightBytes);
        dev->unmapMemory(*weightsMem);
    }

    auto linearSampler = dev->createSamplerUnique(vk::SamplerCreateInfo({}, vk::Filter::eLinear, vk::Filter::eLinear,
        vk::SamplerMipmapMode::eNearest, vk::SamplerAddressMode::eClampToEdge,
        vk::SamplerAddressMode::eClampToEdge, vk::SamplerAddressMode::eClampToEdge));

    constexpr auto compute = vk::ShaderStageFlagBits::eCompute;
    constexpr auto sampled = vk::DescriptorType::eCombinedImageSampler, storage = vk::DescriptorType::eStorageImage;
    constexpr auto table = vk::DescriptorType::eStorageBuffer;
    const std::array bindings{vk::DescriptorSetLayoutBinding(0, sampled, 1, compute),
                              vk::DescriptorSetLayoutBinding(1, storage, 1, compute),
                              vk::DescriptorSetLayoutBinding(2, table, 1, compute),
                              vk::DescriptorSetLayoutBinding(3, sampled, 1, compute),
                              vk::DescriptorSetLayoutBinding(4, sampled, 1, compute),
                              vk::DescriptorSetLayoutBinding(5, sampled, 1, compute)};
    auto layout = dev->createDescriptorSetLayoutUnique(vk::DescriptorSetLayoutCreateInfo({}, bindings));
    const vk::PushConstantRange push(compute, 0, 64);
    auto pipeLayout = dev->createPipelineLayoutUnique(vk::PipelineLayoutCreateInfo({}, *layout, push));

    // Plan the chain: each stage's read/write image and push constants follow from its role and
    // from whether it sits before or after the scale stage.
    std::vector<Planned> planned;
    const Image* current = &source;
    vk::Extent3D currentSize = srcSize;
    const Image* edgeInput = nullptr;
    const Image* edgeMap = nullptr;
    const Image* weightMap = nullptr;
    const Image* blendOutput = nullptr;
    auto phaseFor = [&](vk::Extent3D in) {
        if (dstSize.width == 2*in.width && dstSize.height == 2*in.height) return 2u;
        if (2*dstSize.width == 3*in.width && 2*dstSize.height == 3*in.height) return 3u;
        if (4*dstSize.width == 5*in.width && 4*dstSize.height == 5*in.height) return 5u;
        throw std::runtime_error("learned weight tables require exact 1.25x, 1.5x or 2x scaling on both axes");
    };
    auto aaDestination = [&](const Image* in) -> const Image* {
        if (in == &source) return &aaImages[0];
        if (in == &aaImages[0]) return &aaImages[1];
        if (in == &aaImages[1]) return &aaImages[0];
        if (in == &outImages[0]) return &outImages[1];
        if (in == &outImages[1]) return &outImages[0];
        if (temp && in == &*temp) return &outImages[0];
        throw std::runtime_error("cannot place blend output for this chain");
    };
    auto outputDestination = [&](const Image* in) -> const Image* {
        return in == &outImages[0] ? &outImages[1] : &outImages[0];
    };
    for (const Stage& stage : stages) {
        Planned p;
        switch (stage.role) {
        case Role::edge:
            if (currentSize != aaSize)
                throw std::runtime_error("edge runs at the wrong resolution for its position relative to scale");
            p.read0 = current; p.read3 = current; p.write = &*edges;
            edgeInput = current; edgeMap = &*edges;
            break;
        case Role::weights:
            if (!edgeMap) throw std::runtime_error("weights requires an earlier edge stage");
            p.read0 = edgeMap; p.read3 = edgeMap; p.write = &*weightsImage;
            p.tile = weightTile;
            weightMap = &*weightsImage;
            break;
        case Role::blend:
            if (!edgeInput || !weightMap)
                throw std::runtime_error("blend requires earlier edge and weights stages");
            p.read0 = edgeInput; p.read3 = weightMap; p.write = aaDestination(edgeInput);
            blendOutput = p.write;
            break;
        case Role::scale: {
            const Image* dest = current == &outImages[0] ? &outImages[1] : &outImages[0];
            p.read0 = current; p.read3 = current; p.write = dest;
            p.constants = learned ? detailConstants(phaseFor(currentSize))
                                  : easuConstants(currentSize, dstSize);
            p.constants[15] = scaleStrength;
            p.tile = pairScale || fusedScale ? 24 : scaleTile;
            if (pairScale) {
                p.tileHeight = 8;
                p.overhangX = 1;
            }
            if (fusedScale) {
                if (!weightMap) throw std::runtime_error("fused scaling requires earlier weights");
                p.read0 = edgeInput;
                p.read3 = weightMap;
            }
            break;
        }
        case Role::post:
            if (currentSize != dstSize)
                throw std::runtime_error("post must run at output resolution");
            p.read0 = current; p.read3 = current; p.write = &*temp;
            p.constants = postConstants;
            p.tile = postTile;
            break;
        case Role::postmask:
            if (currentSize != dstSize)
                throw std::runtime_error("postmask must run at output resolution");
            if (!weightMap) throw std::runtime_error("postmask requires an earlier weights stage");
            if (guidanceAlpha && !blendOutput)
                throw std::runtime_error("alpha guidance requires an earlier blend stage");
            p.read0 = current;
            p.read3 = guidanceAlpha ? blendOutput : weightMap;
            p.write = outputDestination(current);
            p.constants = postConstants;
            break;
        }
        planned.push_back(p);
        current = p.write;
        currentSize = p.write->extent;
    }
    if (currentSize != dstSize || planned.empty())
        throw std::runtime_error("chain output does not match the requested RGBA8 output");

    auto createPipeline = [&](const Stage& spec) {
        auto f = input(spec.path.c_str());
        f.seekg(0, std::ios::end);
        const auto n = static_cast<size_t>(f.tellg());
        if (!n || n % 4) throw std::runtime_error("invalid SPIR-V file length");
        f.seekg(0);
        std::vector<uint32_t> code(n / 4);
        f.read(reinterpret_cast<char*>(code.data()), n);
        auto shader = dev->createShaderModuleUnique(vk::ShaderModuleCreateInfo({}, code));
        vk::PipelineShaderStageCreateInfo stage({}, compute, *shader, "main");
        vk::PipelineShaderStageRequiredSubgroupSizeCreateInfo wave;
        if (weightWave && spec.role == Role::weights) {
            wave.requiredSubgroupSize = weightWave;
            stage.pNext = &wave;
        }
        return dev->createComputePipelineUnique({}, vk::ComputePipelineCreateInfo({}, stage, *pipeLayout)).value;
    };
    std::vector<vk::UniquePipeline> pipelines;
    pipelines.reserve(planned.size());
    for (size_t i = 0; i < planned.size(); ++i) {
        auto pipe = createPipeline(stages[i]);
        planned[i].pipeline = *pipe;
        pipelines.push_back(std::move(pipe));
    }

    const uint32_t stageCount = static_cast<uint32_t>(planned.size());
    const std::array poolSizes{vk::DescriptorPoolSize(sampled, 4*stageCount),
                               vk::DescriptorPoolSize(storage, stageCount),
                               vk::DescriptorPoolSize(table, stageCount)};
    auto pool = dev->createDescriptorPoolUnique(vk::DescriptorPoolCreateInfo({}, stageCount, poolSizes));
    const std::vector<vk::DescriptorSetLayout> setLayouts(stageCount, *layout);
    const auto sets = dev->allocateDescriptorSets(vk::DescriptorSetAllocateInfo(*pool, setLayouts));
    const vk::DescriptorBufferInfo tableInfo(*weights, 0, weightBytes);
    const Image& fallback = source;
    const Image& area = areaImage ? *areaImage : fallback;
    const Image& search = searchImage ? *searchImage : fallback;
    for (uint32_t i = 0; i < stageCount; ++i) {
        Planned& p = planned[i];
        p.set = sets[i];
        const vk::DescriptorImageInfo read0(*linearSampler, *p.read0->view, vk::ImageLayout::eGeneral);
        const vk::DescriptorImageInfo write({}, *p.write->view, vk::ImageLayout::eGeneral);
        const vk::DescriptorImageInfo read3(*linearSampler, *p.read3->view, vk::ImageLayout::eGeneral);
        const vk::DescriptorImageInfo areaInfo(*linearSampler, *area.view, vk::ImageLayout::eGeneral);
        const vk::DescriptorImageInfo searchInfo(*linearSampler, *search.view, vk::ImageLayout::eGeneral);
        const std::array updates{
            vk::WriteDescriptorSet(p.set, 0, 0, sampled, read0),
            vk::WriteDescriptorSet(p.set, 1, 0, storage, write),
            vk::WriteDescriptorSet(p.set, 2, 0, table, {}, tableInfo),
            vk::WriteDescriptorSet(p.set, 3, 0, sampled, read3),
            vk::WriteDescriptorSet(p.set, 4, 0, sampled, areaInfo),
            vk::WriteDescriptorSet(p.set, 5, 0, sampled, searchInfo)};
        dev->updateDescriptorSets(updates, {});
    }

    auto cmds = dev->createCommandPoolUnique(vk::CommandPoolCreateInfo({}, queueIndex));
    const auto cmd = dev->allocateCommandBuffers(vk::CommandBufferAllocateInfo(*cmds, vk::CommandBufferLevel::ePrimary, 1))[0];
    constexpr uint32_t warm = 8, samples = 32;
    const char* profileEnv = std::getenv("SPATIAL_PROFILE");
    const bool profile = profileEnv && std::string_view(profileEnv) == "1";
    const uint32_t stride = profile ? stageCount + 1 : 2;
    const uint32_t queryCount = stride * (warm + samples);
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
    auto upload = [&](const Image& image, vk::DeviceSize offset) {
        transition(image, P::eTopOfPipe, P::eTransfer, {}, A::eTransferWrite, L::eUndefined, L::eTransferDstOptimal);
        cmd.copyBufferToImage(*transfer, *image.image, L::eTransferDstOptimal,
                              vk::BufferImageCopy(offset, 0, 0, layer, {}, image.extent));
        transition(image, P::eTransfer, P::eComputeShader, A::eTransferWrite, A::eShaderRead,
                   L::eTransferDstOptimal, L::eGeneral);
    };
    upload(source, 0);
    if (areaImage) upload(*areaImage, areaOffset);
    if (searchImage) upload(*searchImage, searchOffset);
    std::vector<const Image*> writable{&outImages[0], &outImages[1]};
    if (hasBlend) { writable.push_back(&aaImages[0]); writable.push_back(&aaImages[1]); }
    if (edges) writable.push_back(&*edges);
    if (weightsImage) writable.push_back(&*weightsImage);
    if (temp) writable.push_back(&*temp);
    for (const Image* image : writable)
        transition(*image, P::eTopOfPipe, P::eComputeShader, {}, A::eShaderRead | A::eShaderWrite,
                   L::eUndefined, L::eGeneral);

    auto dispatch = [&](const Planned& p) {
        cmd.bindPipeline(vk::PipelineBindPoint::eCompute, p.pipeline);
        cmd.bindDescriptorSets(vk::PipelineBindPoint::eCompute, *pipeLayout, 0, p.set, {});
        cmd.pushConstants<uint32_t>(*pipeLayout, compute, 0, p.constants);
        const auto tileY = p.tileHeight ? p.tileHeight : p.tile;
        cmd.dispatch((p.write->extent.width + p.overhangX + p.tile - 1) / p.tile,
                     (p.write->extent.height + tileY - 1) / tileY, 1);
    };
    for (uint32_t i = 0; i < queryCount; i += stride) {
        cmd.writeTimestamp(P::eComputeShader, *query, i);
        for (size_t s = 0; s < planned.size(); ++s) {
            dispatch(planned[s]);
            if (profile) cmd.writeTimestamp(P::eComputeShader, *query, i + uint32_t(s) + 1);
            if (s + 1 < planned.size()) {
                const vk::MemoryBarrier between(A::eShaderWrite, A::eShaderRead | A::eShaderWrite);
                cmd.pipelineBarrier(P::eComputeShader, P::eComputeShader, {}, between, {}, {});
            }
        }
        if (!profile) cmd.writeTimestamp(P::eComputeShader, *query, i + 1);
        const vk::MemoryBarrier reuse(A::eShaderRead | A::eShaderWrite, A::eShaderWrite);
        cmd.pipelineBarrier(P::eComputeShader, P::eComputeShader, {}, reuse, {}, {});
    }
    const Image& final = *planned.back().write;
    transition(final, P::eComputeShader, P::eTransfer, A::eShaderWrite, A::eTransferRead,
               L::eGeneral, L::eTransferSrcOptimal);
    cmd.copyImageToBuffer(*final.image, L::eTransferSrcOptimal, *transfer,
                          vk::BufferImageCopy(downloadOffset, 0, 0, layer, {}, final.extent));
    cmd.end();
    vk::SubmitInfo submit({}, {}, cmd);
    queue.submit(submit);
    queue.waitIdle();
    const auto ticks = dev->getQueryPoolResults<uint64_t>(*query, 0, queryCount, queryCount*sizeof(uint64_t), sizeof(uint64_t),
        vk::QueryResultFlagBits::e64 | vk::QueryResultFlagBits::eWait).value;
    const uint64_t mask = ~uint64_t{0} >> (64 - timestampBits);
    const auto summarize = [&](uint32_t start, uint32_t end) {
        std::array<double, samples> times;
        for (uint32_t i = 0; i < samples; ++i) {
            const auto j = stride * (i + warm);
            times[i] = double((ticks[j + end] - ticks[j + start]) & mask) * props.limits.timestampPeriod / 1e6;
        }
        std::sort(times.begin(), times.end());
        return times;
    };
    const auto timings = summarize(0, stride - 1);
    std::ofstream out(argv[2], std::ios::binary);
    out.exceptions(std::ios::failbit | std::ios::badbit);
    out.write(mapping + downloadOffset, bytes(dstSize));
    out.close();
    dev->unmapMemory(*transferMem);
    std::cout << props.deviceName.data() << ' ' << (timings[15] + timings[16])*.5 << " ms median ("
              << timings[0] << " min, " << timings[30] << " p95)\n";
    if (profile) {
        for (uint32_t i = 0; i < stageCount; ++i) {
            auto stage = summarize(i, i + 1);
            std::cout << std::string_view(argv[i + 10]).substr(0, std::string_view(argv[i + 10]).find('='))
                      << '\t' << (stage[15] + stage[16]) * .5 << '\t' << stage[30] << '\n';
        }
    }
} catch (const std::exception& e) {
    std::cerr << e.what() << '\n';
    return 1;
}
