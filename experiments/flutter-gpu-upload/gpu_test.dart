import 'dart:async';
import 'dart:io';
import 'dart:typed_data';
import 'dart:ui' as ui;
import 'package:flutter_test/flutter_test.dart';
import 'package:flutter_gpu/gpu.dart' as gpu;

void main(){
 test('Flutter GPU actual subregion upload and retained texture render',()async{
  final dir=Platform.environment['GPUI_FIXTURE']!;
  final size=File('$dir/size.txt').readAsStringSync().trim().split(RegExp(r'\s+')).map(int.parse).toList();
  final w=size[0],h=size[1],src=File('$dir/mask.a8').readAsBytesSync();
  expect(src.length,w*h);
  final context=gpu.gpuContext;
  Future<void> upload(gpu.Texture texture,Uint8List bytes) async{
    final buffer=context.createDeviceBufferWithCopy(ByteData.sublistView(bytes));
    final cmd=context.createCommandBuffer();
    cmd.copyBufferToTexture(gpu.BufferView(buffer,offsetInBytes:0,lengthInBytes:bytes.length),gpu.TextureRegion(texture,x:12,y:16,width:w,height:h));
    final complete=Completer<bool>();cmd.submit(completionCallback:complete.complete);
    expect(await complete.future.timeout(const Duration(seconds:30)),true);
  }
  final r8=context.createTexture(gpu.StorageMode.devicePrivate,1024,1024,format:gpu.PixelFormat.r8UNormInt,enableRenderTargetUsage:false);
  final clock=Stopwatch()..start();await upload(r8,src);final r8UploadUs=clock.elapsedMicroseconds;
  print('R8_REGION_UPLOAD_SUCCESS bytes='+src.length.toString()+' us='+r8UploadUs.toString());
  final rgba=Uint8List(src.length*4);for(int i=0;i<src.length;i++){for(int c=0;c<4;c++)rgba[i*4+c]=src[i];}
  final texture=context.createTexture(gpu.StorageMode.devicePrivate,1024,1024,format:gpu.PixelFormat.r8g8b8a8UNormInt,enableRenderTargetUsage:false);
  clock.reset();await upload(texture,rgba);final rgbaUploadUs=clock.elapsedMicroseconds;
  final atlas=texture.asImage();
  final times=<int>[];
  int maxError=0;
  for(int frame=0;frame<72;frame++){
    clock.reset();final recorder=ui.PictureRecorder(),canvas=ui.Canvas(recorder);
    final p=ui.Paint()..filterQuality=ui.FilterQuality.none;
    canvas.drawImageRect(atlas,ui.Rect.fromLTWH(12,16,w.toDouble(),h.toDouble()),ui.Rect.fromLTWH(4,4,w.toDouble(),h.toDouble()),p);
    final pic=recorder.endRecording();final rendered=await pic.toImage(128,64);
    if(frame>=12)times.add(clock.elapsedMicroseconds);
    if(frame==71){final data=(await rendered.toByteData(format:ui.ImageByteFormat.rawRgba))!.buffer.asUint8List();
      for(int y=0;y<h;y++){for(int x=0;x<w;x++){final d=(data[((4+y)*128+4+x)*4+3]-src[y*w+x]).abs();if(d>maxError)maxError=d;}}
      File('$dir/flutter-gpu.rgba').writeAsBytesSync(data);
    }
    rendered.dispose();pic.dispose();
  }
  times.sort();expect(maxError,lessThanOrEqualTo(3));
  final report=['r8_upload_bytes',src.length,'r8_upload_us',r8UploadUs,'rgba_upload_bytes',rgba.length,'rgba_upload_us',rgbaUploadUs,'warm_upload_calls',0,'max_alpha_error',maxError,'p50_draw_us',times[30],'p95_draw_us',times[56]].join(',');
  print('FLUTTER_GPU '+report);File('$dir/flutter-gpu-result.csv').writeAsStringSync(report);
  atlas.dispose();
 },timeout:const Timeout(Duration(minutes:3)));
}
