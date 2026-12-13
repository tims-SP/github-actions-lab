import 'dart:async';
import 'dart:io';
import 'dart:math' as math;
import 'dart:typed_data';
import 'dart:convert';
import 'dart:ui' as ui;
import 'package:flutter_test/flutter_test.dart';
import 'package:flutter_gpu/gpu.dart' as gpu;

double ms(Stopwatch s)=>s.elapsedMicroseconds/1000.0;
Future<int> update(gpu.Texture texture,Float32List floats,int width) async{
 final data=ByteData.sublistView(floats);
 final ctx=gpu.gpuContext;final b=ctx.createDeviceBufferWithCopy(data);
 final cmd=ctx.createCommandBuffer();final rows=floats.length~/width;final tail=floats.length%width;
 if(rows>0)cmd.copyBufferToTexture(gpu.BufferView(b,offsetInBytes:0,lengthInBytes:rows*width*4),gpu.TextureRegion(texture,width:width,height:rows));
 if(tail>0)cmd.copyBufferToTexture(gpu.BufferView(b,offsetInBytes:rows*width*4,lengthInBytes:tail*4),gpu.TextureRegion(texture,y:rows,width:tail,height:1));
 final done=Completer<bool>();cmd.submit(completionCallback:done.complete);if(!await done.future.timeout(const Duration(seconds:30)))throw StateError('curve upload failed');
 return data.lengthInBytes;
}
void main(){test('Direct GPUI dynamic PathTile GPU shader — no vector reconstruction',()async{
 final dir=Platform.environment['GPUI_FIXTURE']!;
 final frames=File('$dir/path-frames.jsonl').readAsLinesSync().map((s)=>jsonDecode(s) as Map<String,dynamic>).toList();
 final reference=File('$dir/native-masks.a8').readAsBytesSync();const W=128,H=128,N=W*H,width=1024;
 expect(reference.length,frames.length*N);
 final maxFloats=frames.map((v)=>(v['curves'] as List).length*9).reduce(math.max);final height=(maxFloats+width-1)~/width;
 final ctx=gpu.gpuContext;
 final dataTexture=ctx.createTexture(gpu.StorageMode.devicePrivate,width,height,format:gpu.PixelFormat.r32Float,enableRenderTargetUsage:false);
 final atlas=dataTexture.asImage();
 final program=await ui.FragmentProgram.fromAsset('shaders/path.frag');
 final csv=File('$dir/flutter-path.csv').openWrite();csv.writeln('case,frame,prepare_input_ms,upload_ms,record_ms,raster_ms,readback_ms,upload_bytes,tiles,max_error,mae,iou');
 final black=ui.Paint()..color=const ui.Color(0xFF000000);
 final results=<String,Map<String,dynamic>>{};var index=0;
 for(final frame in frames){
  final name=frame['case'] as String;final curves=frame['curves'] as List,tiles=frame['tiles'] as List,clip=(frame['clip'] as List).map((v)=>(v as num).toDouble()).toList();
  final clock=Stopwatch()..start();final floats=Float32List(curves.length*9);int k=0;for(final c in curves){for(final v in c){floats[k++]=(v as num).toDouble();}}
  final prep=ms(clock);clock.reset();final bytes=await update(dataTexture,floats,width);final uploadMs=ms(clock);
  clock.reset();final recorder=ui.PictureRecorder(),canvas=ui.Canvas(recorder);canvas.drawRect(const ui.Rect.fromLTWH(0,0,128,128),black);
  final shaders=<ui.FragmentShader>[];
  for(final record in tiles){
   // GPUI represents interior tiles with zero curves and infinite curve bounds.
   // serde_json serializes non-finite bounds as null; these are full-fill tiles,
   // not missing input. Match the native solid-white fast path before casting.
   final raw=record as List;
   final left=math.max(clip[0],(raw[3] as num).toDouble()),top=math.max(clip[1],(raw[4] as num).toDouble()),right=math.min(clip[2],(raw[5] as num).toDouble()),bottom=math.min(clip[3],(raw[6] as num).toDouble());if(left>=right||top>=bottom)continue;
   // GPUI rasterizes tile quads by pixel-center coverage, with no second edge AA.
   // The shader itself provides antialiasing of the actual curve.
   final pixelRect=ui.Rect.fromLTRB((left-.5).ceilToDouble(),(top-.5).ceilToDouble(),(right-.5).ceilToDouble(),(bottom-.5).ceilToDouble());
   if(pixelRect.isEmpty)continue;
   if(raw[1]==0 && raw.sublist(9,13).every((v)=>v==null)){
    canvas.drawRect(pixelRect,ui.Paint()..isAntiAlias=false..color=const ui.Color(0xFFFFFFFF));continue;
   }
   final t=raw.map((v)=>(v as num).toDouble()).toList();
   final s=program.fragmentShader();
   final v=[width.toDouble(),height.toDouble(),t[7],t[8],t[9],t[10],t[11],t[12],t[0],t[1],t[2],frame['even']==true?1.0:0.0];
   for(int j=0;j<v.length;j++)s.setFloat(j,v[j]);s.setImageSampler(0,atlas);shaders.add(s);
   canvas.drawRect(pixelRect,ui.Paint()..isAntiAlias=false..shader=s);
  }
  final picture=recorder.endRecording();final recordMs=ms(clock);clock.reset();final result=await picture.toImage(W,H);final rasterMs=ms(clock);clock.reset();
  final pixels=(await result.toByteData(format:ui.ImageByteFormat.rawRgba))!.buffer.asUint8List();final rb=ms(clock);var mae=0,union=0,inter=0,maxError=0;
  for(int j=0;j<N;j++){final x=reference[index*N+j],y=pixels[j*4];final d=(x-y).abs();mae+=d;maxError=math.max(d,maxError);if(x>8||y>8)union++;if(x>8&&y>8)inter++;}
  final iou=inter/math.max(1,union),mean=mae/N;
  if(frame['measured']==true)csv.writeln([name,frame['frame'],prep,uploadMs,recordMs,rasterMs,rb,bytes,tiles.length,maxError,mean,iou].join(','));
  final prev=results[name]??{'worst_iou':1.0,'worst_mae':0.0,'max_error':0};
  prev['worst_iou']=math.min(prev['worst_iou'],iou);prev['worst_mae']=math.max(prev['worst_mae'],mean);prev['max_error']=math.max(prev['max_error'],maxError);results[name]=prev;
  if(index==0||frame['frame']==47){print('FLUTTER_PATH '+[name,frame['frame'],iou,mean,bytes,tiles.length].join(','));File(dir+'/flutter-path-'+name+'.rgba').writeAsBytesSync(pixels);}
  index++;result.dispose();picture.dispose();for(final s in shaders)s.dispose();
 }
 await csv.close();atlas.dispose();File('$dir/flutter-path-results.json').writeAsStringSync(jsonEncode(results));print('FLUTTER_PATH_RESULT '+jsonEncode(results));
 for(final r in results.values){expect(r['worst_iou'],greaterThanOrEqualTo(.97));expect(r['worst_mae'],lessThanOrEqualTo(2.5));}
},timeout:const Timeout(Duration(minutes:10)));}
