
use rune::{Runtime,Env,el};
use rune::render::{Gpu,Renderer,Offscreen,Instance,NO_CLIP};
use bytemuck::Zeroable;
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
    let a:Vec<_>=std::env::args().collect();
    let n:usize=a[1].parse().unwrap();let churn=a[2]=="churn";let runs:usize=a[3].parse().unwrap();
    assert!((2..=8).contains(&n));
    let gpu=Gpu::headless();eprintln!("adapter: {:?}",gpu.adapter.get_info());
    let make=|d:usize|{
        let target=Offscreen::new(&gpu.device,d as u32,d as u32);
        let mut renderer=Renderer::new(&gpu.device,target.format());renderer.set_srgb_blend(true);
        let rt=Runtime::new((),|_,_|el(),(d as f32,d as f32),Env::new(true,1.));
        (renderer,target,rt,d)
    };
    let t=Instant::now();
    let mut surfaces:Vec<_>=(0..n).map(|i|make(dim(i,0,churn))).collect();
    eprintln!("initial_renderer_ms={}",t.elapsed().as_secs_f64()*1000.);
    for f in 0..runs+3{
        let l=Instant::now();
        if churn&&f==8{surfaces[1]=make(dim(1,f,churn));}
        let lifecycle=l.elapsed().as_secs_f64()*1000.;
        let mut build=0.;let mut render=0.;
        for k in 0..n{
            let i=if f%2==0{k}else{n-1-k};let d=dim(i,f,churn);let cell=d/8;
            let (renderer,target,rt,old_dim)=&mut surfaces[i];
            let t=Instant::now();
            let mut inst=Vec::with_capacity(64);
            for y in 0..8{for x in 0..8{
                inst.push(Instance{
                    rect:[(x*cell+1+i%4) as f32,(y*cell+1+i/4) as f32,(cell-8) as f32,(cell-8) as f32],
                    fill:if (x+y+i+f)%2==0{[1.,0.,0.,1.]}else{[0.,0.,1.,1.]},clip:NO_CLIP,..Zeroable::zeroed()
                });
            }}
            build+=t.elapsed().as_secs_f64()*1000.;
            let t=Instant::now();
            if *old_dim!=d{*target=Offscreen::new(&gpu.device,d as u32,d as u32);*old_dim=d;}
            renderer.prepare(&gpu.device,&gpu.queue,&mut rt.text.atlas,&inst,(d as u32,d as u32));
            let mut enc=gpu.device.create_command_encoder(&Default::default());
            renderer.draw(&mut enc,&target.view,[0.,0.,0.,1.]);target.copy(&mut enc);renderer.submit(&gpu.queue,enc);
            let raw=target.read(&gpu.device);render+=t.elapsed().as_secs_f64()*1000.;
            check(&raw,d,i,f);
            if f==runs+2{fs::write(format!("{}-{i}.rgba",a[4]),raw).unwrap();}
        }
        if f>=3{println!("{{\"frame\":{f},\"build_ms\":{build},\"render_readback_ms\":{render},\"recreate_ms\":{lifecycle},\"validated_targets\":{n}}}");}
    }
}
