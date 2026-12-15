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
final nativeDevice=host.lookupFunction<U64Native,U64Dart>('cavetto_native_device');
final acquire=host.lookupFunction<U64Native,U64Dart>('cavetto_direct_acquire');
final present=host.lookupFunction<ffi.Int Function(ffi.Uint64,ffi.Int),int Function(int,int)>('cavetto_direct_present');
final vkFormat=host.lookupFunction<ffi.Int Function(),int Function()>('cavetto_swapchain_format');
final resetTrace=host.lookupFunction<ffi.Void Function(),void Function()>('cavetto_reset_trace');
final trace=host.lookupFunction<ffi.Uint64 Function(ffi.Int),int Function(int)>('cavetto_trace');
final prepare=host.lookupFunction<ffi.Void Function(ffi.Int),void Function(int)>('cavetto_resource_prepare');
int Function(int) number(String name)=>host.lookupFunction<ffi.Uint64 Function(ffi.Int),int Function(int)>(name);
final handle=number('cavetto_resource_handle'),size=number('cavetto_resource_size'),bytesTotal=number('cavetto_resource_total'),count=number('cavetto_resource_count');
final pathBatchPtr=host.lookupFunction<ffi.Pointer<ffi.Uint32> Function(ffi.Uint32),ffi.Pointer<ffi.Uint32> Function(int)>('cavetto_path_batches');
final pathBatchCount=host.lookupFunction<U64Native,U64Dart>('cavetto_path_batch_count');
final atlasImageTrace=number('cavetto_atlas_image_trace');
final payload=number('cavetto_resource_payload'),capacity=number('cavetto_resource_capacity'),generation=number('cavetto_resource_generation'),version=number('cavetto_resource_version'),compared=number('cavetto_resource_compared'),zeroed=number('cavetto_resource_zeroed');
final isLive=host.lookupFunction<ffi.Int Function(ffi.Uint64),int Function(int)>('cavetto_resource_is_live');
final waitReaders=host.lookupFunction<ffi.Void Function(),void Function()>('cavetto_wait_resource_readers');
final textBatchesPtr=host.lookupFunction<ffi.Pointer<ffi.Uint32> Function(),ffi.Pointer<ffi.Uint32> Function()>('cavetto_text_batches');
final textBatchesSize=host.lookupFunction<U64Native,U64Dart>('cavetto_text_batches_size');
final atlasRetiredPtr=host.lookupFunction<ffi.Pointer<ffi.Uint32> Function(),ffi.Pointer<ffi.Uint32> Function()>('cavetto_atlas_retired');
final atlasRetiredSize=host.lookupFunction<U64Native,U64Dart>('cavetto_atlas_retired_size');
final metadataSize=host.lookupFunction<U64Native,U64Dart>('cavetto_resource_metadata_size');
final metadata=host.lookupFunction<ffi.Pointer<ffi.Uint32> Function(),ffi.Pointer<ffi.Uint32> Function()>('cavetto_resource_metadata');
final gamma=host.lookupFunction<ffi.Float Function(ffi.Int),double Function(int)>('cavetto_resource_gamma');
gpu.BufferView view(gpu.DeviceBuffer b,[int offset=0,int? length])=>gpu.BufferView(b,offsetInBytes:offset,lengthInBytes:length??b.sizeInBytes);
Future<void> main()async{
 final env=Platform.environment,w=int.parse(env['DIRECT_WIDTH']!),h=int.parse(env['DIRECT_HEIGHT']!),n=int.parse(env['DIRECT_COUNT']!);
 final mode=env['DRAW_MODE']!,profile=env['RESOURCE_PROFILE']!,kind=env['RESOURCE_KIND']!,dir=env['DIRECT_OUT']!;
 final ubo=mode=='flutter_ubo'&&kind=='path';if(profile=='sparse'&&!ubo)throw StateError('sparse stable spans require UBO path mode');
 final ctx=gpu.gpuContext,lib=(await gpu.ShaderLibrary.fromAsset('assets/quad.shaderbundle'))!;
 final unit=ctx.createDeviceBufferWithCopy(ByteData.sublistView(Float32List.fromList([0,0,1,0,1,1,0,1])));
 final index=ctx.createDeviceBufferWithCopy(ByteData.sublistView(Uint16List.fromList([0,1,2,0,2,3])));
 final gammaBuffer=ctx.createDeviceBufferWithCopy(ByteData.sublistView(Float32List.fromList([for(int i=0;i<4;i++)gamma(i)])));
 const f4=gpu.VertexFormat.float32x4,f2=gpu.VertexFormat.float32x2,i4=gpu.VertexFormat.sint32x4,u4=gpu.VertexFormat.uint32x4;
 gpu.VertexAttribute attr(String name,gpu.VertexFormat format,int off)=>gpu.VertexAttribute(name:name,format:format,offsetInBytes:off);
 final vs=[lib['RawVertex']!,lib[ubo?'PathUboVertex':'PathVertex']!,lib['MonoVertex']!,lib['PolyVertex']!,lib['MonoVertex']!,lib['MonoVertex']!],fs=[lib['ColorFragment']!,lib[ubo?'PathUboFragment':'PathFragment']!,lib['MonoFragment']!,lib['PolyFragment']!,lib['SubpixelMask']!,lib['SubpixelColor']!];
 final strides=[160,56,112,96,112,112],keys=[0,1,4,5,7,7];
 final attrs=[
 [attr('quad_bounds',f4,8),attr('quad_hsla',f4,48)],
 [attr('tile_header',u4,0),attr('tile_bounds',f4,16),attr('tile_reference',f2,32),attr('tile_box',f4,40)],
 [attr('tile_rect',i4,24),attr('glyph_bounds',f4,40),attr('clip_bounds',f4,56),attr('glyph_hsla',f4,72)],
 [attr('tile_rect',i4,24),attr('opacity',gpu.VertexFormat.float32,44),attr('glyph_bounds',f4,48),attr('clip_bounds',f4,64)],
 [attr('tile_rect',i4,24),attr('glyph_bounds',f4,40),attr('clip_bounds',f4,56),attr('glyph_hsla',f4,72)],
 [attr('tile_rect',i4,24),attr('glyph_bounds',f4,40),attr('clip_bounds',f4,56),attr('glyph_hsla',f4,72)]
 ];
 final pipelines=[for(int i=0;i<6;i++)ctx.createRenderPipeline(vs[i],fs[i],vertexLayout:gpu.VertexLayout(buffers:[
   gpu.VertexBuffer(strideInBytes:8,attributes:[attr('unit_pos',f2,0)]),
   gpu.VertexBuffer(strideInBytes:strides[i],stepMode:gpu.VertexStepMode.instance,attributes:attrs[i])
 ]))];
 final int alignment=math.max(1,ctx.minimumUniformByteAlignment).toInt(),stride=((16+alignment-1)~/alignment)*alignment;
 final table=ByteData(stride*2);
 for(int p=0;p<2;p++){table.setFloat32(p*stride,p==1?-w.toDouble():w.toDouble(),Endian.host);table.setFloat32(p*stride+4,h.toDouble(),Endian.host);}
 final uniforms=ctx.createDeviceBufferWithCopy(table);
 final borrowedTargets=<int,gpu.Texture>{},buffers=<int,gpu.DeviceBuffer>{},textures=<int,gpu.Texture>{};
 final wrappersByGeneration=<int,gpu.DeviceBuffer>{};final textureVersions=<int,int>{};final retired=<(int,Object)>[];
 final phaseUploads=<Map<String,int>>[];
 Uint32List batches=Uint32List(0);List<List<int>> textBatches=[];gpu.DeviceBuffer? pathOffsets;
 final sampler=gpu.SamplerOptions(minFilter:gpu.MinMagFilter.linear,magFilter:gpu.MinMagFilter.linear);
 int drawCalls=0,wrappers=0,copyCalls=0,atlasClears=0,pathBytes=0,atlasBytes=0,readerWaits=0,readerWaitUs=0;
 int atlasRetired=0,atlasPeakPages=0;
 int atlasKey(int kind,int page)=>1000+kind*100000+page;
 gpu.Texture ensureAtlas(int kind,int page){
  final key=atlasKey(kind,page);final existing=textures[key];if(existing!=null)return existing;
  final cb=ctx.createCommandBuffer();
  final t=ctx.createTexture(gpu.StorageMode.devicePrivate,1024,1024,format:kind==0?gpu.PixelFormat.r8UNormInt:gpu.PixelFormat.b8g8r8a8UNormInt);
  textures[key]=t;cb.createRenderPass(gpu.RenderTarget.singleColor(gpu.ColorAttachment(texture:t,clearValue:vm.Vector4.zero())));atlasClears++;cb.submit();
  atlasPeakPages=math.max(atlasPeakPages,textures.keys.where((k)=>k>=1000).length).toInt();return t;
 }
 final normalBlend=gpu.ColorBlendEquation();
 final subMaskBlend=gpu.ColorBlendEquation(sourceColorBlendFactor:gpu.BlendFactor.zero,destinationColorBlendFactor:gpu.BlendFactor.oneMinusSourceColor,sourceAlphaBlendFactor:gpu.BlendFactor.zero,destinationAlphaBlendFactor:gpu.BlendFactor.one);
 final subColorBlend=gpu.ColorBlendEquation(sourceColorBlendFactor:gpu.BlendFactor.one,destinationColorBlendFactor:gpu.BlendFactor.one,sourceAlphaBlendFactor:gpu.BlendFactor.one,destinationAlphaBlendFactor:gpu.BlendFactor.zero);
 void revision(int phase,int tick){
  prepare(phase);buffers.clear();wrappersByGeneration.removeWhere((gen,_)=>isLive(gen)==0);retired.removeWhere((e)=>e.$1<=complete());
  for(int k=0;k<8;k++){final len=size(k);if(len==0)continue;final gen=generation(k);final b=wrappersByGeneration.putIfAbsent(gen,(){wrappers++;return gpu.DeviceBuffer.borrowVulkan(ctx,handle(k),nativeDevice(),capacity(k));});buffers[k]=b;}
  
  bool waited=false;void waitOnce(){if(phase>0&&!waited){final t=Stopwatch()..start();waitReaders();readerWaits++;readerWaitUs+=t.elapsedMicroseconds;waited=true;}}
  gpu.CommandBuffer? uploads;gpu.CommandBuffer uploadCmd()=>uploads??=ctx.createCommandBuffer();int phasePath=0,phaseGlyph=0,phaseCopies=0;
  for(final k in (ubo?<int>[]:[2,3])){
   final len=size(k);if(len==0)continue;if(len%16!=0)throw StateError('non-vec4 resource');
   const width=1024;final words=len~/16,rows=words~/width,rest=words%width;
   if(textureVersions[k]==version(k))continue;if(textures[k]!=null)waitOnce();final height=rows+(rest==0?0:1);var t=textures[k];if(t==null||t.height<height){if(t!=null)retired.add((tick,t));t=ctx.createTexture(gpu.StorageMode.devicePrivate,width,height,format:gpu.PixelFormat.r32g32b32a32Float,enableRenderTargetUsage:false);textures[k]=t;}textureVersions[k]=version(k);
   if(rows>0){uploadCmd().copyBufferToTexture(view(buffers[k]!,0,rows*width*16),gpu.TextureRegion(t,width:width,height:rows));phaseCopies++;}
   if(rest>0){uploadCmd().copyBufferToTexture(view(buffers[k]!,rows*width*16,rest*16),gpu.TextureRegion(t,x:0,y:rows,width:rest,height:1));phaseCopies++;}
   phasePath+=len;
  }
  if(ubo){
   final ptr=pathBatchPtr(math.max(16,alignment).toInt()),num=pathBatchCount();if(num==0)throw StateError('empty path batches');
   batches=ptr.asTypedList(num*4);
   final gen=generation(8);pathOffsets=wrappersByGeneration.putIfAbsent(gen,(){wrappers++;return gpu.DeviceBuffer.borrowVulkan(ctx,handle(8),nativeDevice(),capacity(8));});wrappersByGeneration.removeWhere((g,_)=>isLive(g)==0);

  }
  final retires=atlasRetiredSize()~/4;if(retires%2!=0)throw StateError('invalid atlas retire list');
  if(retires>0){waitOnce();final r=atlasRetiredPtr().asTypedList(retires);
   for(int i=0;i<retires;i+=2){final t=textures.remove(atlasKey(r[i],r[i+1]));if(t==null)throw StateError('retiring missing page');retired.add((tick,t));atlasRetired++;}
  }
  final words=metadataSize()~/4;
  if(words%8!=0)throw StateError('invalid atlas metadata length');
  if(words>0){waitOnce();final m=metadata().asTypedList(words);
   for(int i=0;i<words;i+=8){ensureAtlas(m[i+5],m[i+6]);}
   for(int i=0;i<words;i+=8){final len=m[i+7];
    uploadCmd().copyBufferToTexture(view(buffers[6]!,m[i],len),gpu.TextureRegion(textures[atlasKey(m[i+5],m[i+6])]!,x:m[i+1],y:m[i+2],width:m[i+3],height:m[i+4]));phaseCopies++;phaseGlyph+=len;}
  }
  if(kind=='text'){final count=textBatchesSize()~/4;if(count%5!=0)throw StateError('invalid text batches');final m=textBatchesPtr().asTypedList(count);textBatches=[for(int i=0;i<count;i+=5)[m[i],m[i+1],m[i+2],m[i+3],m[i+4]]];}
  if(phaseCopies>0)uploads!.submit();
  pathBytes+=phasePath;atlasBytes+=phaseGlyph;copyCalls+=phaseCopies;
  phaseUploads.add({'phase':phase,'path_bytes':phasePath,'atlas_bytes':phaseGlyph,'copies':phaseCopies,'staging_bytes':size(6),'native_bytes':[for(int k=0;k<8;k++)payload(k)].fold(0,(a,b)=>a+b)});
 }
 final dispatcher=ui.PlatformDispatcher.instance,clock=Stopwatch()..start(),rss=<int>[],times=<int>[],encodes=<int>[],submits=<int>[],completions=<int,int>{},presentUs=<int>[];
 final midCapture=env['CAPTURE_MID']=='1';
 int seq=0;bool wrote=false;
 final watchdog=Timer(const Duration(seconds:105),(){stderr.writeln('WATCHDOG seq=$seq completed=${complete()} callbacks=${completions.length}');exit(9);});
 void waitMid(){
  if(complete()<106||completions.length<106){Timer(const Duration(milliseconds:20),waitMid);return;}
  File('$dir/mid-$w-$h-$n.json').writeAsStringSync('mid\n');
  void waitAck(){if(File('$dir/ack-mid-$w-$h-$n').existsSync())dispatcher.scheduleFrame();else Timer(const Duration(milliseconds:20),waitAck);}
  waitAck();
 }
 void finish(){
  if(wrote||seq<total)return;if(complete()<total||completions.length!=total){Timer(const Duration(milliseconds:50),finish);return;}if(complete()!=total)throw StateError('unexpected presents');
  wrote=true;
  final data={'mode':mode,'profile':profile,'kind':kind,'w':w,'h':h,'n':n,'producer_counts':[for(int i=0;i<18;i++)count(i)],'native_cpu_copy_by_resource':[for(int i=0;i<8;i++)bytesTotal(i)],'peak_mapped_gpu_bytes':count(100),'native_buffer_allocations':count(101),'native_buffer_retirements':count(102),'native_buffer_reuses':count(103),'native_compare_by_resource':[for(int i=0;i<8;i++)compared(i)],'native_zeroed_by_resource':[for(int i=0;i<8;i++)zeroed(i)],'wrappers':wrappers,'phase_uploads':phaseUploads,'path_table_gpu_upload_bytes':pathBytes,'atlas_gpu_upload_bytes':atlasBytes,'path_format':ubo?'ubo6k':'rgba32f','path_batch_metadata_upload':bytesTotal(8),'path_batch_metadata_staging_bytes':count(104),'gpu_copy_regions':copyCalls,'atlas_initial_clear_passes':atlasClears,'atlas_pages_retired':atlasRetired,'atlas_peak_pages':atlasPeakPages,'atlas_physical_images':[for(int i=0;i<4;i++)atlasImageTrace(i)],'reader_wait_count':readerWaits,'reader_wait_us':readerWaitUs,'static_uniform_unit_index_upload':table.lengthInBytes+60,'dart_scene_cpu_copy_bytes':0,'dart_text_shaping_calls':0,'dart_path_binning_calls':0,'canvas_compositions':0,'draws':drawCalls,'submits':seq,'gpu_completed':completions.length,'consumer_completed':complete(),'swapchain_wrappers':borrowedTargets.length,'peak_rss':ProcessInfo.maxRss,'rss':rss,'frame_us':times.skip(warm).toList(),'present_us':presentUs,'encode_us':encodes.skip(warm).toList(),'submit_us':submits.skip(warm).toList(),'gpu_complete_us':[for(int f=warm;f<total;f++)completions[f]!],'same_native_buffer_binds':trace(0),'swapchain_renderpasses':trace(1),'offscreen_renderpasses':trace(2),'gpu_copy_buffer_calls':trace(3),'gpu_copy_image_calls':trace(4),'gpu_blit_calls':trace(5),'gpu_copy_buffer_image_calls':trace(6),'direct_acquires':trace(7),'direct_presents':trace(8),'gpu_readback_calls':trace(9),'gpu_update_calls':trace(10)};
  File('$dir/direct-$w-$h-$n.json').writeAsStringSync(jsonEncode(data));
  print('RESOURCE_READY $kind $profile actual=$seq binds=${trace(0)} copies=$copyCalls');watchdog.cancel();
 }
 dispatcher.onMetricsChanged=(){if(seq<total)dispatcher.scheduleFrame();};resetTrace();
 dispatcher.onDrawFrame=(){
  if(seq>=total)return;final v=dispatcher.implicitView??(dispatcher.views.isEmpty?null:dispatcher.views.first);
  if(v==null||v.physicalSize.width.round()!=w||v.physicalSize.height.round()!=h){dispatcher.scheduleFrame();return;}
  final started=clock.elapsedMicroseconds;if(retired.isNotEmpty){final done=complete();retired.removeWhere((e)=>e.$1<=done);}
  if(seq==0)revision(0,seq);else if(seq==105&&profile=='changed')revision(1,seq);else if(['continuous','sparse','scroll','zoom'].contains(profile))revision(seq,seq);else if(profile=='evict'&&seq%70==0)revision(seq~/70,seq);
  final imageHandle=acquire();if(imageHandle==0)throw StateError('acquire returned null');
  final target=borrowedTargets.putIfAbsent(imageHandle,()=>gpu.Texture.borrowSwapchain(ctx,imageHandle,nativeDevice(),vkFormat()==44?gpu.PixelFormat.b8g8r8a8UNormInt:gpu.PixelFormat.r8g8b8a8UNormInt,w,h));
  if(!target.discardBorrowedSwapchain())throw StateError('discard layout rejected');
  final cmd=ctx.createCommandBuffer(),pass=cmd.createRenderPass(gpu.RenderTarget.singleColor(gpu.ColorAttachment(texture:target,clearValue:vm.Vector4(0,0,0,1))));
  final showMarker=seq==total-1||(midCapture&&seq==105);
  if(kind=='text'){
   void drawText(int i,int res,int first,int num,int atlasKind,int page){
    final b=buffers[res];if(b==null||num<=0)throw StateError('bad text batch');final len=num*strides[i];if(first*strides[i]+len>size(res))throw StateError('text batch outside native span');
    pass.clearBindings();pass.bindPipeline(pipelines[i]);pass.setCullMode(gpu.CullMode.none);pass.setPrimitiveType(gpu.PrimitiveType.triangle);
    pass.setColorBlendEnable(i!=0);if(i!=0)pass.setColorBlendEquation(i==4?subMaskBlend:i==5?subColorBlend:normalBlend);
    pass.bindUniform(vs[i].getUniformSlot('FrameInfo'),view(uniforms,showMarker?stride:0,16));
    if(i!=0){pass.bindTexture(fs[i].getUniformSlot('glyph_atlas'),textures[atlasKey(atlasKind,page)]!,sampler:sampler);if(i!=3)pass.bindUniform(fs[i].getUniformSlot('GammaInfo'),view(gammaBuffer));}
    pass.bindVertexBuffer(view(unit),slot:0);pass.bindVertexBuffer(view(b,first*strides[i],len),slot:1);pass.bindIndexBuffer(view(index),gpu.IndexType.int16);pass.drawIndexed(6,instanceCount:num);drawCalls++;
   }
   for(final batch in textBatches){final res=batch[0],first=batch[1],num=batch[2],kind=batch[3],page=batch[4];
    if(res==7){drawText(4,res,first,num,kind,page);drawText(5,res,first,num,kind,page);}
    else{drawText(res==0?0:res==4?2:3,res,first,num,kind,page);}
   }
  }else{
  for(int i=0;i<2;i++){final k=keys[i],b=buffers[k];if(b==null)continue;
   final len=size(k);if(len%strides[i]!=0)throw StateError('bad record stride');
   pass.clearBindings();pass.bindPipeline(pipelines[i]);pass.setCullMode(gpu.CullMode.none);pass.setPrimitiveType(gpu.PrimitiveType.triangle);pass.setColorBlendEnable(i!=0);if(i!=0)pass.setColorBlendEquation(normalBlend);
   pass.bindUniform(vs[i].getUniformSlot('FrameInfo'),view(uniforms,showMarker?stride:0,16));
   if(i==1&&ubo){
    pass.bindVertexBuffer(view(unit),slot:0);pass.bindIndexBuffer(view(index),gpu.IndexType.int16);
    for(int j=0;j<batches.length~/4;j++){
     final off=j*4;pass.bindUniform(vs[i].getUniformSlot('PathOffsets'),view(pathOffsets!,j*stride,16));pass.bindUniform(fs[i].getUniformSlot('PathOffsets'),view(pathOffsets!,j*stride,16));
     pass.bindUniform(vs[i].getUniformSlot('PaintData'),view(buffers[3]!,batches[off+2],6144));pass.bindUniform(fs[i].getUniformSlot('CurveData'),view(buffers[2]!,batches[off+3],6144));
     pass.bindVertexBuffer(view(buffers[1]!,batches[off]*56,batches[off+1]*56),slot:1);pass.drawIndexed(6,instanceCount:batches[off+1]);drawCalls++;
    }
    continue;
   }
   if(i==1){pass.bindTexture(vs[i].getUniformSlot('paint_data'),textures[3]!);pass.bindTexture(fs[i].getUniformSlot('curve_data'),textures[2]!);}
   pass.bindVertexBuffer(view(unit),slot:0);pass.bindVertexBuffer(view(b,0,len),slot:1);pass.bindIndexBuffer(view(index),gpu.IndexType.int16);pass.drawIndexed(6,instanceCount:len~/strides[i]);drawCalls++;
  }

  }
  final enc=clock.elapsedMicroseconds,tick=seq;cmd.submit(completionCallback:(ok){if(!ok)throw StateError('GPU failed at $tick');completions[tick]=clock.elapsedMicroseconds-started;});
  final sub=clock.elapsedMicroseconds;if(present(imageHandle,target.borrowedSwapchainLayout())!=1)throw StateError('native present failed');
  final done=clock.elapsedMicroseconds;encodes.add(enc-started);submits.add(sub-enc);times.add(done-started);presentUs.add(done);
  if(seq%15==0||seq==total-1)rss.add(ProcessInfo.currentRss);
  seq++;if(seq<total){if(midCapture&&tick==105)Timer(const Duration(milliseconds:20),waitMid);else dispatcher.scheduleFrame();}else Timer(const Duration(milliseconds:100),finish);
 };dispatcher.scheduleFrame();
}

