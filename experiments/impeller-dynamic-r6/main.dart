import 'dart:async';
import 'dart:convert';
import 'dart:ffi' as ffi;
import 'dart:io';
import 'dart:math' as math;
import 'dart:typed_data';
import 'dart:ui' as ui;
import 'package:flutter_gpu/gpu.dart' as gpu;
import 'package:vector_math/vector_math.dart' as vm;
const warm=30,total=210,quadStride=160;
final host=ffi.DynamicLibrary.process();
typedef U64Native=ffi.Uint64 Function();
typedef U64Dart=int Function();
final complete=host.lookupFunction<U64Native,U64Dart>('cavetto_gpu_completed_present');
final rawBytes=host.lookupFunction<U64Native,U64Dart>('cavetto_raw_scene_bytes');
final nativeDevice=host.lookupFunction<U64Native,U64Dart>('cavetto_native_device');
final acquire=host.lookupFunction<U64Native,U64Dart>('cavetto_direct_acquire');
final present=host.lookupFunction<ffi.Int Function(ffi.Uint64,ffi.Int),int Function(int,int)>('cavetto_direct_present');
final vkFormat=host.lookupFunction<ffi.Int Function(),int Function()>('cavetto_swapchain_format');
final resetTrace=host.lookupFunction<ffi.Void Function(),void Function()>('cavetto_reset_trace');
final trace=host.lookupFunction<ffi.Uint64 Function(ffi.Int),int Function(int)>('cavetto_trace');
final prepare=host.lookupFunction<ffi.Uint64 Function(ffi.Uint32),int Function(int)>('cavetto_dynamic_prepare');
final capacity=host.lookupFunction<U64Native,U64Dart>('cavetto_dynamic_capacity');
final generation=host.lookupFunction<U64Native,U64Dart>('cavetto_dynamic_generation');
final meta=host.lookupFunction<ffi.Uint64 Function(ffi.Int),int Function(int)>('cavetto_dynamic_meta');
final dump=host.lookupFunction<ffi.Void Function(),void Function()>('cavetto_dynamic_dump');
gpu.BufferView view(gpu.DeviceBuffer b,[int offset=0,int? length])=>gpu.BufferView(b,offsetInBytes:offset,lengthInBytes:length??b.sizeInBytes);
class Borrowed {final int generation,handle;final gpu.DeviceBuffer buffer;Borrowed(this.generation,this.handle,this.buffer);}
Future<void> main()async{
 final env=Platform.environment,w=int.parse(Platform.environment['DIRECT_WIDTH']!),h=int.parse(Platform.environment['DIRECT_HEIGHT']!),n=int.parse(Platform.environment['DIRECT_COUNT']!);
 final mode=env['DRAW_MODE']!,profile=env['DYNAMIC_PROFILE']!,dir=env['DIRECT_OUT']!;
 final ctx=gpu.gpuContext,lib=(await gpu.ShaderLibrary.fromAsset('assets/quad.shaderbundle'))!;
 final vertex=lib['RawVertex']!,frag=lib['ColorFragment']!;
 final unit=ctx.createDeviceBufferWithCopy(ByteData.sublistView(Float32List.fromList([0,0,1,0,1,1,0,1])));
 final index=ctx.createDeviceBufferWithCopy(ByteData.sublistView(Uint16List.fromList([0,1,2,0,2,3])));
 final pipeline=ctx.createRenderPipeline(vertex,frag,vertexLayout:const gpu.VertexLayout(buffers:[
   gpu.VertexBuffer(strideInBytes:8,attributes:[gpu.VertexAttribute(name:'unit_pos',format:gpu.VertexFormat.float32x2)]),
   gpu.VertexBuffer(strideInBytes:quadStride,stepMode:gpu.VertexStepMode.instance,attributes:[gpu.VertexAttribute(name:'quad_bounds',format:gpu.VertexFormat.float32x4,offsetInBytes:8),gpu.VertexAttribute(name:'quad_hsla',format:gpu.VertexFormat.float32x4,offsetInBytes:48)])
 ]));
 final int alignment=math.max(1,ctx.minimumUniformByteAlignment).toInt();final int stride=((16+alignment-1)~/alignment)*alignment;
 final table=ByteData(stride*total);
 for(int tick=0;tick<total;tick++){final off=tick*stride;table.setFloat32(off,tick==total-1?-w.toDouble():w.toDouble(),Endian.host);table.setFloat32(off+4,h.toDouble(),Endian.host);table.setFloat32(off+8,0,Endian.host);table.setFloat32(off+12,0,Endian.host);}
 final uniforms=ctx.createDeviceBufferWithCopy(table);
 final borrowedTargets=<int,gpu.Texture>{},borrowedBuffers=<int,Borrowed>{};
 final dispatcher=ui.PlatformDispatcher.instance;
 final clock=Stopwatch()..start(),rss=<int>[],times=<int>[],encodes=<int>[],submits=<int>[],completions=<int,int>{};
 int seq=0,draws=0,wrappers=0;bool wrote=false;
 final watchdog=Timer(const Duration(seconds:105),(){stderr.writeln('WATCHDOG seq=$seq completed=${complete()} callbacks=${completions.length}');exit(9);});
 void finish(){
  if(wrote||seq<total)return;
  if(complete()<total||completions.length!=total){Timer(const Duration(milliseconds:50),finish);return;}
  if(complete()!=total)throw StateError('unexpected presents');
  wrote=true;final peak=ProcessInfo.maxRss;
  dump(); // Independent authoritative RGB golden + copy counters, strictly post-timing.
  final data={
    'mode':mode,'profile':profile,'w':w,'h':h,'n':n,'final_scene_bytes':rawBytes(),'geometry_builds':meta(0),'structural_events':meta(1),'logical_updates':meta(2),'logical_dirty_bytes':meta(3),'peak_mapped_gpu_bytes':meta(4),'buffer_allocations':meta(5),'buffer_retirements':meta(6),'buffer_slots':meta(7),'dart_buffer_wrappers_created':wrappers,'layout_passes':0,'cpu_repacked_bytes':0,'flutter_geometry_upload_bytes':0,'animation_table_upload':table.lengthInBytes,'unit_index_upload':44,'canvas_compositions':0,'draws':draws,'submits':seq,'gpu_completed':completions.length,'consumer_completed':complete(),'offscreen_textures':0,'swapchain_wrappers':borrowedTargets.length,'peak_rss':peak,'rss':rss,'frame_us':times.skip(warm).toList(),'encode_us':encodes.skip(warm).toList(),'submit_us':submits.skip(warm).toList(),'gpu_complete_us':[for(int f=warm;f<total;f++)completions[f]!],'same_native_buffer_binds':trace(0),'swapchain_renderpasses':trace(1),'offscreen_renderpasses':trace(2),'gpu_copy_buffer_calls':trace(3),'gpu_copy_image_calls':trace(4),'gpu_blit_calls':trace(5),'gpu_copy_buffer_image_calls':trace(6),'direct_acquires':trace(7),'direct_presents':trace(8),'gpu_readback_calls':trace(9),'gpu_update_calls':trace(10)
  };
  File('$dir/direct-$w-$h-$n.json').writeAsStringSync(jsonEncode(data));
  print('DYNAMIC_READY $mode $profile actual=$seq generations=${meta(5)} retirements=${meta(6)} binds=${trace(0)}');watchdog.cancel();
 }
 dispatcher.onMetricsChanged=(){if(seq<total)dispatcher.scheduleFrame();};
 resetTrace();
 dispatcher.onDrawFrame=(){
  if(seq>=total)return;
  final v=dispatcher.implicitView??(dispatcher.views.isEmpty?null:dispatcher.views.first);
  if(v==null||v.physicalSize.width.round()!=w||v.physicalSize.height.round()!=h){dispatcher.scheduleFrame();return;}
  final started=clock.elapsedMicroseconds;
  final imageHandle=acquire();if(imageHandle==0)throw StateError('acquire returned null');
  final nativeHandle=prepare(seq),gen=generation(),bytes=rawBytes(),cap=capacity();
  if(nativeHandle==0||bytes>cap||bytes%quadStride!=0)throw StateError('invalid native span');
  var b=borrowedBuffers[imageHandle];if(b==null||b.generation!=gen){
   b=Borrowed(gen,nativeHandle,gpu.DeviceBuffer.borrowVulkan(ctx,nativeHandle,nativeDevice(),cap));borrowedBuffers[imageHandle]=b;wrappers++;
  }
  if(b.handle!=nativeHandle)throw StateError('native handle changed without generation');
  final target=borrowedTargets.putIfAbsent(imageHandle,()=>gpu.Texture.borrowSwapchain(ctx,imageHandle,nativeDevice(),vkFormat()==44?gpu.PixelFormat.b8g8r8a8UNormInt:gpu.PixelFormat.r8g8b8a8UNormInt,w,h));
  if(!target.discardBorrowedSwapchain())throw StateError('discard layout rejected');
  final cmd=ctx.createCommandBuffer();
  final pass=cmd.createRenderPass(gpu.RenderTarget.singleColor(gpu.ColorAttachment(texture:target,clearValue:vm.Vector4(0,0,0,1))));
  pass.bindPipeline(pipeline);pass.setCullMode(gpu.CullMode.none);pass.setPrimitiveType(gpu.PrimitiveType.triangle);
  pass.bindUniform(vertex.getUniformSlot('FrameInfo'),view(uniforms,seq*stride,16));pass.bindVertexBuffer(view(unit),slot:0);pass.bindVertexBuffer(view(b.buffer,0,bytes),slot:1);pass.bindIndexBuffer(view(index),gpu.IndexType.int16);pass.drawIndexed(6,instanceCount:bytes~/quadStride);draws++;
  final enc=clock.elapsedMicroseconds,tick=seq;
  cmd.submit(completionCallback:(ok){if(!ok)throw StateError('GPU failed at $tick');completions[tick]=clock.elapsedMicroseconds-started;});
  final sub=clock.elapsedMicroseconds;
  if(present(imageHandle,target.borrowedSwapchainLayout())!=1)throw StateError('native present failed');
  encodes.add(enc-started);submits.add(sub-enc);times.add(clock.elapsedMicroseconds-started);
  if(seq%15==0||seq==total-1)rss.add(ProcessInfo.currentRss);
  seq++;if(seq<total)dispatcher.scheduleFrame();else Timer(const Duration(milliseconds:100),finish);
 };
 dispatcher.scheduleFrame();
}
