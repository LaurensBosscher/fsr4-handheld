// SDR, uncropped RGBA8 input/output. Loads shaders from the user's own Lossless.dll.
#include <windows.h>
#include <d3d11.h>
#include <wrl/client.h>
#include <algorithm>
#include <array>
#include <cstdio>
#include <cstdlib>
#include <fstream>
#include <stdexcept>
#include <string_view>
#include <vector>

using Microsoft::WRL::ComPtr;

static void check(HRESULT hr, const char* operation) {
    if (FAILED(hr)) {
        std::fprintf(stderr, "%s: 0x%08lx\n", operation, static_cast<unsigned long>(hr));
        throw std::runtime_error(operation);
    }
}

struct Image {
    ComPtr<ID3D11Texture2D> texture;
    ComPtr<ID3D11ShaderResourceView> srv;
    ComPtr<ID3D11UnorderedAccessView> uav;
};

static Image image(ID3D11Device* dev, UINT w, UINT h, DXGI_FORMAT format,
                   UINT bind, const void* pixels = nullptr) {
    const D3D11_TEXTURE2D_DESC desc{w,h,1,1,format,{1,0},
        bind ? D3D11_USAGE_DEFAULT : D3D11_USAGE_STAGING,bind,
        bind ? 0u : D3D11_CPU_ACCESS_READ,0};
    const D3D11_SUBRESOURCE_DATA init{pixels,w*4,0};
    Image result;
    check(dev->CreateTexture2D(&desc,pixels ? &init : nullptr,&result.texture),"CreateTexture2D");
    if (bind & D3D11_BIND_SHADER_RESOURCE)
        check(dev->CreateShaderResourceView(result.texture.Get(),nullptr,&result.srv),"CreateShaderResourceView");
    if (bind & D3D11_BIND_UNORDERED_ACCESS)
        check(dev->CreateUnorderedAccessView(result.texture.Get(),nullptr,&result.uav),"CreateUnorderedAccessView");
    return result;
}

