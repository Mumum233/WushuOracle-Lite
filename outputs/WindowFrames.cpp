// Capture only the requested HWND. All objects live on the caller's STA.
// The free-threaded pool receives frames even when the game is covered.
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#include <roapi.h>
#include <dwmapi.h>
#include <d3d11.h>
#include <windows.graphics.capture.interop.h>
#include <windows.graphics.directx.direct3d11.interop.h>
#include <winrt/Windows.Foundation.h>
#include <winrt/Windows.Graphics.Capture.h>
#include <winrt/Windows.Graphics.DirectX.Direct3D11.h>
#include <cstring>

using namespace winrt;
using namespace winrt::Windows::Graphics::Capture;
using winrt::Windows::Graphics::DirectX::DirectXPixelFormat;
using winrt::Windows::Graphics::DirectX::Direct3D11::IDirect3DDevice;
using ::Windows::Graphics::DirectX::Direct3D11::IDirect3DDxgiInterfaceAccess;

namespace {
struct Apartment {
    Apartment() { check_hresult(RoInitialize(RO_INIT_SINGLETHREADED)); }
    ~Apartment() { RoUninitialize(); }
};

struct WindowFrames {
    Apartment apartment;
    HWND window;
    com_ptr<ID3D11Device> gpu;
    com_ptr<ID3D11DeviceContext> context;
    com_ptr<ID3D11Texture2D> staging;
    IDirect3DDevice device{nullptr};
    GraphicsCaptureItem item{nullptr};
    Direct3D11CaptureFramePool pool{nullptr};
    GraphicsCaptureSession session{nullptr};
    int width, height;

    WindowFrames(HWND hwnd, int w, int h) : window(hwnd),width(w),height(h) {
        if (!GraphicsCaptureSession::IsSupported()) throw hresult_error(E_NOTIMPL);
        auto interop = get_activation_factory<GraphicsCaptureItem, IGraphicsCaptureItemInterop>();
        check_hresult(interop->CreateForWindow(hwnd, guid_of<GraphicsCaptureItem>(), put_abi(item)));
        check_hresult(D3D11CreateDevice(nullptr,D3D_DRIVER_TYPE_HARDWARE,nullptr,
            D3D11_CREATE_DEVICE_BGRA_SUPPORT,nullptr,0,D3D11_SDK_VERSION,
            gpu.put(),nullptr,context.put()));
        com_ptr<::IInspectable> inspectable;
        check_hresult(CreateDirect3D11DeviceFromDXGIDevice(gpu.as<IDXGIDevice>().get(),inspectable.put()));
        device=inspectable.as<IDirect3DDevice>();
        D3D11_TEXTURE2D_DESC desc{};
        desc.Width=w;
        desc.Height=h;
        desc.MipLevels=desc.ArraySize=desc.SampleDesc.Count=1;
        desc.Format=DXGI_FORMAT_B8G8R8A8_UNORM;
        desc.Usage=D3D11_USAGE_STAGING;
        desc.CPUAccessFlags=D3D11_CPU_ACCESS_READ;
        check_hresult(gpu->CreateTexture2D(&desc,nullptr,staging.put()));
        pool=Direct3D11CaptureFramePool::CreateFreeThreaded(device,
            DirectXPixelFormat::B8G8R8A8UIntNormalized,2,item.Size());
        session=pool.CreateCaptureSession(item);
        if (auto cursor=session.try_as<IGraphicsCaptureSession2>())
            cursor.IsCursorCaptureEnabled(false);
        session.StartCapture();
    }

    ~WindowFrames() noexcept {
        try { session.Close(); } catch (...) {}
        try { pool.Close(); } catch (...) {}
    }

    bool clientOffset(int w,int h,POINT& origin) {
        RECT client{},extended{},outer{};
        if (!GetClientRect(window,&client) || client.right!=width || client.bottom!=height) return false;
        if (w==width && h==height) return true;
        POINT top{};
        if (!ClientToScreen(window,&top)) return false;
        // The compositor usually excludes invisible resize margins. Never
        // guess a title bar height from the system DPI or desktop position.
        auto fits=[&](RECT const& b) {
            if (b.right-b.left!=w || b.bottom-b.top!=h) return false;
            origin={top.x-b.left,top.y-b.top};
            return origin.x>=0 && origin.y>=0 && origin.x+width<=w && origin.y+height<=h;
        };
        return (SUCCEEDED(DwmGetWindowAttribute(window,DWMWA_EXTENDED_FRAME_BOUNDS,&extended,sizeof extended)) && fits(extended))
            || (GetWindowRect(window,&outer) && fits(outer));
    }

    int read(unsigned char* pixels,int pitch) {
        if (!pixels || pitch<width*4 || !IsWindow(window) || IsIconic(window)) return -1;
        auto frame=pool.TryGetNextFrame();
        if (!frame) return 0;
        // Discard queued frames after a slow OCR request.
        if (auto newer=pool.TryGetNextFrame()) {
            frame.Close();
            frame=std::move(newer);
        }
        auto size=frame.ContentSize();
        POINT p{};
        if (!clientOffset(size.Width,size.Height,p)) return -1;
        auto surface=frame.Surface().as<IDirect3DDxgiInterfaceAccess>();
        com_ptr<ID3D11Texture2D> source;
        check_hresult(surface->GetInterface(__uuidof(ID3D11Texture2D),source.put_void()));
        D3D11_TEXTURE2D_DESC desc{};
        source->GetDesc(&desc);
        if (desc.Width<UINT(size.Width) || desc.Height<UINT(size.Height) ||
            desc.Format!=DXGI_FORMAT_B8G8R8A8_UNORM) return -1;
        D3D11_BOX box{UINT(p.x),UINT(p.y),0,UINT(p.x+width),UINT(p.y+height),1};
        context->CopySubresourceRegion(staging.get(),0,0,0,0,source.get(),0,&box);
        D3D11_MAPPED_SUBRESOURCE map{};
        check_hresult(context->Map(staging.get(),0,D3D11_MAP_READ,0,&map));
        for (int y=0;y<height;++y)
            std::memcpy(pixels+size_t(y)*pitch,static_cast<unsigned char*>(map.pData)+size_t(y)*map.RowPitch,width*4);
        context->Unmap(staging.get(),0);
        frame.Close();
        return 1;
    }
};
}

extern "C" __declspec(dllexport) void* OpenWindowFrames(HWND hwnd,int width,int height) noexcept {
    try { return new WindowFrames(hwnd,width,height); } catch (...) { return nullptr; }
}
extern "C" __declspec(dllexport) int ReadWindowFrame(void* handle,unsigned char* dest,int pitch) noexcept {
    try { return static_cast<WindowFrames*>(handle)->read(dest,pitch); } catch (...) { return -1; }
}
extern "C" __declspec(dllexport) void CloseWindowFrames(void* handle) noexcept {
    delete static_cast<WindowFrames*>(handle);
}
