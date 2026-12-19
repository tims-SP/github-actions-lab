// Same rect geometry, colors and output contract as GPUI.
use rune::{Runtime,Env,el};
use rune::render::{Gpu,Renderer,Offscreen,Instance,NO_CLIP};
use bytemuck::Zeroable;
use std::{time::Instant,fs};

fn main(){
    let a:Vec<_>=std::env::args().collect();
    let n:usize=a[1].parse().unwrap();
    let mode=&a[2];
    let runs:usize=a[3].parse().unwrap();
    let cols=(n as f64).sqrt() as usize;
    assert_eq!(cols*cols,n);
    let cell=512/cols;
    let gpu=Gpu::headless();
    eprintln!("adapter: {:?}",gpu.adapter.get_info());
    let target=Offscreen::new(&gpu.device,512,512);
    let mut renderer=Renderer::new(&gpu.device,target.format());
    renderer.set_srgb_blend(true);
    let mut rt=Runtime::new((),|_,_|el(),(512.,512.),Env::new(true,1.));
    let mut last=Vec::new();
    for f in 0..runs+3{
        let t=Instant::now();
        let shift=if mode=="moving"{f%2}else{0};
        let radius=if mode=="rounded"{3.}else{0.};
        let inst:Vec<_>=(0..n).map(|i|Instance{
            rect:[(i%cols*cell+shift) as f32,(i/cols*cell) as f32,(cell-2) as f32,(cell-2) as f32],
            fill:if (i+f)%2==0{[1.,0.,0.,1.]}else{[0.,0.,1.,1.]},
            radii:[radius;4],clip:NO_CLIP,..Zeroable::zeroed()
        }).collect();
        let build=t.elapsed().as_secs_f64()*1000.;
        let t2=Instant::now();
        renderer.prepare(&gpu.device,&gpu.queue,&mut rt.text.atlas,&inst,(512,512));
        let mut enc=gpu.device.create_command_encoder(&Default::default());
        renderer.draw(&mut enc,&target.view,[0.,0.,0.,1.]);
        target.copy(&mut enc);
        renderer.submit(&gpu.queue,enc);
        last=target.read(&gpu.device);
        let render=t2.elapsed().as_secs_f64()*1000.;
        assert_eq!(last.len(),512*512*4);
        for i in 0..n {
            let x=i%cols*cell+shift+(cell-2)/2;
            let y=i/cols*cell+(cell-2)/2;
            let p=&last[(y*512+x)*4..][..4];
            let expected=if (i+f)%2==0 {[255,0,0,255]}else{[0,0,255,255]};
            assert!(p.iter().zip(expected).all(|(a,b)|a.abs_diff(b)<=3),"cell {i}: {p:?}");
        }
        if f>=3{println!("{{\"frame\":{f},\"build_ms\":{build},\"render_readback_ms\":{render}}}");}
    }
    fs::write(&a[4],last).unwrap();
}
