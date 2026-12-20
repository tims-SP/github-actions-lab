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
    let mut last=Vec::new();
    for f in 0..runs+3 {
        let t=Instant::now();
        let mut scene=Scene::default();
        for i in 0..n {
            let x=(i%cols*cell) as f32;let y=(i/cols*cell) as f32;let w=(cell-2) as f32;
            let full=Bounds::new(point(ScaledPixels(x),ScaledPixels(y)),size(ScaledPixels(w),ScaledPixels(w)));
            let c=if (i+f)%2==0 {gpui::red()} else {gpui::blue()};
            match mode.as_str(){
                "clip"=>{let mask=Bounds::new(point(ScaledPixels(x+3.),ScaledPixels(y+2.)),size(ScaledPixels(w-6.),ScaledPixels(w-4.)));rect(&mut scene,x,y,w,w,mask,c,0.);}
                "border"=>rect(&mut scene,x,y,w,w,full,c,2.),
                "alpha"|"stack"=>{rect(&mut scene,x,y,w,w,full,c,0.);let overlay=Bounds::new(point(ScaledPixels(x+2.),ScaledPixels(y+2.)),size(ScaledPixels(w-4.),ScaledPixels(w-4.)));rect(&mut scene,x+2.,y+2.,w-4.,w-4.,overlay,gpui::hsla(1. / 3., 1., 0.5, 1.).opacity(if mode=="alpha"{0.5}else{1.}),0.);}
                _=>panic!("unknown mode")
            }
        }
        scene.finish();
        let build=t.elapsed().as_secs_f64()*1000.;
        let t2=Instant::now();
        let image=gpu.render_scene_to_image(&scene,target).expect("GPUI render and readback");
        let render=t2.elapsed().as_secs_f64()*1000.;
        assert_eq!(image.dimensions(),(512,512));
        last=image.into_raw();
        if f>=3 {println!("{{\"frame\":{f},\"build_ms\":{build},\"render_readback_ms\":{render}}}");}
    }
    fs::write(&a[4],last).unwrap();
}
