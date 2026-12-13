import 'dart:async';
import 'dart:convert';
import 'dart:io';
import 'dart:ffi' as ffi;
import 'dart:math' as math;
import 'dart:typed_data';
import 'dart:ui' as ui;
import 'package:flutter_gpu/gpu.dart' as gpu;
import 'package:vector_math/vector_math.dart' as vm;

const warm=30,measured=180,total=warm+measured,poolSize=4;
final completedPresent=ffi.DynamicLibrary.process().lookupFunction<ffi.Uint64 Function(),int Function()>('cavetto_gpu_completed_present');
gpu.BufferView viewBuffer(gpu.DeviceBuffer b,[int off=0,int? len])=>gpu.BufferView(b,offsetInBytes:off,lengthInBytes:len??b.sizeInBytes);
final unitData=Float32List.fromList([0,0,1,0,1,1,0,1]);
final indexData=Uint16List.fromList([0,1,2,0,2,3]);

class GpuProbe {
 final int w,h,n;final String mode;final Uint8List raw;final Float32List values;
 late final gpu.GpuContext ctx;
 final targets=<gpu.Texture>[],reuseTargets=<gpu.Texture>[],aliases=<gpu.Texture>[];
 final images=<ui.Image>[],reuseImages=<ui.Image>[];
 final lastUsed=List<int>.filled(poolSize,0);
 int backpressure=0,lastCompleted=0,maxInFlight=0;
 int acquireSlot(){lastCompleted=completedPresent();int inFlight=0;for(final serial in lastUsed){if(serial>lastCompleted)inFlight++;}maxInFlight=math.max(maxInFlight,inFlight);for(int i=0;i<poolSize;i++){if(lastUsed[i]<=lastCompleted)return i;}backpressure++;return -1;}
 late final gpu.RenderPipeline pipeline;
 gpu.RenderPipeline? samplePipeline;
 late final gpu.Shader vertex;gpu.Shader? sampleFragment;
 late final gpu.DeviceBuffer geom;
 gpu.DeviceBuffer? unit,indices,uniformTable;
 late final ByteData frameTable;
 late final int stride;
 final completionUs=<int,int>{};
 final failures=<int>[];
 int uploadGeometry=0,uploadAnimation=0,expandBytes=0,liveUploadBytes=0,liveUploadMeasured=0,maxPool=0,maxReusePool=0,textureWraps=0,cmdCount=0,drawCount=0;
 final clock=Stopwatch()..start();
 List<double> submitTimes=[],encodeTimes=[];
 bool get batch=>mode=='gpu_batch';
 bool get live=>mode=='gpu_live';
 bool get reuse=>mode=='gpu_reuse';
 GpuProbe(this.w,this.h,this.n,this.mode,this.raw,this.values);
 gpu.DeviceBuffer upload(ByteData data,{bool animation=false}){
   final b=ctx.createDeviceBufferWithCopy(data);if(animation)uploadAnimation+=data.lengthInBytes;else uploadGeometry+=data.lengthInBytes;return b;
 }
 Future<void> initialize() async{
   ctx=gpu.gpuContext;
   final lib=await gpu.ShaderLibrary.fromAsset('assets/quad.shaderbundle');if(lib==null)throw StateError('shader bundle missing');
   vertex=lib[batch?'BatchVertex':'InstanceVertex']!;final frag=lib['ColorFragment']!;
   const unitLayout=gpu.VertexBuffer(strideInBytes:8,attributes:[gpu.VertexAttribute(name:'unit_pos',format:gpu.VertexFormat.float32x2)]);
   const instanceLayout=gpu.VertexBuffer(strideInBytes:32,stepMode:gpu.VertexStepMode.instance,attributes:[gpu.VertexAttribute(name:'instance_rect',format:gpu.VertexFormat.float32x4),gpu.VertexAttribute(name:'instance_color',format:gpu.VertexFormat.float32x4,offsetInBytes:16)]);
   const batchLayout=gpu.VertexBuffer(strideInBytes:24,attributes:[gpu.VertexAttribute(name:'position',format:gpu.VertexFormat.float32x2),gpu.VertexAttribute(name:'color',format:gpu.VertexFormat.float32x4,offsetInBytes:8)]);
   pipeline=ctx.createRenderPipeline(vertex,frag,vertexLayout:gpu.VertexLayout(buffers:batch?[batchLayout]:[unitLayout,instanceLayout]));
   if(batch){
     final expanded=Float32List(n*6*6);int k=0;for(int i=0;i<n;i++){final j=i*8;for(final index in indexData){expanded[k++]=values[j]+unitData[index*2]*values[j+2];expanded[k++]=values[j+1]+unitData[index*2+1]*values[j+3];for(int c=0;c<4;c++)expanded[k++]=values[j+4+c];}}
     expandBytes=expanded.lengthInBytes;geom=upload(ByteData.sublistView(expanded));
   }else{
     // Directly upload the GPUI-exported packed instance record without expanding or re-packing it.
     geom=upload(ByteData.sublistView(raw));unit=upload(ByteData.sublistView(unitData));indices=upload(ByteData.sublistView(indexData));
   }
   final alignment=math.max(1,ctx.minimumUniformByteAlignment);
   stride=((16+alignment-1)~/alignment)*alignment;
   frameTable=ByteData(stride*total);
   for(int tick=0;tick<total;tick++){int off=tick*stride;frameTable.setFloat32(off,w.toDouble(),Endian.host);frameTable.setFloat32(off+4,h.toDouble(),Endian.host);frameTable.setFloat32(off+8,(tick%9-4).toDouble(),Endian.host);frameTable.setFloat32(off+12,(tick%7-3).toDouble(),Endian.host);}
   if(!live)uniformTable=upload(frameTable,animation:true);
   for(int i=0;i<poolSize;i++){final t=ctx.createTexture(gpu.StorageMode.devicePrivate,w,h,format:gpu.PixelFormat.r8g8b8a8UNormInt);targets.add(t);images.add(t.asImage());if(reuse){final rt=ctx.createTexture(gpu.StorageMode.devicePrivate,w,h,format:gpu.PixelFormat.r8g8b8a8UNormInt);reuseTargets.add(rt);reuseImages.add(rt.asImage());aliases.add(gpu.Texture.fromImage(ctx,images.last));textureWraps++;}}
   maxPool=targets.length;maxReusePool=reuseTargets.length;
   if(reuse){sampleFragment=lib['SampleFragment']!;samplePipeline=ctx.createRenderPipeline(lib['SampleVertex']!,sampleFragment!,vertexLayout:const gpu.VertexLayout(buffers:[unitLayout]));}
   print('GPU_INIT mode=$mode n=$n vertexBuffer=${geom.sizeInBytes} alignment=$alignment geometryUpload=$uploadGeometry animationUpload=$uploadAnimation');
 }
 ui.Image frame(int tick,int slot){
   final start=clock.elapsedMicroseconds;
   if(lastUsed[slot]>lastCompleted)throw StateError('unsafe texture overwrite');
   lastUsed[slot]=tick+1;
   final cmd=ctx.createCommandBuffer();
   final pass=cmd.createRenderPass(gpu.RenderTarget.singleColor(gpu.ColorAttachment(texture:targets[slot],clearValue:vm.Vector4(0,0,0,1))));
   pass.bindPipeline(pipeline);pass.setCullMode(gpu.CullMode.none);pass.setPrimitiveType(gpu.PrimitiveType.triangle);
   if(live){final src=frameTable.buffer.asByteData(tick*stride,16);final ub=ctx.createDeviceBufferWithCopy(src);liveUploadBytes+=16;if(tick>=warm)liveUploadMeasured+=16;pass.bindUniform(vertex.getUniformSlot('FrameInfo'),viewBuffer(ub));}
   else{pass.bindUniform(vertex.getUniformSlot('FrameInfo'),viewBuffer(uniformTable!,tick*stride,16));}
   if(batch){pass.bindVertexBuffer(viewBuffer(geom));pass.draw(n*6);}
   else{pass.bindVertexBuffer(viewBuffer(unit!),slot:0);pass.bindVertexBuffer(viewBuffer(geom),slot:1);pass.bindIndexBuffer(viewBuffer(indices!),gpu.IndexType.int16);pass.drawIndexed(6,instanceCount:n);}
   drawCount++;
   final beforeSubmit=clock.elapsedMicroseconds;
   cmd.submit(completionCallback:(ok){if(!ok)failures.add(tick);if(!reuse)completionUs[tick]=clock.elapsedMicroseconds-start;});
   cmdCount++;
   var image=images[slot];
   if(reuse){
      // The source texture is a wrapper over the same Impeller image storage; no byte readback.
      final source=aliases[slot];final c2=ctx.createCommandBuffer();
      final p2=c2.createRenderPass(gpu.RenderTarget.singleColor(gpu.ColorAttachment(texture:reuseTargets[slot],clearValue:vm.Vector4(0,0,0,1))));
      p2.bindPipeline(samplePipeline!);p2.setCullMode(gpu.CullMode.none);p2.setPrimitiveType(gpu.PrimitiveType.triangle);p2.bindVertexBuffer(viewBuffer(unit!));p2.bindIndexBuffer(viewBuffer(indices!),gpu.IndexType.int16);p2.bindTexture(sampleFragment!.getUniformSlot('source_texture'),source);p2.drawIndexed(6);drawCount++;
      c2.submit(completionCallback:(ok){if(!ok)failures.add(tick);completionUs[tick]=clock.elapsedMicroseconds-start;});cmdCount++;
      image=reuseImages[slot];
   }
   encodeTimes.add((beforeSubmit-start)/1000);submitTimes.add((clock.elapsedMicroseconds-beforeSubmit)/1000);
   return image;
 }
}
Future<void> main()async {
 final env=Platform.environment,w=int.parse(Platform.environment['DIRECT_WIDTH']!),h=int.parse(Platform.environment['DIRECT_HEIGHT']!),n=int.parse(Platform.environment['DIRECT_COUNT']!);
 final dir=env['DIRECT_OUT']!,mode=env['DRAW_MODE']!;
 final raw=File('${env['FIXTURE_DIR']}/quads-$w-$h-$n.bin').readAsBytesSync();
 if(raw.length!=n*32)throw StateError('fixture byte count mismatch');
 final vals=Float32List.sublistView(raw);
 final rects=List<ui.Rect>.generate(mode.startsWith('gpu_')?0:n,(i){final j=i*8;return ui.Rect.fromLTWH(vals[j],vals[j+1],vals[j+2],vals[j+3]);});
 final colors=List<ui.Color>.generate(mode.startsWith('gpu_')?0:n,(i){int j=i*8;return ui.Color.fromARGB((vals[j+7]*255).round(),(vals[j+4]*255).round(),(vals[j+5]*255).round(),(vals[j+6]*255).round());});
 final colorPaint=colors.map((c)=>ui.Paint()..color=c..isAntiAlias=false).toList();
 final marker=ui.Paint()..isAntiAlias=false, bg=ui.Paint()..color=const ui.Color(0xff000000),imagePaint=ui.Paint()..filterQuality=ui.FilterQuality.none..isAntiAlias=false;
 ui.Picture? retained;
 if(mode=='retained'){final r=ui.PictureRecorder();final c=ui.Canvas(r);for(int i=0;i<n;i++)c.drawRect(rects[i],colorPaint[i]);retained=r.endRecording();}
 final GpuProbe? gp=mode.startsWith('gpu_')?GpuProbe(w,h,n,mode,raw,vals):null;
 if(gp!=null){await gp.initialize();}
 final timing=<ui.FrameTiming>[],rss=<int>[],record=<int>[],submit=<int>[];
 final dispatcher=ui.PlatformDispatcher.instance;
 int seq=0;bool wrote=false;
 final watchdog=Timer(const Duration(seconds:110),(){stderr.writeln('WATCHDOG seq=$seq timings=${timing.length} completions=${gp?.completionUs.length}');exit(9);});
 void finish(){
  if(wrote||seq<total||timing.length<total)return;
  if(gp!=null){gp.lastCompleted=completedPresent();if(gp.failures.isNotEmpty){stderr.writeln('GPU completion gate failed failed=${gp.failures}');exit(8);}if(gp.completionUs.length!=total||gp.lastCompleted<total){Timer(const Duration(milliseconds:50),finish);return;}}
  wrote=true;
  final t=timing.skip(timing.length-measured).toList();
  final data={
    'width':w,'height':h,'primitives':n,'variant':mode,'submitted':seq,'reported':timing.length,'geometry_builds':1,'fixture_bytes':raw.length,'widget_layout_passes':0,
    'explicit_frame_readback_bytes':0,'explicit_frame_copy_bytes':0,'rss_start':rss.first,'rss_end':rss.last,'peak_rss':ProcessInfo.maxRss,
    'geometry_upload_bytes':gp?.uploadGeometry??0,'precomputed_animation_upload_bytes':gp?.uploadAnimation??0,'cpu_expanded_geometry_bytes':gp?.expandBytes??0,'live_uniform_upload_bytes_total':gp?.liveUploadBytes??0,'live_uniform_upload_bytes_measured':gp?.liveUploadMeasured??0,'gpu_draw_calls_total':gp?.drawCount??0,'gpu_command_buffers_total':gp?.cmdCount??0,'gpu_backing_textures_max':gp?.maxPool??0,'gpu_reuse_backing_textures_max':gp?.maxReusePool??0,'gpu_texture_aliases':gp?.textureWraps??0,'gpu_texture_budget_bytes':gp==null?0:4*w*h*(gp.maxPool+gp.maxReusePool),'gpu_backpressure_callbacks':gp?.backpressure??0,'gpu_consumer_completed_serial':gp?.lastCompleted??0,'gpu_max_inflight':gp?.maxInFlight??0,
    'canvas_geometry_draw_calls_total':mode=='canvas'?n*total:mode=='retained'?n:0,
    'gpu_encode_ms':gp?.encodeTimes.skip(warm).toList()??[],'gpu_submit_ms':gp?.submitTimes.skip(warm).toList()??[],'gpu_complete_us':gp==null?[]:[for(int f=warm;f<total;f++)gp.completionUs[f]!],
    'record_us':record.skip(warm).toList(),'submit_us':submit.skip(warm).toList(),'rss_samples':rss,
    'timings':t.map((x)=>{'frame':x.frameNumber,'vsync_us':x.timestampInMicroseconds(ui.FramePhase.vsyncStart),'build_us':x.buildDuration.inMicroseconds,'raster_us':x.rasterDuration.inMicroseconds,'finish_us':x.timestampInMicroseconds(ui.FramePhase.rasterFinish),'total_us':x.totalSpan.inMicroseconds}).toList()
  };
  File('$dir/direct-$w-$h-$n.json').writeAsStringSync(jsonEncode(data));print('A_READY $mode $w $h $n seq=$seq reported=${timing.length} gpuCompleted=${gp?.completionUs.length}');watchdog.cancel();
 }
 dispatcher.onReportTimings=(batch){timing.addAll(batch);if(seq==total&&timing.length>=total){Timer(const Duration(milliseconds:500),finish);}};
 dispatcher.onMetricsChanged=(){if(seq<total)dispatcher.scheduleFrame();};
 dispatcher.onDrawFrame=(){
  if(seq>=total)return;
  final v=dispatcher.implicitView??(dispatcher.views.isEmpty?null:dispatcher.views.first);
  if(v==null||v.physicalSize.isEmpty||v.physicalSize.width.round()!=w||v.physicalSize.height.round()!=h){dispatcher.scheduleFrame();return;}
  final slot=gp?.acquireSlot()??0;if(slot<0){dispatcher.scheduleFrame();return;}
  final sw=Stopwatch()..start();
  ui.Image? image;
  if(gp!=null)image=gp.frame(seq,slot);
  final r=ui.PictureRecorder(),c=ui.Canvas(r);
  c.drawRect(ui.Rect.fromLTWH(0,0,w.toDouble(),h.toDouble()),bg);
  if(image!=null){c.drawImage(image,ui.Offset.zero,imagePaint);}
  else{
    final dx=(seq%9-4).toDouble(),dy=(seq%7-3).toDouble();c.save();c.translate(dx,dy);
    if(retained!=null)c.drawPicture(retained);else for(int i=0;i<n;i++)c.drawRect(rects[i],colorPaint[i]);
    c.restore();
  }
  marker.color=seq==total-1?const ui.Color(0xff12d34f):const ui.Color(0xffff00ff);
  c.drawRect(const ui.Rect.fromLTWH(0,0,4,4),marker);
  final picture=r.endRecording(),builder=ui.SceneBuilder()..addPicture(ui.Offset.zero,picture,willChangeHint:true);
  final scene=builder.build();record.add(sw.elapsedMicroseconds);sw.reset();v.render(scene);submit.add(sw.elapsedMicroseconds);scene.dispose();picture.dispose();
  if(seq%15==0||seq==total-1)rss.add(ProcessInfo.currentRss);
  seq++;
  if(seq<total)dispatcher.scheduleFrame();else Timer(const Duration(seconds:3),finish);
 };
 dispatcher.scheduleFrame();
}