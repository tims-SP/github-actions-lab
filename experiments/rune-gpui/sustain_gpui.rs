// Public renderer API. No engine patches. Synchronous RGBA readback is included.
use gpui::{Bounds, BorderStyle, ContentMask, Corners, Edges, PlatformHeadlessRenderer, Quad, Scene, DevicePixels, ScaledPixels, point, size};
use gpui_wgpu::WgpuHeadlessRenderer;
use std::{time::{Instant,Duration},fs,hash::{Hash,Hasher},collections::hash_map::DefaultHasher};

fn rect(scene:&mut Scene,x:f32,y:f32,w:f32,h:f32,clip:Bounds<ScaledPixels>,color:gpui::Hsla,border:f32){
    let bounds=Bounds::new(point(ScaledPixels(x),ScaledPixels(y)),size(ScaledPixels(w),ScaledPixels(h)));
    scene.insert_primitive(Quad{order:0,border_style:BorderStyle::Solid,bounds,content_mask:ContentMask{bounds:clip},background:color.into(),border_color:gpui::hsla(1. / 3., 1., 0.5, 1.),corner_radii:Corners::all(ScaledPixels(0.)),border_widths:Edges::all(ScaledPixels(border))});
}
fn main() {
    env_logger::init();
    let a:Vec<_>=std::env::args().collect();
    let n:usize=a[1].parse().unwrap();
    let mode=&a[2];
    let runs:usize=a[3].parse().unwrap();
    let cols=(n as f64).sqrt() as usize;
    assert_eq!(cols*cols,n);
    let cell=512/cols;
    let mut gpu=WgpuHeadlessRenderer::new().expect("headless GPUI renderer");
    let target=size(DevicePixels(512),DevicePixels(512));
    let mut frames=std::io::BufWriter::new(fs::File::create(&a[4]).unwrap());
    let mut measured_start=Instant::now();
    let mut deadline=Instant::now();
    for f in 0..runs+3 {
        let t=Instant::now();
        let mut scene=Scene::default();
        for i in 0..n {
            let x=(i%cols*cell) as f32;let y=(i/cols*cell) as f32;let w=(cell-2) as f32;
            let full=Bounds::new(point(ScaledPixels(x),ScaledPixels(y)),size(ScaledPixels(w),ScaledPixels(w)));
            let c=if (i+f)%2==0 {gpui::red()} else {gpui::blue()};
            assert!(mode=="fixed-order" || mode=="reverse-order");
            let shift=(f%2) as f32;
            let a=Bounds::new(point(ScaledPixels(x+3.+shift),ScaledPixels(y+2.)),size(ScaledPixels(w-5.),ScaledPixels(w-5.)));
            let b=Bounds::new(point(ScaledPixels(x+1.),ScaledPixels(y+4.)),size(ScaledPixels(w-5.),ScaledPixels(w-5.)));
            let green=gpui::hsla(1. / 3.,1.,0.5,0.5);
            let white=gpui::hsla(0.,0.,1.,0.25);
            rect(&mut scene,x,y,w,w,full,c,0.);
            if mode=="reverse-order" && f%2==1 {
                rect(&mut scene,x,y,w,w,b,white,0.);
                rect(&mut scene,x,y,w,w,a,green,0.);
            }else{
                rect(&mut scene,x,y,w,w,a,green,0.);
                rect(&mut scene,x,y,w,w,b,white,0.);
            }
        }
        scene.finish();
        let build=t.elapsed().as_secs_f64()*1000.;
        let t2=Instant::now();
        let image=gpu.render_scene_to_image(&scene,target).expect("GPUI render and readback");
        let render=t2.elapsed().as_secs_f64()*1000.;
        assert_eq!(image.dimensions(),(512,512));
        let last=image.into_raw();
        if f>=3 {
            if f==3 {measured_start=Instant::now(); deadline=measured_start;}
            let elapsed_ms=measured_start.elapsed().as_secs_f64()*1000.;
            let mut h=DefaultHasher::new();last.hash(&mut h);let digest=h.finish();
            if (f-3)%3600<2 || f>=runs+1 {std::io::Write::write_all(&mut frames,&last).unwrap();}
            println!("{{\"frame\":{f},\"build_ms\":{build},\"render_readback_ms\":{render},\"hash\":\"{digest:016x}\",\"elapsed_ms\":{elapsed_ms}}}");
            deadline+=Duration::from_nanos(16_666_667);
            if let Some(wait)=deadline.checked_duration_since(Instant::now()){std::thread::sleep(wait);}
        }
    }
    std::io::Write::flush(&mut frames).unwrap();
}
