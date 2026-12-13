import 'dart:ui' as ui;
import 'dart:io';
import 'dart:ffi' as ffi;
import 'package:flutter_test/flutter_test.dart';
const _palette=[0xffff0000,0xff00ff00,0xff0000ff,0xffffff00,0xffff00ff,0xff00ffff];
void main(){TestWidgetsFlutterBinding.ensureInitialized();test('R5 actual X11 display sink',() async {
final l=ffi.DynamicLibrary.open(Platform.environment['R5_BRIDGE']!);
final begin=l.lookupFunction<ffi.Int32 Function(ffi.Int32,ffi.Int32,ffi.Int32,ffi.Int32,ffi.Int32),int Function(int,int,int,int,int)>('r5_begin');
final rectsFn=l.lookupFunction<ffi.Pointer<ffi.Int32> Function(),ffi.Pointer<ffi.Int32> Function()>('r5_rects');
final staging=l.lookupFunction<ffi.Pointer<ffi.Uint8> Function(),ffi.Pointer<ffi.Uint8> Function()>('r5_staging');
final arm=l.lookupFunction<ffi.Void Function(),void Function()>('r5_arm');
final next=l.lookupFunction<ffi.Int32 Function(),int Function()>('r5_next');
final present=l.lookupFunction<ffi.Void Function(ffi.Pointer<ffi.Uint8>,ffi.Int32),void Function(ffi.Pointer<ffi.Uint8>,int)>('r5_present_rgba');
final row=l.lookupFunction<ffi.Void Function(ffi.Double,ffi.Double,ffi.Double,ffi.Uint64,ffi.Uint64,ffi.Int32),void Function(double,double,double,int,int,int)>('r5_row');
final end=l.lookupFunction<ffi.Void Function(),void Function()>('r5_end');
final paints=_palette.map((x)=>ui.Paint()..color=ui.Color(x)..isAntiAlias=false).toList();
final black=ui.Paint()..color=const ui.Color(0xff000000)..isAntiAlias=false;
for(final dims in [[800,480],[1280,720],[1920,1080]])for(final n in [64,512,4096])for(final fps in [0,60,120,144]){
final w=dims[0],h=dims[1];expect(begin(w,h,n,fps,fps==0?120:144),0);final rects=rectsFn().asTypedList(n*5);final p=staging(),buf=p.asTypedList(w*h*4);
Future<void> frame(int tick,bool measured)async{
final t=Stopwatch()..start();final recorder=ui.PictureRecorder(),c=ui.Canvas(recorder);c.drawRect(ui.Rect.fromLTWH(0,0,w.toDouble(),h.toDouble()),black);final dx=tick%9-4,dy=tick%7-3;
for(var i=0;i<n;i++){final j=i*5;c.drawRect(ui.Rect.fromLTWH((rects[j]+dx).toDouble(),(rects[j+1]+dy).toDouble(),rects[j+2].toDouble(),rects[j+3].toDouble()),paints[rects[j+4]]);}
c.drawRect(const ui.Rect.fromLTWH(0,0,4,4),paints[tick%6]);final picture=recorder.endRecording();final record=t.elapsedMicroseconds/1000;
t.reset();final image=await picture.toImage(w,h);final render=t.elapsedMicroseconds/1000;t.reset();
final bytes=(await image.toByteData(format:ui.ImageByteFormat.rawRgba))!;buf.setAll(0,bytes.buffer.asUint8List(bytes.offsetInBytes,bytes.lengthInBytes));final read=t.elapsedMicroseconds/1000;
present(p,tick);if(measured)row(record,render,read,0,w*h*4,1);image.dispose();picture.dispose();
}
for(var t=0;t<8;t++)await frame(t,false);arm();while(true){final tick=next();if(tick<0)break;await frame(tick,true);}end();
}
},timeout:const Timeout(Duration(minutes:15)));}
