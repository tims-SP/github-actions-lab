// Q06 bounded Rune-only layer effects, real readback via public API.
use rune::{Runtime,Env,el};
use rune::render::{Gpu,Renderer,Offscreen,Instance,NO_CLIP,LayerSpec,ClipCurve,BlendMode};
use bytemuck::Zeroable;
use std::{fs,path::Path};
fn rect(rect:[f32;4],fill:[f32;4])->Instance {
    Instance{rect,fill,clip:NO_CLIP,params:[0.,0.,0.,1.],..Zeroable::zeroed()}
}
fn main(){
    let arg=std::env::args().nth(1).expect("output dir");
    let out=Path::new(&arg);
    let gpu=Gpu::headless();
    eprintln!("adapter: {:?}",gpu.adapter.get_info());
    let target=Offscreen::new(&gpu.device,128,128);
    let mut renderer=Renderer::new(&gpu.device,target.format());
    let mut rt=Runtime::new((),|_,_|el(),(128.,128.),Env::new(true,1.));
    let black=[0.,0.,0.,1.]; let red=[1.,0.,0.,1.]; let blue=[0.,0.,1.,1.];
    for name in ["upright","rotate","rotate_back","rounded","multiply","screen","normal"]{
        let mut v=vec![rect([0.,0.,128.,128.],if matches!(name,"multiply"|"screen"|"normal"){red}else{black})];
        match name {
            "upright"|"rotate"|"rotate_back"=>{
                let mut layer=Instance::begin_layer([32.,32.,64.,64.],NO_CLIP,LayerSpec::default()).isolated();
                if name!="upright"{layer=layer.turned(if name=="rotate"{std::f32::consts::FRAC_PI_2}else{-std::f32::consts::FRAC_PI_2},[64.,64.]);}
                v.extend([layer,rect([40.,48.,16.,8.],red),rect([72.,72.,8.,16.],blue),Instance::end_layer()]);
            },
            "rounded"=>{
                let mut r=rect([0.,0.,128.,128.],red);r.clip=[32.,32.,96.,96.];r.round_clip(16.,ClipCurve::Circular);v.push(r);
            },
            _=>{
                let mode=match name{"multiply"=>BlendMode::Multiply,"screen"=>BlendMode::Screen,_=>BlendMode::Normal};
                let b=[32.,32.,64.,64.];
                v.extend([Instance::begin_layer(b,NO_CLIP,LayerSpec::default()).with_blend_mode(mode).isolated(),rect(b,blue),Instance::end_layer()]);
            }
        }
        renderer.prepare(&gpu.device,&gpu.queue,&mut rt.text.atlas,&v,(128,128));
        let mut enc=gpu.device.create_command_encoder(&Default::default());
        renderer.draw(&mut enc,&target.view,[0.;4]);target.copy(&mut enc);
        renderer.submit(&gpu.queue,enc);
        let bytes=target.read(&gpu.device);assert_eq!(bytes.len(),128*128*4);
        fs::write(out.join(format!("{name}.rgba")),bytes).unwrap();println!("rendered {name}");
    }
}
