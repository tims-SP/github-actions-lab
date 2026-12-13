import 'dart:io';
import 'dart:typed_data';
import 'dart:ui' as ui;
import 'package:flutter_test/flutter_test.dart';

final names=['glyph64','glyph256','glyph1024','path8','path32','transform1024','layout64','layout256','layout1024'];
double ms(Stopwatch s)=>s.elapsedMicroseconds/1000.0;
Future<ui.Image> loadImage(String dir,String name,int w,int h,IOSink log) async{
 final src=File('$dir/$name.a8').readAsBytesSync();expect(src.length,w*h);
 final timer=Stopwatch()..start();final data=Uint8List(src.length*4);
 for(int i=0;i<src.length;i++){final a=src[i];data[i*4]=a;data[i*4+1]=a;data[i*4+2]=a;data[i*4+3]=a;}
 final expansionMs=ms(timer);timer.reset();final buffer=await ui.ImmutableBuffer.fromUint8List(data);final descriptor=ui.ImageDescriptor.raw(buffer,width:w,height:h,pixelFormat:ui.PixelFormat.rgba8888);
 final codec=await descriptor.instantiateCodec();final img=(await codec.getNextFrame()).image;
 log.writeln([name,src.length,data.length,1,data.length,expansionMs,ms(timer)].join(','));
 codec.dispose();descriptor.dispose();buffer.dispose();return img;
}
void main(){
 test('Shared GPUI pressure workload actual dart:ui rasterization',()async{
  final dir=Platform.environment['GPUI_FIXTURE']!;final dims=File('$dir/glyph-size.txt').readAsStringSync().trim().split(RegExp(r'\s+')).map(int.parse).toList();
  final resourceLog=File('$dir/flutter-resources.csv').openWrite();resourceLog.writeln('resource,source_bytes,expanded_bytes,immutable_buffer_import_calls,documented_import_copy_bytes,expand_ms,import_ms');
  final glyph=await loadImage(dir,'glyph',dims[0],dims[1],resourceLog),path=await loadImage(dir,'path',48,48,resourceLog);await resourceLog.close();
  final bytes=File('$dir/frames.bin').readAsBytesSync();final d=ByteData.sublistView(bytes);var offset=0;
  int u(){final v=d.getUint32(offset,Endian.little);offset+=4;return v;}int i(){final v=d.getInt32(offset,Endian.little);offset+=4;return v;}
  final W=u(),H=u(),warm=u(),frames=u(),cases=u();expect(cases,names.length);
  final csv=File('$dir/flutter.csv').openWrite();csv.writeln('case,frame,prepare_ms,record_ms,raster_complete_ms,readback_ms,draw_calls,asset_imports,command_input_bytes');
  final black=ui.Paint()..color=const ui.Color(0xFF000000);final paint=ui.Paint()..filterQuality=ui.FilterQuality.none;
  for(int k=0;k<cases;k++){final id=u(),n=u(),mode=u();expect(id,k);final image=mode==1?path:glyph;
    final rects=Float32List(n*4);for(int j=0;j<n;j++){rects[j*4+2]=image.width.toDouble();rects[j*4+3]=image.height.toDouble();}
    final transforms=Float32List(n*4);for(int j=0;j<n;j++)transforms[j*4]=1;
    for(int frame=0;frame<warm+frames;frame++){
      final p=Stopwatch()..start();for(int j=0;j<n;j++){transforms[j*4+2]=i().toDouble();transforms[j*4+3]=i().toDouble();}final pm=ms(p);
      p.reset();final rec=ui.PictureRecorder(),canvas=ui.Canvas(rec);canvas.drawRect(ui.Rect.fromLTWH(0,0,W.toDouble(),H.toDouble()),black);
      canvas.drawRawAtlas(image,transforms,rects,null,null,null,paint);final picture=rec.endRecording();final record=ms(p);
      p.reset();final output=await picture.toImage(W,H);final raster=ms(p);double readback=0;
      if(frame==warm+frames-1){p.reset();final pixels=(await output.toByteData(format:ui.ImageByteFormat.rawRgba))!.buffer.asUint8List();readback=ms(p);File(dir+'/flutter-'+names[id]+'.rgba').writeAsBytesSync(pixels);}
      if(frame>=warm)csv.writeln([names[id],frame,pm,record,raster,readback,1,0,n*32].join(','));
      picture.dispose();output.dispose();
    }
    print('FLUTTER '+names[id]+' n=$n frames=$frames');
  }
  await csv.close();glyph.dispose();path.dispose();expect(offset,bytes.length);
 },timeout:const Timeout(Duration(minutes:10)));
}
