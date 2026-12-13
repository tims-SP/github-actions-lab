import 'dart:async';
import 'dart:io';
import 'dart:typed_data';
import 'dart:convert';
import 'dart:ui' as ui;
import 'package:flutter_test/flutter_test.dart';
import 'package:flutter_gpu/gpu.dart' as gpu;
final names=['glyph64','glyph256','glyph1024','path8','path32','transform1024','layout64','layout256','layout1024'];
Future<void> upload(gpu.Texture texture,int x,int y,int w,int h,Uint8List bytes) async{
 final ctx=gpu.gpuContext;
 final b=ctx.createDeviceBufferWithCopy(ByteData.sublistView(bytes));
 final cmd=ctx.createCommandBuffer();
 cmd.copyBufferToTexture(gpu.BufferView(b,offsetInBytes:0,lengthInBytes:bytes.length),gpu.TextureRegion(texture,x:x,y:y,width:w,height:h));
 final done=Completer<bool>();cmd.submit(completionCallback:done.complete);
 if(!await done.future.timeout(const Duration(seconds:30)))throw StateError('GPU submission failed');
}
Uint8List rgba(Uint8List a){final b=Uint8List(a.length*4);for(int i=0;i<a.length;i++)for(int k=0;k<4;k++)b[i*4+k]=a[i];return b;}
double quant(List<double> times,double q){final s=List<double>.from(times)..sort();return s[(q*s.length).ceil()-1];}
ui.Paint paintFor(String profile){
 final p=ui.Paint()..filterQuality=ui.FilterQuality.none;
 if(profile=='r8')p.colorFilter=const ui.ColorFilter.matrix([0,0,0,0,255,0,0,0,0,255,0,0,0,0,255,1,0,0,0,0]);
 if(profile=='a8')p.colorFilter=const ui.ColorFilter.mode(ui.Color(0xFFFFFFFF),ui.BlendMode.srcIn);
 return p;
}
Future<Map<String,dynamic>> runProfile(String dir,String profile,Uint8List glyph,Uint8List path,int gw,int gh)async{
 final format=profile=='r8'?gpu.PixelFormat.r8UNormInt:profile=='a8'?gpu.PixelFormat.a8UNormInt:gpu.PixelFormat.r8g8b8a8UNormInt;
 final ctx=gpu.gpuContext;
 final texture=ctx.createTexture(gpu.StorageMode.devicePrivate,1024,1024,format:format,enableRenderTargetUsage:false);
 final gbytes=profile=='rgba'?rgba(glyph):glyph,pbytes=profile=='rgba'?rgba(path):path;
 final clock=Stopwatch()..start();await upload(texture,8,8,gw,gh,gbytes);await upload(texture,64,8,48,48,pbytes);
 final importMs=clock.elapsedMicroseconds/1000;
 final atlas=texture.asImage();final p=paintFor(profile);
 // Check direct single-channel sampling before timing a full workload.
 final rec=ui.PictureRecorder(),canvas=ui.Canvas(rec);
 canvas.drawRawAtlas(atlas,Float32List.fromList([1,0,4,4]),Float32List.fromList([8,8,8+gw.toDouble(),8+gh.toDouble()]),null,null,null,p);
 final pic=rec.endRecording(),out=await pic.toImage(128,64);
 final bytes=(await out.toByteData(format:ui.ImageByteFormat.rawRgba))!.buffer.asUint8List();
 int probeError=0;for(int y=0;y<gh;y++)for(int x=0;x<gw;x++){final err=(bytes[((y+4)*128+x+4)*4+3]-glyph[y*gw+x]).abs();if(err>probeError)probeError=err;}
 out.dispose();pic.dispose();
 print('PROBE '+[profile,probeError,gbytes.length+pbytes.length].join(','));
 if(probeError>3){atlas.dispose();return {'profile':profile,'status':'pixel_mismatch','max_alpha_error':probeError,'upload_bytes':gbytes.length+pbytes.length};}
 final data=File('$dir/frames.bin').readAsBytesSync(),d=ByteData.sublistView(data);var offset=0;
 int u(){final v=d.getUint32(offset,Endian.little);offset+=4;return v;}int i(){final v=d.getInt32(offset,Endian.little);offset+=4;return v;}
 final W=u(),H=u(),warm=u(),frames=u(),cases=u();
 final stage=File(dir+'/gpu-'+profile+'.csv').openWrite();stage.writeln('case,frame,record_ms,raster_ms,command_input_bytes,resource_upload_bytes');
 final summaries=<String,dynamic>{};final black=ui.Paint()..color=const ui.Color(0xFF000000);
 for(int k=0;k<cases;k++){
  final id=u(),n=u(),mode=u();final isPath=mode==1;final sw=isPath?48:gw,sh=isPath?48:gh;final sx=isPath?64:8,sy=8;final pixels=isPath?path:glyph;
  final rects=Float32List(n*4),transforms=Float32List(n*4);
  for(int j=0;j<n;j++){rects[j*4]=sx.toDouble();rects[j*4+1]=sy.toDouble();rects[j*4+2]=(sx+sw).toDouble();rects[j*4+3]=(sy+sh).toDouble();transforms[j*4]=1;}
  final times=<double>[];int errMax=0,nonzero=0;
  for(int frame=0;frame<warm+frames;frame++){
   clock.reset();for(int j=0;j<n;j++){transforms[j*4+2]=i().toDouble();transforms[j*4+3]=i().toDouble();}
   final rec=ui.PictureRecorder(),c=ui.Canvas(rec);
   c.drawRect(ui.Rect.fromLTWH(0,0,W.toDouble(),H.toDouble()),black);c.drawRawAtlas(atlas,transforms,rects,null,null,null,p);
   final picture=rec.endRecording();final record=clock.elapsedMicroseconds/1000;clock.reset();
   final result=await picture.toImage(W,H);final raster=clock.elapsedMicroseconds/1000;
   if(frame>=warm){times.add(record+raster);stage.writeln([names[id],frame,record,raster,n*32,0].join(','));}
   if(frame==warm+frames-1){
    final b=(await result.toByteData(format:ui.ImageByteFormat.rawRgba))!.buffer.asUint8List();
    final expected=Uint8List(W*H);
    for(int j=0;j<n;j++){final px=transforms[j*4+2].round(),py=transforms[j*4+3].round();for(int y=0;y<sh;y++)for(int x=0;x<sw;x++){final X=px+x,Y=py+y;if(X>=0&&Y>=0&&X<W&&Y<H){final a=pixels[y*sw+x];final at=Y*W+X;expected[at]=a>expected[at]?a:expected[at];}}}
    for(int q=0;q<expected.length;q++){final e=(b[q*4]-expected[q]).abs();if(e>errMax)errMax=e;if(expected[q]>0)nonzero++;}
    File(dir+'/gpu-'+profile+'-'+names[id]+'.rgba').writeAsBytesSync(b);
   }
   result.dispose();picture.dispose();
  }
  if(errMax>3||nonzero==0)throw StateError('Scene pixel mismatch '+[profile,names[id],errMax,nonzero].join(','));
  summaries[names[id]]={'p50':quant(times,.5),'p95':quant(times,.95),'p99':quant(times,.99),'max_error':errMax};
  print('PROFILE '+[profile,names[id],jsonEncode(summaries[names[id]])].join(' '));
 }
 await stage.close();atlas.dispose();expect(offset,data.length);
 return {'profile':profile,'status':'pass','cold_staging_bytes':gbytes.length+pbytes.length,'cold_upload_bytes':gbytes.length+pbytes.length,'cold_upload_calls':2,'resource_upload_ms':importMs,'warm_upload_bytes':0,'probe_error':probeError,'cases':summaries};
}
void main(){test('Actual GPUI R8/A8 and RGBA GPU pressure replay',()async{
 final dir=Platform.environment['GPUI_FIXTURE']!;
 final dims=File('$dir/glyph-size.txt').readAsStringSync().trim().split(RegExp(r'\s+')).map(int.parse).toList();
 final glyph=File('$dir/glyph.a8').readAsBytesSync(),path=File('$dir/path.a8').readAsBytesSync();
 final results=<Map<String,dynamic>>[];
 for(final profile in ['rgba','r8','a8']){
  try{final r=await runProfile(dir,profile,glyph,path,dims[0],dims[1]);results.add(r);print('PROFILE_RESULT '+jsonEncode(r));}
  catch(e,st){final r={'profile':profile,'status':'failed','reason':e.toString()};results.add(r);print('PROFILE_RESULT '+jsonEncode(r));print(st);}
 }
 File('$dir/gpu-profile-results.json').writeAsStringSync(jsonEncode(results));expect(results.first['status'],'pass');
},timeout:const Timeout(Duration(minutes:12)));}
