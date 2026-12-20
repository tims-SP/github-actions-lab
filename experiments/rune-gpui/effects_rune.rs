// Same rect geometry, colors and output contract as GPUI.
use rune::{Runtime,Env,el};
use rune::render::{Gpu,Renderer,Offscreen,Instance,NO_CLIP};
use bytemuck::Zeroable;
use std::{time::Instant,fs};

fn rect(x:f32,y:f32,w:f32,h:f32,clip:[f32;4],fill:[f32;4],border:f32)->Instance{
    Instance{rect:[x,y,w,h],clip,fill,border:[0.,1.,0.,1.],params:[border,0.,0.,1.],..Zeroable::zeroed()}
}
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
        let mut inst=Vec::with_capacity(n*2);
        for i in 0..n{
            let x=(i%cols*cell) as f32;let y=(i/cols*cell) as f32;let w=(cell-2) as f32;
            let c=if (i+f)%2==0{[1.,0.,0.,1.]}else{[0.,0.,1.,1.]};
            match mode.as_str(){
                "clip"=>inst.push(rect(x,y,w,w,[x+3.,y+2.,x+w-3.,y+w-2.],c,0.)),
                "border"=>inst.push(rect(x,y,w,w,NO_CLIP,c,2.)),
                "alpha"|"stack"=>{inst.push(rect(x,y,w,w,NO_CLIP,c,0.));let a=if mode=="alpha"{0.5}else{1.};inst.push(rect(x+2.,y+2.,w-4.,w-4.,NO_CLIP,[0.,a,0.,a],0.));}
                _=>panic!("unknown mode")
            }
        }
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
        if f>=3{println!("{{\"frame\":{f},\"build_ms\":{build},\"render_readback_ms\":{render}}}");}
    }
    fs::write(&a[4],last).unwrap();
}
