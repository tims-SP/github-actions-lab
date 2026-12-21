// Same rect geometry, colors and output contract as GPUI.
use rune::{Runtime,Env,el};
use rune::render::{Gpu,Renderer,Offscreen,Instance,NO_CLIP};
use bytemuck::Zeroable;
use std::{time::{Instant,Duration},fs,hash::{Hash,Hasher},collections::hash_map::DefaultHasher};

fn rect(x:f32,y:f32,w:f32,h:f32,clip:[f32;4],fill:[f32;4],border:f32)->Instance{
    Instance{rect:[x,y,w,h],radii:[0.;4],clip,fill,border:[0.,1.,0.,1.],params:[border,0.,0.,1.],..Zeroable::zeroed()}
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
    let mut frames=std::io::BufWriter::new(fs::File::create(&a[4]).unwrap());
    let mut measured_start=Instant::now();
    let mut deadline=Instant::now();
    for f in 0..runs+3{
        let t=Instant::now();
        let mut inst=Vec::with_capacity(n*3);
        for i in 0..n{
            let x=(i%cols*cell) as f32;let y=(i/cols*cell) as f32;let w=(cell-2) as f32;
            let c=if (i+f)%2==0{[1.,0.,0.,1.]}else{[0.,0.,1.,1.]};
            assert!(mode=="fixed-order" || mode=="reverse-order");
            let shift=(f%2) as f32;
            let a=rect(x,y,w,w,[x+3.+shift,y+2.,x+w-2.+shift,y+w-3.],[0.,0.5,0.,0.5],0.);
            let b=rect(x,y,w,w,[x+1.,y+4.,x+w-4.,y+w-1.],[0.25,0.25,0.25,0.25],0.);
            inst.push(rect(x,y,w,w,NO_CLIP,c,0.));
            if mode=="reverse-order" && f%2==1 {inst.push(b);inst.push(a);}
            else {inst.push(a);inst.push(b);}
        }
        let build=t.elapsed().as_secs_f64()*1000.;
        let t2=Instant::now();
        renderer.prepare(&gpu.device,&gpu.queue,&mut rt.text.atlas,&inst,(512,512));
        let mut enc=gpu.device.create_command_encoder(&Default::default());
        renderer.draw(&mut enc,&target.view,[0.,0.,0.,1.]);
        target.copy(&mut enc);
        renderer.submit(&gpu.queue,enc);
        let last=target.read(&gpu.device);
        let render=t2.elapsed().as_secs_f64()*1000.;
        assert_eq!(last.len(),512*512*4);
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