int main(int argc, char** argv) try {
    const bool timing=argc==11 && std::string_view(argv[10])=="--timing";
    if (argc != 10 && !timing) {
        std::fprintf(stderr,"usage: ls1 Lossless.dll in.rgba out.rgba width height out_width out_height quality[0-4] full|performance [--timing]\n");
        return 2;
    }
    const auto number = [](const char* s, unsigned max) -> UINT {
        char* end;
        const auto n = std::strtoul(s,&end,10);
        if (end == s || *end || n > max) throw std::runtime_error("invalid number");
        return static_cast<UINT>(n);
    };
    const UINT w=number(argv[4],8192), h=number(argv[5],8192);
    const UINT ow=number(argv[6],16384), oh=number(argv[7],16384), quality=number(argv[8],4);
    const std::string mode=argv[9];
    if (!w || !h || ow < w || oh < h || (mode != "full" && mode != "performance"))
        throw std::runtime_error("invalid dimensions or mode");
    std::vector<char> pixels(static_cast<size_t>(w)*h*4);
    std::ifstream input(argv[2],std::ios::binary);
    if (!input.read(pixels.data(),pixels.size()) || input.peek()!=EOF)
        throw std::runtime_error("input must contain exactly width*height RGBA8 pixels");
    HMODULE dll=LoadLibraryExA(argv[1],nullptr,LOAD_LIBRARY_AS_DATAFILE);
    if (!dll) throw std::runtime_error("cannot open Lossless.dll resources");
    ComPtr<ID3D11Device> dev;
    ComPtr<ID3D11DeviceContext> ctx;
    check(D3D11CreateDevice(nullptr,D3D_DRIVER_TYPE_HARDWARE,nullptr,0,nullptr,0,
        D3D11_SDK_VERSION,&dev,nullptr,&ctx),"D3D11CreateDevice");
    constexpr auto rw=D3D11_BIND_SHADER_RESOURCE|D3D11_BIND_UNORDERED_ACCESS;
    constexpr auto rgba=DXGI_FORMAT_R8G8B8A8_UNORM;
    const auto source=image(dev.Get(),w,h,rgba,D3D11_BIND_SHADER_RESOURCE,pixels.data());
    const auto doubled=image(dev.Get(),2*w,2*h,DXGI_FORMAT_R8_SNORM,rw);
    const auto output=image(dev.Get(),ow,oh,rgba,D3D11_BIND_UNORDERED_ACCESS);
    const auto staging=image(dev.Get(),ow,oh,rgba,0);
    const std::array<UINT,12> constants{w,h,w,h,0,0,0,0,ow,oh,0,0};
    const D3D11_BUFFER_DESC cb_desc{sizeof(constants),D3D11_USAGE_IMMUTABLE,D3D11_BIND_CONSTANT_BUFFER,0,0,0};
    const D3D11_SUBRESOURCE_DATA cb_init{constants.data(),0,0};
    ComPtr<ID3D11Buffer> cb;
    check(dev->CreateBuffer(&cb_desc,&cb_init,&cb),"CreateBuffer");
    auto* cb_ptr=cb.Get();
    ctx->CSSetConstantBuffers(0,1,&cb_ptr);
    D3D11_SAMPLER_DESC sd{};
    sd.Filter=D3D11_FILTER_MIN_MAG_MIP_LINEAR;
    sd.AddressU=sd.AddressV=sd.AddressW=D3D11_TEXTURE_ADDRESS_BORDER;
    sd.MaxAnisotropy=1;
    sd.ComparisonFunc=D3D11_COMPARISON_NEVER;
    sd.MaxLOD=D3D11_FLOAT32_MAX;
    ComPtr<ID3D11SamplerState> sampler;
    check(dev->CreateSamplerState(&sd,&sampler),"CreateSamplerState");
    auto* sampler_ptr=sampler.Get();
    ctx->CSSetSamplers(0,1,&sampler_ptr);
    const auto load=[&](UINT id) {
        HRSRC info=FindResourceA(dll,MAKEINTRESOURCEA(id),MAKEINTRESOURCEA(10));
        if (!info) throw std::runtime_error("missing shader resource");
        auto bytes=LockResource(LoadResource(dll,info));
        ComPtr<ID3D11ComputeShader> shader;
        check(dev->CreateComputeShader(bytes,SizeofResource(dll,info),nullptr,&shader),"CreateComputeShader");
        return shader;
    };
    const auto dispatch=[&](ID3D11ComputeShader* shader, UINT width, UINT height, const Image& src,
                           const Image& dst, ID3D11ShaderResourceView* original=nullptr) {
        ID3D11ShaderResourceView* reads[]{src.srv.Get(),original};
        auto* writes=dst.uav.Get();
        ctx->CSSetShader(shader,nullptr,0);
        ctx->CSSetShaderResources(0,2,reads);
        ctx->CSSetUnorderedAccessViews(0,1,&writes,nullptr);
        ctx->Dispatch((width+15)/16,(height+15)/16,1);
        writes=nullptr;
        reads[0]=reads[1]=nullptr;
        ctx->CSSetUnorderedAccessViews(0,1,&writes,nullptr);
        ctx->CSSetShaderResources(0,2,reads);
    };
    const bool full=mode=="full";
    const Image a=full ? image(dev.Get(),w,h,rgba,rw) : Image{};
    const Image b=full ? image(dev.Get(),w,h,rgba,rw) : Image{};
    const UINT first=147+3*quality;
    const auto s0=load(full ? first : 141+quality);
    const auto s1=full ? load(first+1) : ComPtr<ID3D11ComputeShader>{};
    const auto s2=full ? load(first+2) : ComPtr<ID3D11ComputeShader>{};
    const auto composite=load(146);
    const auto run=[&] {
        if (full) {
            dispatch(s0.Get(),w,h,source,a);
            dispatch(s1.Get(),w,h,a,b);
            dispatch(s2.Get(),w,h,b,doubled);
        } else {
            dispatch(s0.Get(),w,h,source,doubled);
        }
        dispatch(composite.Get(),ow,oh,doubled,output,source.srv.Get());
    };
    FreeLibrary(dll);
    constexpr size_t warmup=8, samples=32;
    ComPtr<ID3D11Query> disjoint;
    std::array<ComPtr<ID3D11Query>, samples*2> stamps;
    if (timing) {
        const auto query=[&](D3D11_QUERY type) {
            const D3D11_QUERY_DESC desc{type,0};
            ComPtr<ID3D11Query> q;
            check(dev->CreateQuery(&desc,&q),"CreateQuery");
            return q;
        };
        disjoint=query(D3D11_QUERY_TIMESTAMP_DISJOINT);
        for (auto& q:stamps) q=query(D3D11_QUERY_TIMESTAMP);
        for (size_t i=0;i<warmup;++i) run();
        ctx->Begin(disjoint.Get());
        for (size_t i=0;i<stamps.size();i+=2) {
            ctx->End(stamps[i].Get());
            run();
            ctx->End(stamps[i+1].Get());
        }
        ctx->End(disjoint.Get());
    } else {
        run();
    }
    ctx->CopyResource(staging.texture.Get(),output.texture.Get());
    D3D11_MAPPED_SUBRESOURCE mapped{};
    check(ctx->Map(staging.texture.Get(),0,D3D11_MAP_READ,0,&mapped),"Map output");
    std::ofstream result(argv[3],std::ios::binary);
    for (UINT y=0;y<oh;++y)
        result.write(static_cast<const char*>(mapped.pData)+size_t(y)*mapped.RowPitch,ow*4);
    ctx->Unmap(staging.texture.Get(),0);
    result.close();
    if (!result) throw std::runtime_error("could not write output");
    if (timing) {
        const auto read=[&](ID3D11Query* q, auto& value) {
            const auto hr=ctx->GetData(q,&value,sizeof(value),0);
            check(hr,"GetData");
            if (hr != S_OK) throw std::runtime_error("GPU timing query not ready after readback");
        };
        D3D11_QUERY_DATA_TIMESTAMP_DISJOINT clock{};
        read(disjoint.Get(),clock);
        if (clock.Disjoint || !clock.Frequency) throw std::runtime_error("GPU timing clock disjoint");
        std::array<double,samples> ms;
        for (size_t i=0;i<samples;++i) {
            UINT64 start{}, end{};
            read(stamps[2*i].Get(),start);
            read(stamps[2*i+1].Get(),end);
            ms[i]=double(end-start)*1000/double(clock.Frequency);
        }
        std::sort(ms.begin(),ms.end());
        std::ofstream report(std::string(argv[3])+".timing.txt");
        report.exceptions(std::ios::failbit | std::ios::badbit);
        report << mode << ' ' << (ms[15]+ms[16])*0.5 << " ms median ("
               << ms.front() << " min, " << ms[30] << " p95)\n";
        report.close();
    }
    return 0;
} catch (const std::exception& e) {
    std::fprintf(stderr,"%s\n",e.what());
    return 1;
}
