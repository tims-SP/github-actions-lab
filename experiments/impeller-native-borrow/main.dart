import 'dart:async';
import 'dart:convert';
import 'dart:ffi' as ffi;
import 'dart:io';
import 'dart:math' as math;
import 'dart:typed_data';
import 'dart:ui' as ui;
import 'package:flutter_gpu/gpu.dart' as gpu;
import 'package:vector_math/vector_math.dart' as vm;
const warm=30,measured=180,total=warm+measured,poolSize=4,quadStride=160;
final host=ffi.DynamicLibrary.process();
typedef U64Native=ffi.Uint64 Function();
typedef U64Dart=int Function();
final complete=host.lookupFunction<U64Native,U64Dart>('cavetto_gpu_completed_present');
final rawBytes=host.lookupFunction<U64Native,U64Dart>('cavetto_raw_scene_bytes');
final rawPtr=host.lookupFunction<ffi.Pointer<ffi.Uint8> Function(),ffi.Pointer<ffi.Uint8> Function()>('cavetto_raw_scene');
final nativeBuffer=host.lookupFunction<U64Native,U64Dart>('cavetto_native_buffer');
final nativeDevice=host.lookupFunction<U64Native,U64Dart>('cavetto_native_device');
final nativeUpload=host.lookupFunction<U64Native,U64Dart>('cavetto_producer_upload');
final acquire=host.lookupFunction<U64Native,U64Dart>('cavetto_direct_acquire');
final present=host.lookupFunction<ffi.Int Function(ffi.Uint64,ffi.Int),int Function(int,int)>('cavetto_direct_present');
final vkFormat=host.lookupFunction<ffi.Int Function(),int Function()>('cavetto_swapchain_format');
final resetTrace=host.lookupFunction<ffi.Void Function(),void Function()>('cavetto_reset_trace');
final trace=host.lookupFunction<ffi.Uint64 Function(ffi.Int),int Function(int)>('cavetto_trace');
gpu.BufferView view(gpu.DeviceBuffer b,[int offset=0,int? length])=>gpu.BufferView(b,offsetInBytes:offset,lengthInBytes:length??b.sizeInBytes);
Future<void> main()async{
 final env=Platform.environment,w=int.parse(Platform.environment['DIRECT_WIDTH']!),h=int.parse(Platform.environment['DIRECT_HEIGHT']!),n=int.parse(Platform.environment['DIRECT_COUNT']!);
 final mode=env['DRAW_MODE']!,dir=env['DIRECT_OUT']!;
 final direct=mode=='raw_direct',borrow=direct||mode=='raw_borrow',packed=mode=='packed_copy';
 final bytes=rawBytes();if(bytes!=(n+1)*quadStride)throw StateError('raw scene byte count mismatch');
 final ctx=gpu.gpuContext,lib=(await gpu.ShaderLibrary.fromAsset('assets/quad.shaderbundle'))!;
 final vertex=lib[packed?'InstanceVertex':'RawVertex']!,frag=lib['ColorFragment']!;
 final unit=ctx.createDeviceBufferWithCopy(ByteData.sublistView(Float32List.fromList([0,0,1,0,1,1,0,1])));
 final index=ctx.createDeviceBufferWithCopy(ByteData.sublistView(Uint16List.fromList([0,1,2,0,2,3])));
 int upload=0,packBytes=0;
 late gpu.DeviceBuffer geometry;
 if(borrow){geometry=gpu.DeviceBuffer.borrowVulkan(ctx,nativeBuffer(),nativeDevice(),bytes);}
 else if(packed){
   final b=ByteData.sublistView(rawPtr().asTypedList(bytes)),packedData=Float32List((n+1)*8);
   for(int i=0;i<n+1;i++){
     final off=i*quadStride,j=i*8;
     for(int k=0;k<4;k++)packedData[j+k]=b.getFloat32(off+8+k*4,Endian.host);
     final hue=b.getFloat32(off+48,Endian.host)*6,s=b.getFloat32(off+52,Endian.host),l=b.getFloat32(off+56,Endian.host),a=b.getFloat32(off+60,Endian.host);
     final c=(1-(2*l-1).abs())*s,x=c*(1-(hue%2-1).abs()),m=l-c/2;
     final col=hue<1?[c,x,0.0]:hue<2?[x,c,0.0]:hue<3?[0.0,c,x]:hue<4?[0.0,x,c]:hue<5?[x,0.0,c]:[c,0.0,x];
     for(int k=0;k<3;k++)packedData[j+4+k]=col[k]+m;
     packedData[j+7]=a;
   }
   packBytes=packedData.lengthInBytes;geometry=ctx.createDeviceBufferWithCopy(ByteData.sublistView(packedData));upload=packBytes;
 }else{geometry=ctx.createDeviceBufferWithCopy(ByteData.sublistView(rawPtr().asTypedList(bytes)));upload=bytes;}
 final pipeline=ctx.createRenderPipeline(vertex,frag,vertexLayout:gpu.VertexLayout(buffers:[
   const gpu.VertexBuffer(strideInBytes:8,attributes:[gpu.VertexAttribute(name:'unit_pos',format:gpu.VertexFormat.float32x2)]),
   packed?const gpu.VertexBuffer(strideInBytes:32,stepMode:gpu.VertexStepMode.instance,attributes:[gpu.VertexAttribute(name:'instance_rect',format:gpu.VertexFormat.float32x4),gpu.VertexAttribute(name:'instance_color',format:gpu.VertexFormat.float32x4,offsetInBytes:16)]):
   const gpu.VertexBuffer(strideInBytes:quadStride,stepMode:gpu.VertexStepMode.instance,attributes:[gpu.VertexAttribute(name:'quad_bounds',format:gpu.VertexFormat.float32x4,offsetInBytes:8),gpu.VertexAttribute(name:'quad_hsla',format:gpu.VertexFormat.float32x4,offsetInBytes:48)])
 ]));
 final int alignment=math.max(1,ctx.minimumUniformByteAlignment).toInt();final int stride=((16+alignment-1)~/alignment)*alignment;
 final table=ByteData(stride*total);
 for(int tick=0;tick<total;tick++){final off=tick*stride;table.setFloat32(off,tick==total-1?-w.toDouble():w.toDouble(),Endian.host);table.setFloat32(off+4,h.toDouble(),Endian.host);table.setFloat32(off+8,(tick%9-4).toDouble(),Endian.host);table.setFloat32(off+12,(tick%7-3).toDouble(),Endian.host);}
 final uniforms=ctx.createDeviceBufferWithCopy(table);
 final pool=<gpu.Texture>[],images=<ui.Image>[],borrowedTargets=<int,gpu.Texture>{},lastUsed=List<int>.filled(poolSize,0);
 if(!direct)for(int i=0;i<poolSize;i++){final t=ctx.createTexture(gpu.StorageMode.devicePrivate,w,h,format:gpu.PixelFormat.r8g8b8a8UNormInt);pool.add(t);images.add(t.asImage());}
 final dispatcher=ui.PlatformDispatcher.instance;
 final clock=Stopwatch()..start(),rss=<int>[],times=<int>[],encodes=<int>[],submits=<int>[],completions=<int,int>{},timing=<ui.FrameTiming>[];
 int seq=0,backpressure=0,compositions=0,draws=0;bool wrote=false;
 final watchdog=Timer(const Duration(seconds:100),(){stderr.writeln('WATCHDOG seq=$seq completed=${complete()} callbacks=${completions.length}');exit(9);});
 void finish(){
  if(wrote||seq<total)return;
  if(complete()<total||completions.length!=total||(!direct&&timing.length<total)){Timer(const Duration(milliseconds:50),finish);return;}
  if(complete()!=total)throw StateError('unexpected presents');
  wrote=true;
  final data={
    'mode':mode,'w':w,'h':h,'n':n,'scene_records':n+1,'scene_bytes':bytes,'geom_upload_by_flutter':upload,'geom_upload_by_native_producer':nativeUpload(),'cpu_repacked_bytes':packBytes,'unit_index_upload':44,'animation_table_upload':table.lengthInBytes,'geometry_builds':1,'layout_passes':0,'frame_geometry_upload':0,'canvas_compositions':compositions,'draws':draws,'submits':seq,'reported':timing.length,'gpu_completed':completions.length,'consumer_completed':complete(),'backpressure':backpressure,'offscreen_textures':pool.length,'swapchain_wrappers':borrowedTargets.length,'peak_rss':ProcessInfo.maxRss,'rss':rss,'frame_us':times.skip(warm).toList(),'encode_us':encodes.skip(warm).toList(),'submit_us':submits.skip(warm).toList(),'gpu_complete_us':[for(int f=warm;f<total;f++)completions[f]!],'same_native_buffer_binds':trace(0),'swapchain_renderpasses':trace(1),'offscreen_renderpasses':trace(2),'gpu_copy_buffer_calls':trace(3),'gpu_copy_image_calls':trace(4),'gpu_blit_calls':trace(5),'gpu_copy_buffer_image_calls':trace(6),'direct_acquires':trace(7),'direct_presents':trace(8),'gpu_readback_calls':trace(9),'gpu_update_calls':trace(10),'depth_dependency_repairs':trace(11)
  };
  File('$dir/direct-$w-$h-$n.json').writeAsStringSync(jsonEncode(data));
  print('RAW_READY $mode actual=$seq nativeBinds=${trace(0)} swapchainPasses=${trace(1)} offscreen=${trace(2)} completed=${complete()}');watchdog.cancel();
 }
 dispatcher.onReportTimings=(batch){timing.addAll(batch);if(seq==total)Timer(const Duration(milliseconds:20),finish);};
 dispatcher.onMetricsChanged=(){if(seq<total)dispatcher.scheduleFrame();};
 final imagePaint=ui.Paint()..filterQuality=ui.FilterQuality.none..isAntiAlias=false;
 resetTrace();
 dispatcher.onDrawFrame=(){
  if(seq>=total)return;
  final v=dispatcher.implicitView??(dispatcher.views.isEmpty?null:dispatcher.views.first);
  if(v==null||v.physicalSize.width.round()!=w||v.physicalSize.height.round()!=h){dispatcher.scheduleFrame();return;}
  final started=clock.elapsedMicroseconds;
  int slot=-1,imageHandle=0;
  late gpu.Texture target;
  if(direct){
   imageHandle=acquire();if(imageHandle==0)throw StateError('acquire returned null');
   target=borrowedTargets.putIfAbsent(imageHandle,()=>gpu.Texture.borrowSwapchain(ctx,imageHandle,nativeDevice(),vkFormat()==44?gpu.PixelFormat.b8g8r8a8UNormInt:gpu.PixelFormat.r8g8b8a8UNormInt,w,h));
   if(!target.discardBorrowedSwapchain())throw StateError('discard layout rejected');
  }else{
   final done=complete();for(int i=0;i<poolSize;i++){if(lastUsed[i]<=done){slot=i;break;}}
   if(slot<0){backpressure++;dispatcher.scheduleFrame();return;}lastUsed[slot]=seq+1;target=pool[slot];
  }
  final cmd=ctx.createCommandBuffer();
  final pass=cmd.createRenderPass(gpu.RenderTarget.singleColor(gpu.ColorAttachment(texture:target,clearValue:vm.Vector4(0,0,0,1))));
  pass.bindPipeline(pipeline);pass.setCullMode(gpu.CullMode.none);pass.setPrimitiveType(gpu.PrimitiveType.triangle);
  pass.bindUniform(vertex.getUniformSlot('FrameInfo'),view(uniforms,seq*stride,16));pass.bindVertexBuffer(view(unit),slot:0);pass.bindVertexBuffer(view(geometry),slot:1);pass.bindIndexBuffer(view(index),gpu.IndexType.int16);pass.drawIndexed(6,instanceCount:n+1);draws++;
  final enc=clock.elapsedMicroseconds,tick=seq;
  cmd.submit(completionCallback:(ok){if(!ok)throw StateError('GPU failed at $tick');completions[tick]=clock.elapsedMicroseconds-started;});
  final sub=clock.elapsedMicroseconds;
  if(direct){if(present(imageHandle,target.borrowedSwapchainLayout())!=1)throw StateError('native present failed');}
  else{
   final r=ui.PictureRecorder(),c=ui.Canvas(r);
   c.drawImage(images[slot],ui.Offset.zero,imagePaint);
   final picture=r.endRecording(),builder=ui.SceneBuilder()..addPicture(ui.Offset.zero,picture,willChangeHint:true);
   final scene=builder.build();v.render(scene);compositions++;scene.dispose();picture.dispose();
  }
  encodes.add(enc-started);submits.add(sub-enc);times.add(clock.elapsedMicroseconds-started);
  if(seq%15==0||seq==total-1)rss.add(ProcessInfo.currentRss);
  seq++;if(seq<total)dispatcher.scheduleFrame();else Timer(const Duration(milliseconds:100),finish);
 };
 dispatcher.scheduleFrame();
}
