// Public renderer API. No engine patches. Synchronous RGBA readback is included.
use gpui::{Bounds, BorderStyle, ContentMask, Corners, Edges, PlatformHeadlessRenderer, Quad, Scene, DevicePixels, ScaledPixels, point, size};
use gpui_wgpu::WgpuHeadlessRenderer;
use std::{time::Instant,fs};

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
        let shift=if mode=="moving" {f%2} else {0};
        let radius=if mode=="rounded" {3.} else {0.};
        for i in 0..n {
            let x=(i%cols*cell+shift) as f32;
            let y=(i/cols*cell) as f32;
            let bounds=Bounds::new(point(ScaledPixels(x),ScaledPixels(y)),size(ScaledPixels((cell-2) as f32),ScaledPixels((cell-2) as f32)));
            let color=if (i+f)%2==0 {gpui::red()} else {gpui::blue()};
            scene.insert_primitive(Quad{order:0,border_style:BorderStyle::Solid,bounds,content_mask:ContentMask{bounds},background:color.into(),border_color:color,corner_radii:Corners::all(ScaledPixels(radius)),border_widths:Edges::default()});
        }
        scene.finish();
        let build=t.elapsed().as_secs_f64()*1000.;
        let t2=Instant::now();
        let image=gpu.render_scene_to_image(&scene,target).expect("GPUI render and readback");
        let render=t2.elapsed().as_secs_f64()*1000.;
        assert_eq!(image.dimensions(),(512,512));
        last=image.into_raw();
        for i in 0..n {
            let x=i%cols*cell+shift+(cell-2)/2;
            let y=i/cols*cell+(cell-2)/2;
            let p=&last[(y*512+x)*4..][..4];
            let expected=if (i+f)%2==0 {[255,0,0,255]}else{[0,0,255,255]};
            assert!(p.iter().zip(expected).all(|(a,b)|a.abs_diff(b)<=3),"cell {i}: {p:?}");
        }
        if f>=3 {println!("{{\"frame\":{f},\"build_ms\":{build},\"render_readback_ms\":{render}}}");}
    }
    fs::write(&a[4],last).unwrap();
}
