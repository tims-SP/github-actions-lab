
use gpui::{Bounds,BorderStyle,ContentMask,Corners,Edges,PlatformHeadlessRenderer,Quad,Scene,DevicePixels,ScaledPixels,point,size};
use gpui_wgpu::WgpuHeadlessRenderer;
use std::{time::Instant,fs};

const COLORS:[[u8;4];2]=[[255,0,0,255],[0,0,255,255]];
fn dim(i:usize,f:usize,churn:bool)->usize{
    if churn&&i==0&&f>=12{256}else{128+32*(i%3)}
}
fn check(raw:&[u8],d:usize,slot:usize,f:usize){
    assert_eq!(raw.len(),d*d*4);
    let cell=d/8;
    let ox=1+slot%4;
    let oy=1+slot/4;
    for y in 0..d {for x in 0..d{
        let lx=x%cell;let ly=y%cell;
        let inside=lx>=ox&&lx<ox+cell-8&&ly>=oy&&ly<oy+cell-8;
        let want=if inside{COLORS[(x/cell+y/cell+slot+f)%2]}else{[0,0,0,255]};
        let p=&raw[(y*d+x)*4..][..4];
        assert!(p.iter().zip(want).all(|(a,b)|a.abs_diff(b)<=4),"slot {slot} frame {f} pixel {x},{y}: {p:?} != {want:?}");
    }}
}

fn main(){
    env_logger::init();
    let a:Vec<_>=std::env::args().collect();
    let n:usize=a[1].parse().unwrap();let churn=a[2]=="churn";let runs:usize=a[3].parse().unwrap();
    assert!((2..=8).contains(&n));
    let t=Instant::now();
    let mut surfaces:Vec<_>=(0..n).map(|_|WgpuHeadlessRenderer::new().expect("GPUI renderer")).collect();
    eprintln!("initial_renderer_ms={}",t.elapsed().as_secs_f64()*1000.);
    for f in 0..runs+3{
        let l=Instant::now();
        if churn&&f==8{surfaces[1]=WgpuHeadlessRenderer::new().expect("recreate GPUI renderer");}
        let lifecycle=l.elapsed().as_secs_f64()*1000.;
        let mut build=0.;let mut render=0.;
        for k in 0..n{
            let i=if f%2==0{k}else{n-1-k};
            let d=dim(i,f,churn);let cell=d/8;
            let t=Instant::now();let mut scene=Scene::default();
            for y in 0..8{for x in 0..8{
                let bounds=Bounds::new(point(ScaledPixels((x*cell+1+i%4) as f32),ScaledPixels((y*cell+1+i/4) as f32)),size(ScaledPixels((cell-8) as f32),ScaledPixels((cell-8) as f32)));
                let c=if (x+y+i+f)%2==0{gpui::red()}else{gpui::blue()};
                scene.insert_primitive(Quad{order:0,border_style:BorderStyle::Solid,bounds,content_mask:ContentMask{bounds},background:c.into(),border_color:c,corner_radii:Corners::default(),border_widths:Edges::default()});
            }}
            scene.finish();build+=t.elapsed().as_secs_f64()*1000.;
            let t=Instant::now();
            let im=surfaces[i].render_scene_to_image(&scene,size(DevicePixels(d as i32),DevicePixels(d as i32))).expect("render");
            render+=t.elapsed().as_secs_f64()*1000.;
            let raw=im.into_raw();check(&raw,d,i,f);
            if f==runs+2{fs::write(format!("{}-{i}.rgba",a[4]),raw).unwrap();}
        }
        if f>=3{println!("{{\"frame\":{f},\"build_ms\":{build},\"render_readback_ms\":{render},\"recreate_ms\":{lifecycle},\"validated_targets\":{n}}}");}
    }
}
