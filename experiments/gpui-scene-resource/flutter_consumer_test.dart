import 'dart:async';
import 'dart:io';
import 'dart:typed_data';
import 'dart:ui' as ui;
import 'dart:convert';
import 'package:flutter_test/flutter_test.dart';

void main() {
  test('GPUI A8 resource drawRawAtlas: two instances, one import', () async {
    final dir=Platform.environment['GPUI_FIXTURE']!;
    final dims=File('$dir/size.txt').readAsStringSync().trim().split(RegExp(r'\s+')).map(int.parse).toList();
    final w=dims[0], h=dims[1];
    final a8=File('$dir/mask.a8').readAsBytesSync();
    expect(a8.length,w*h);
    // Public dart:ui raw pixel input has no A8 format. Expand once to premultiplied RGBA.
    final rgba=Uint8List(a8.length*4);
    for(var i=0;i<a8.length;i++){final a=a8[i];rgba[i*4]=a;rgba[i*4+1]=a;rgba[i*4+2]=a;rgba[i*4+3]=a;}
    final ready=Completer<ui.Image>();
    ui.decodeImageFromPixels(rgba,w,h,ui.PixelFormat.rgba8888,ready.complete);
    final atlas=await ready.future;
    final recorder=ui.PictureRecorder(), canvas=ui.Canvas(recorder);
    canvas.drawRawAtlas(atlas,Float32List.fromList([1,0,4,4,1,0,64,4]),Float32List.fromList([0,0,w.toDouble(),h.toDouble(),0,0,w.toDouble(),h.toDouble()]),null,null,null,ui.Paint()..filterQuality=ui.FilterQuality.none);
    final picture=recorder.endRecording();
    final rendered=await picture.toImage(128,64);
    final output=(await rendered.toByteData(format:ui.ImageByteFormat.rawRgba))!.buffer.asUint8List();
    var maxError=0, nonzero=0;
    for(final x in [4,64]){
      for(var y=0;y<h;y++){for(var c=0;c<w;c++){
        final expected=a8[y*w+c];
        if(expected>0) nonzero++;
        final at=((y+4)*128+x+c)*4;
        final d=(output[at+3]-expected).abs();if(d>maxError)maxError=d;
      }}
    }
    File('$dir/flutter.rgba').writeAsBytesSync(output);
    File('$dir/flutter.json').writeAsStringSync(jsonEncode({'drawn_sprites':2,'imports':1,'source_bytes':a8.length,'rgba_expansion_bytes':rgba.length,'max_alpha_error':maxError,'nonzero':nonzero,'scope':'dart:ui CPU/headless readback; no measured GPU upload or Flutter GPU claim'}));
    print('Flutter raw atlas output: max_alpha_error=$maxError nonzero=$nonzero');
    expect(nonzero,greaterThan(0));expect(maxError,lessThanOrEqualTo(3));
    rendered.dispose();picture.dispose();atlas.dispose();
  });
}
