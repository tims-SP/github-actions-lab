#!/usr/bin/env python3
"""Experimental Linux/Vulkan-only borrowing seam. No changes to global GPUI or Flutter product builds."""
import pathlib,sys
root=pathlib.Path(sys.argv[1])
def edit(path, old, new):
    p=root/path;s=p.read_text()
    assert s.count(old)==1, (path,old,s.count(old))
    p.write_text(s.replace(old,new))
def append(path, code):
    p=root/path;p.write_text(p.read_text()+"\n"+code+"\n")
gpu="engine/src/flutter/lib/gpu/"
vk="engine/src/flutter/impeller/renderer/backend/vulkan/"
if sys.argv[2]=="engine":
    edit(vk+"device_buffer_vk.h", "  // |DeviceBuffer|\n  ~DeviceBufferVK() override;", """  // Borrowed from a same-device producer. The producer retains ownership and synchronization.
  DeviceBufferVK(DeviceBufferDescriptor desc, std::weak_ptr<Context> context,
                 vk::Buffer borrowed_buffer);
  // |DeviceBuffer|
  ~DeviceBufferVK() override;""")
    edit(vk+"device_buffer_vk.h","  bool is_host_coherent_ = false;","  bool is_host_coherent_ = false;\n  vk::Buffer borrowed_buffer_ = {};")
    edit(vk+"device_buffer_vk.cc","DeviceBufferVK::~DeviceBufferVK() = default;","""DeviceBufferVK::DeviceBufferVK(DeviceBufferDescriptor desc,
                               std::weak_ptr<Context> context,
                               vk::Buffer borrowed_buffer)
    : DeviceBuffer(desc), context_(std::move(context)),
      resource_(ContextVK::Cast(*context_.lock()).GetResourceManager(),
                BufferResource{}),
      borrowed_buffer_(borrowed_buffer) {}

DeviceBufferVK::~DeviceBufferVK() = default;""")
    edit(vk+"device_buffer_vk.cc","  return static_cast<uint8_t*>(resource_->info.pMappedData);","  if (borrowed_buffer_) { return nullptr; }\n  return static_cast<uint8_t*>(resource_->info.pMappedData);")
    edit(vk+"device_buffer_vk.cc","  if (is_host_coherent_) {","  if (borrowed_buffer_ || is_host_coherent_) {")
    edit(vk+"device_buffer_vk.cc","void DeviceBufferVK::Invalidate(std::optional<Range> range) const {","void DeviceBufferVK::Invalidate(std::optional<Range> range) const {\n  if (borrowed_buffer_) { return; }")
    edit(vk+"device_buffer_vk.cc","  return resource_->buffer.get().buffer;","  return borrowed_buffer_ ? borrowed_buffer_ : resource_->buffer.get().buffer;")
    edit(gpu+"device_buffer.cc",'#include "flutter/lib/gpu/device_buffer.h"','#include "flutter/lib/gpu/device_buffer.h"\n#include "impeller/renderer/backend/vulkan/device_buffer_vk.h"\n#include "impeller/renderer/backend/vulkan/context_vk.h"')
    append(gpu+"device_buffer.cc",r'''
extern "C" FLUTTER_GPU_EXPORT bool InternalFlutterGpu_DeviceBuffer_BorrowVulkan(
    Dart_Handle wrapper, flutter::gpu::Context* gpu_context,
    uint64_t handle, uint64_t owner_device, int size_in_bytes) {
  auto context = gpu_context->GetContextShared();
  if (!context || context->GetBackendType() != impeller::Context::BackendType::kVulkan ||
      !handle || size_in_bytes <= 0) { return false; }
  if (reinterpret_cast<uint64_t>(static_cast<VkDevice>(impeller::ContextVK::Cast(*context).GetDevice())) != owner_device) { return false; }
  impeller::DeviceBufferDescriptor desc;
  desc.storage_mode = impeller::StorageMode::kDevicePrivate;
  desc.size = size_in_bytes;
  auto buffer = std::make_shared<impeller::DeviceBufferVK>(
      desc, context, impeller::vk::Buffer(reinterpret_cast<VkBuffer>(handle)));
  auto res = fml::MakeRefCounted<flutter::gpu::DeviceBuffer>(std::move(buffer));
  res->AssociateWithDartWrapper(wrapper);
  return true;
}''')
    edit(gpu+"texture.cc",'#include "flutter/lib/gpu/texture.h"','#include "flutter/lib/gpu/texture.h"\n#include "impeller/renderer/backend/vulkan/context_vk.h"\n#include "impeller/renderer/backend/vulkan/texture_vk.h"\n#include "impeller/renderer/backend/vulkan/texture_wrapper_vk.h"')
    append(gpu+"texture.cc",r'''
extern "C" FLUTTER_GPU_EXPORT bool InternalFlutterGpu_Texture_BorrowSwapchain(
    Dart_Handle wrapper, flutter::gpu::Context* gpu_context,
    uint64_t image, uint64_t owner_device, int format, int width, int height) {
  auto context = gpu_context->GetContextShared();
  if (!context || context->GetBackendType() != impeller::Context::BackendType::kVulkan ||
      !image || width <= 0 || height <= 0) { return false; }
  if (reinterpret_cast<uint64_t>(static_cast<VkDevice>(impeller::ContextVK::Cast(*context).GetDevice())) != owner_device) { return false; }
  impeller::TextureDescriptor desc;
  desc.storage_mode = impeller::StorageMode::kDevicePrivate;
  desc.size = {width, height};
  desc.format = flutter::gpu::ToImpellerPixelFormat(format);
  desc.sample_count = impeller::SampleCount::kCount1;
  desc.type = impeller::TextureType::kTexture2D;
  desc.mip_count = 1;
  desc.usage = impeller::TextureUsage::kRenderTarget;
  auto source = impeller::WrapTextureSourceVK(
      context, desc, impeller::vk::Image(reinterpret_cast<VkImage>(image)));
  if (!source) return false;
  auto tex = std::make_shared<impeller::TextureVK>(context, std::move(source));
  auto res = fml::MakeRefCounted<flutter::gpu::Texture>(std::move(tex));
  res->AssociateWithDartWrapper(wrapper);
  return true;
}
// Host acquired the image and waited the per-image fence. The render pass clears
// every pixel, so discard previous contents, including the tracked layout.
extern "C" FLUTTER_GPU_EXPORT bool InternalFlutterGpu_Texture_DiscardBorrowedSwapchain(
    flutter::gpu::Texture* wrapper) {
  auto& tex=impeller::TextureVK::Cast(*wrapper->GetTexture());
  if (!tex.IsSwapchainImage()) return false;
  tex.SetLayoutWithoutEncoding(impeller::vk::ImageLayout::eUndefined);
  return true;
}
extern "C" FLUTTER_GPU_EXPORT int InternalFlutterGpu_Texture_BorrowedSwapchainLayout(
    flutter::gpu::Texture* wrapper) {
  return static_cast<int>(impeller::TextureVK::Cast(*wrapper->GetTexture()).GetLayout());
}''')
elif sys.argv[2]=="dart":
    # root is Flutter SDK, package location same monorepo package.
    gpu="packages/flutter_gpu/lib/src/"
    edit(gpu+"buffer.dart","  final StorageMode storageMode;\n  final int sizeInBytes;","""  /// Experimental same-device Vulkan buffer borrowed for read-only GPU binding.
  DeviceBuffer.borrowVulkan(GpuContext context, int handle, int ownerDevice, int bytes)
    : storageMode = StorageMode.devicePrivate, sizeInBytes = bytes {
    _valid = _borrowVulkan(context, handle, ownerDevice, bytes);
    if (!_valid) throw StateError('Vulkan buffer borrow failed');
  }
  @Native<Bool Function(Handle, Pointer<Void>, Uint64, Uint64, Int)>(
    symbol: 'InternalFlutterGpu_DeviceBuffer_BorrowVulkan',
  )
  external bool _borrowVulkan(GpuContext context, int handle, int ownerDevice, int bytes);

  final StorageMode storageMode;
  final int sizeInBytes;""")
    edit(gpu+"texture.dart","  GpuContext _gpuContext;","""  /// Experimental swapchain texture. The host owns the VkImage.
  Texture.borrowSwapchain(GpuContext context, int handle, int ownerDevice,
      PixelFormat format, int width, int height)
    : _gpuContext=context, storageMode=StorageMode.devicePrivate,
      format=format, width=width, height=height, sampleCount=1,
      textureType=TextureType.texture2D, enableRenderTargetUsage=true,
      enableShaderReadUsage=false, enableShaderWriteUsage=false,
      mipLevelCount=1, layerCount=1 {
    _valid=_borrowSwapchain(context,handle,ownerDevice,format.index,width,height);
    if (!_valid) throw StateError('Vulkan swapchain image borrow failed');
  }
  @Native<Bool Function(Handle, Pointer<Void>, Uint64, Uint64, Int, Int, Int)>(
    symbol: 'InternalFlutterGpu_Texture_BorrowSwapchain',
  )
  external bool _borrowSwapchain(GpuContext context,int handle,int ownerDevice,int format,int width,int height);
  @Native<Bool Function(Pointer<Void>)>(symbol:'InternalFlutterGpu_Texture_DiscardBorrowedSwapchain')
  external bool discardBorrowedSwapchain();
  @Native<Int Function(Pointer<Void>)>(symbol:'InternalFlutterGpu_Texture_BorrowedSwapchainLayout')
  external int borrowedSwapchainLayout();

  GpuContext _gpuContext;""")
else: raise SystemExit("expected engine or dart")
