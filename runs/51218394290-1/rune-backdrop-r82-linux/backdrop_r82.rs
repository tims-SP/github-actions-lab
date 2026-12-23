// Q06: real offscreen backdrop blur with public Rune API, not a GPUI pair.
use rune::{Runtime,Env,el};
use rune::render::{Gpu,Renderer,Offscreen,Instance,NO_CLIP,KIND_BACKDROP_BLUR};
use bytemuck::Zeroable;
use std::{fs,path::Path};
fn rect(rect:[f32;4],fill:[f32;4])->Instance{
    Instance{rect,fill,clip:NO_CLIP,..Zeroable::zeroed()}
}
fn main(){
    let arg=std::env::args().nth(1).expect("output directory");
    let out=Path::new(&arg);
    let gpu=Gpu::headless();
    eprintln!("adapter: {:?}",gpu.adapter.get_info());
    let size=(1024,768);
    let target=Offscreen::new(&gpu.device,size.0,size.1);
    let mut renderer=Renderer::new(&gpu.device,target.format());
    let mut rt=Runtime::new((),|_,_|el(),(1024.,768.),Env::new(true,1.));
    let cases=[("baseline",0.,600.,false),("blur",8.,600.,false),
               ("moved",8.,300.,false),("wide",16.,300.,false),("uniform",8.,300.,true)];
    for (name,sigma,y,uniform) in cases{
        let mut instances=vec![
            rect([0.,0.,512.,768.],[1.,0.,0.,1.]),
            rect([512.,0.,512.,768.],if uniform{[1.,0.,0.,1.]}else{[0.,0.,1.,1.]})
        ];
        if sigma>0.{
            let mut b=rect([480.,y,64.,32.],[0.,0.,0.,1.]);
            b.params=[sigma,KIND_BACKDROP_BLUR,0.,1.];
            instances.push(b);
        }
        renderer.prepare(&gpu.device,&gpu.queue,&mut rt.text.atlas,&instances,size);
        let mut enc=gpu.device.create_command_encoder(&Default::default());
        renderer.draw(&mut enc,&target.view,[0.;4]);
        target.copy(&mut enc);
        renderer.submit(&gpu.queue,enc);
        let pixels=target.read(&gpu.device);
        assert_eq!(pixels.len(),1024*768*4);
        fs::write(out.join(format!("{name}.rgba")),pixels).unwrap();
        println!("rendered {name}");
    }
}
