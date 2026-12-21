// Public renderer API. No engine patches. Synchronous RGBA readback is included.
use gpui::{Bounds, BorderStyle, ContentMask, Corners, Edges, PlatformHeadlessRenderer, Quad, Scene, DevicePixels, ScaledPixels, point, size};
use gpui_wgpu::WgpuHeadlessRenderer;
use std::{time::Instant,fs};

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
    let mut frames=Vec::with_capacity(runs*512*512*4);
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
        if f>=3 {frames.extend_from_slice(&last);println!("{{\"frame\":{f},\"build_ms\":{build},\"render_readback_ms\":{render}}}");}
    }
    fs::write(&a[4],frames).unwrap();
}
