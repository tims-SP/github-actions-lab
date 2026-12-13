import 'dart:ui' as ui;
import 'dart:io';
import 'dart:typed_data';
import 'dart:async';
import 'package:flutter_test/flutter_test.dart';
const w=128,h=128;
const black=ui.Color(0xff000000),red=ui.Color(0xffff0000),blue=ui.Color(0xff0000ff),white=ui.Color(0xffffffff);
ui.Rect rect(double x,double y,double w,double h)=>ui.Rect.fromLTWH(x,y,w,h);
ui.Paint paint(ui.Color color)=>ui.Paint()..color=color;
void q(ui.Canvas c,double x,double y,double w,double h,ui.Color color)=>c.drawRect(rect(x,y,w,h),paint(color));
double ms(Stopwatch s)=>s.elapsedMicroseconds/1000;
ui.Picture picture(void Function(ui.Canvas) f){final rec=ui.PictureRecorder();f(ui.Canvas(rec));return rec.endRecording();}
Future<ui.Image> loadMask(String dir) async {final a=File('$dir/mask.a8').readAsBytesSync(),rgba=Uint8List(64*64*4);for(var i=0;i<a.length;i++){for(var k=0;k<4;k++)rgba[i*4+k]=a[i];}final c=Completer<ui.Image>();ui.decodeImageFromPixels(rgba,64,64,ui.PixelFormat.rgba8888,c.complete);return c.future;}
void main(){TestWidgetsFlutterBinding.ensureInitialized();test('advanced compositor',() async {
final dir=Platform.environment['GPUI_FIXTURE']!,out=File('$dir/flutter.rgba').openWrite(),csv=File('$dir/flutter.csv').openWrite();
csv.writeln('case,frame,record_ms,render_ms,readback_ms,rss_kib,scene_child_builds');
final mask=await loadMask(dir);
final child=picture((c){q(c,16,16,64,64,red);q(c,32,32,64,64,blue);});
final base=picture((c){q(c,0,0,64,128,red);q(c,64,0,64,128,blue);});
ui.Picture? cached;String previous='';
for(final row in File('$dir/frames.csv').readAsLinesSync().skip(1)){
final v=row.split(','),name=v[0],f=int.parse(v[1]),a=double.parse(v[2]),s=double.parse(v[3]),tx=double.parse(v[4]),ty=double.parse(v[5]),opacity=double.parse(v[6]);
final t=Stopwatch()..start();var builds=0;
if(previous!=name){cached?.dispose();cached=null;previous=name;builds=1;}
ui.Scene? scene;ui.Picture? dynamicPicture;
if(name=='backdrop_blur'){
final b=ui.SceneBuilder();b.addPicture(ui.Offset.zero,base);
b.pushClipRect(rect(40,32,48,64));b.pushBackdropFilter(ui.ImageFilter.blur(sigmaX:5,sigmaY:5));b.pop();b.pop();scene=b.build();
}else{
ui.Picture render()=>picture((c){
q(c,0,0,128,128,black);
switch(name){
case 'opacity':
c.saveLayer(rect(16,16,80,80),paint(const ui.Color(0x80ffffff)));c.drawPicture(child);c.restore();break;
case 'multiply':case 'screen':
q(c,0,0,128,128,const ui.Color(0xffc86432));c.saveLayer(rect(32,32,64,64),ui.Paint()..blendMode=(name=='multiply'?ui.BlendMode.multiply:ui.BlendMode.screen));q(c,32,32,64,64,const ui.Color(0xff80c8f0));c.restore();break;
case 'content_blur':
c.saveLayer(rect(16,16,64,80),ui.Paint()..imageFilter=ui.ImageFilter.blur(sigmaX:3,sigmaY:3));q(c,32,32,32,48,white);c.restore();q(c,96,32,16,48,white);break;
case 'clip':
c.clipRRect(ui.RRect.fromRectAndRadius(rect(16,16,80,80),const ui.Radius.circular(20)));c.drawPicture(child);break;
case 'mask':
c.drawImage(mask,const ui.Offset(32,32),ui.Paint());break;
case 'animation':
c.translate(tx,ty);c.rotate(a);c.scale(s);c.clipRRect(ui.RRect.fromRectAndRadius(rect(16,16,80,80),const ui.Radius.circular(12)));c.saveLayer(rect(16,16,80,80),paint(ui.Color.from(alpha:opacity,red:1,green:1,blue:1)));c.drawPicture(child);c.restore();break;
default:throw StateError(name);
}});
if(name=='animation'){dynamicPicture=render();}else{cached??=render();}
}
final record=ms(t);t.reset();final image=scene!=null?await scene.toImage(w,h):await (dynamicPicture??cached!).toImage(w,h);final render=ms(t);t.reset();final pixels=(await image.toByteData(format:ui.ImageByteFormat.rawRgba))!;final read=ms(t);out.add(pixels.buffer.asUint8List(pixels.offsetInBytes,pixels.lengthInBytes));
csv.writeln('$name,$f,$record,$render,$read,${ProcessInfo.currentRss~/1024},$builds');
image.dispose();scene?.dispose();dynamicPicture?.dispose();
if(f==47)print('FLUTTER_ADVANCED $name rssKiB='+ (ProcessInfo.currentRss~/1024).toString());
}cached?.dispose();child.dispose();base.dispose();mask.dispose();await csv.close();await out.close();
},timeout:const Timeout(Duration(minutes:5)));}
