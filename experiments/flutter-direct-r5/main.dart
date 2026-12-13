import 'dart:async';
import 'dart:convert';
import 'dart:io';
import 'dart:math' as math;
import 'dart:ui' as ui;
const palette=[0xffff0000,0xff00ff00,0xff0000ff,0xffffff00,0xffff00ff,0xff00ffff];
const warm=30,measured=180,total=warm+measured;
void main(){
 final env=Platform.environment;
 final w=int.parse(env['DIRECT_WIDTH']!),h=int.parse(env['DIRECT_HEIGHT']!),n=int.parse(env['DIRECT_COUNT']!),dir=env['DIRECT_OUT']!;
 final cols=(math.sqrt(n*w/h)).ceil(),rows=(n+cols-1)~/cols;
 final rects=List.generate(n,(i){
 final x=9+(i%cols)*(w-18)~/cols,y=9+(i~/cols)*(h-18)~/rows;
 final x2=9+(i%cols+1)*(w-18)~/cols,y2=9+(i~/cols+1)*(h-18)~/rows;
 return ui.Rect.fromLTWH(x.toDouble(),y.toDouble(),(x2-x-2).toDouble(),(y2-y-2).toDouble());
 },growable:false);
 final paints=palette.map((c)=>ui.Paint()..color=ui.Color(c)..isAntiAlias=false).toList();
 final marker=ui.Paint()..isAntiAlias=false;
 final bg=ui.Paint()..color=const ui.Color(0xff000000);
 final dispatcher=ui.PlatformDispatcher.instance;
 final timing=<ui.FrameTiming>[];
 final rss=<int>[];
 final record=<int>[];
 final submit=<int>[];
 int seq=0;
 bool wrote=false;
 final watchdog=Timer(const Duration(seconds:75),(){stderr.writeln('WATCHDOG submitted=$seq timings=${timing.length}');exit(9);});
 void finish(){
  if(wrote||seq<total||timing.length<measured)return;
  wrote=true;
  final t=timing.skip(timing.length-measured).toList();
  final data={
   'width':w,'height':h,'primitives':n,'submitted':seq,'reported':timing.length,'geometry_builds':1,'widget_layout_passes':0,
   'explicit_frame_readback_bytes':0,'explicit_frame_copy_bytes':0,'rss_start':rss.first,'rss_end':rss.last,'peak_rss':ProcessInfo.maxRss,
   'record_us':record.skip(warm).toList(),'submit_us':submit.skip(warm).toList(),'rss_samples':rss,
   'timings':t.map((x)=>{'frame':x.frameNumber,'vsync_us':x.timestampInMicroseconds(ui.FramePhase.vsyncStart),'build_us':x.buildDuration.inMicroseconds,'raster_us':x.rasterDuration.inMicroseconds,'finish_us':x.timestampInMicroseconds(ui.FramePhase.rasterFinish),'total_us':x.totalSpan.inMicroseconds,'layer_cache_bytes':x.layerCacheBytes,'picture_cache_bytes':x.pictureCacheBytes}).toList()
  };
  File('$dir/direct-$w-$h-$n.json').writeAsStringSync(jsonEncode(data));
  print('DIRECT_READY $w $h $n submitted=$seq reported=${timing.length} rss=${rss.last} peak=${ProcessInfo.maxRss}');
  Timer.periodic(const Duration(milliseconds:50),(t){
   if(File('$dir/ack-$w-$h-$n').existsSync()){t.cancel();watchdog.cancel();exit(0);}
  });
 }
 dispatcher.onReportTimings=(batch){
  timing.addAll(batch);
  if(seq==total&&timing.length>=total)finish();
 };
 dispatcher.onMetricsChanged=(){if(seq<total)dispatcher.scheduleFrame();};
 dispatcher.onDrawFrame=(){
  if(seq>=total)return;
  final view=dispatcher.implicitView??(dispatcher.views.isEmpty?null:dispatcher.views.first);
  if(view==null||view.physicalSize.isEmpty){dispatcher.scheduleFrame();return;}
  if(view.physicalSize.width.round()!=w||view.physicalSize.height.round()!=h){
   print('WAIT_SIZE ${view.physicalSize} expected $w x $h');
   final initRec=ui.PictureRecorder();ui.Canvas(initRec).drawColor(const ui.Color(0xff000000),ui.BlendMode.src);final initPic=initRec.endRecording();final initBuilder=ui.SceneBuilder()..addPicture(ui.Offset.zero,initPic);final initScene=initBuilder.build();view.render(initScene);initScene.dispose();initPic.dispose();dispatcher.scheduleFrame();return;
  }
  final sw=Stopwatch()..start(),rec=ui.PictureRecorder();
  final c=ui.Canvas(rec);
  c.drawRect(ui.Rect.fromLTWH(0,0,w.toDouble(),h.toDouble()),bg);
  final dx=(seq%9-4).toDouble(),dy=(seq%7-3).toDouble();
  c.save();c.translate(dx,dy);
  for(int i=0;i<n;i++)c.drawRect(rects[i],paints[i%6]);
  c.restore();
  marker.color=seq==total-1?const ui.Color(0xff12d34f):ui.Color(palette[seq%6]);
  c.drawRect(const ui.Rect.fromLTWH(0,0,4,4),marker);
  final picture=rec.endRecording();
  final scene=ui.SceneBuilder()..addPicture(ui.Offset.zero,picture,willChangeHint:true);
  final built=scene.build();
  record.add(sw.elapsedMicroseconds);
  sw.reset();view.render(built);submit.add(sw.elapsedMicroseconds);
  built.dispose();picture.dispose();
  if(seq%15==0||seq==total-1)rss.add(ProcessInfo.currentRss);
  seq++;
  if(seq<total){dispatcher.scheduleFrame();}else{
   Timer(const Duration(seconds:3),(){if(!wrote)finish();});
  }
 };
 dispatcher.scheduleFrame();
}