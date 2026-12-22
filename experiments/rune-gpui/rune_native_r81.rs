// Lab-only native CVPixelBuffer vs byte upload, actual GPU RGBA readback.
use rune::native_surface::{ByteFrame, ColorInfo, Matrix, Format, ImageFilter, NativeSurface, SurfaceDraw, SurfaceFit, SurfacePlace, SurfaceRenderer, macos::PixelBuffer};
use rune::render::{Gpu, Offscreen, NO_CLIP};
use std::{fs, sync::{Arc,mpsc}, time::{Duration,Instant}};

fn chroma(phase: u32) -> (u8,u8) {
    (32 + ((phase*29)%192) as u8, 32 + ((phase*71+53)%192) as u8)
}
fn rgb601(y:u8, u:u8, v:u8) -> [u8;4] {
    let (y,u,v)=(y as f64,u as f64-128.0,v as f64-128.0);
    let kr=0.299; let kb=0.114; let kg=1.0-kr-kb;
    let red=y+2.0*(1.0-kr)*v; let blue=y+2.0*(1.0-kb)*u;
    let green=(y-kr*red-kb*blue)/kg;
    let q=|x:f64| x.round().clamp(0.0,255.0) as u8;
    [q(red),q(green),q(blue),255]
}

fn make(format: Format, phase: u32,w:u32,h:u32) -> (ByteFrame, Vec<u8>) {
    let mut plane=Vec::new(); let mut expected=Vec::new();
    for y in 0..h { for x in 0..w {
        let v=((x*13+y*61+phase*37)%256) as u8;
        if format==Format::Bgra {
            let r=((y*17+phase*19)%256) as u8;
            plane.extend_from_slice(&[v,255-v,r,255]);
            expected.extend_from_slice(&[r,255-v,v,255]);
        } else {
            let (u,c)=chroma(phase); plane.push(v); expected.extend_from_slice(&rgb601(v,u,c));
        }
    }}
    let uv=if format==Format::Bgra {vec![]} else {{ let (u,v)=chroma(phase); [u,v].repeat((w*h/4) as usize) }};
    (ByteFrame{width:w,height:h,format,color:ColorInfo{matrix:Matrix::Bt601,..ColorInfo::default()},planes:[plane,uv]},expected)
}

fn main() {
    let out=std::env::args().nth(1).expect("evidence dir");
    let gpu=Gpu::new(Gpu::instance(),None);
    let info=gpu.adapter.get_info();
    eprintln!("adapter={info:?}");
    assert_eq!(info.backend,rune_gpu::Backend::Metal);
    let w:u32=std::env::args().nth(2).unwrap().parse().unwrap();
    let h:u32=std::env::args().nth(3).unwrap().parse().unwrap();
    let target=Offscreen::new(&gpu.device,w,h);
    for format in [Format::Nv12Full] {
        let label=if format==Format::Bgra {"bgra"} else {"nv12full"};
        for native in [true] {
            let surface=NativeSurface::new();
            let mut renderer=SurfaceRenderer::new(&gpu.device,target.format());
            let (tx,rx)=mpsc::channel();
            surface.set_observer(Arc::new(move |t| {if t.completed_at.is_some(){let _=tx.send(());}}));
            for phase in 0..15 {
                let (frame,expected)=make(format,phase,w,h);
                let buffer=PixelBuffer::from_bytes(&frame).unwrap();
                let start=Instant::now();
                surface.push(buffer,phase as u64+1).unwrap();
                let target=Offscreen::new(&gpu.device,w,h);
                let draw=SurfaceDraw{surface:surface.clone(),fit:SurfaceFit::Fit,place:SurfacePlace::CENTRED,filter:ImageFilter::Linear,before_instance:0,rect:[0.,0.,w as f32,h as f32],radii:[0.;4],clip:NO_CLIP,fade:[0;4],opacity:1.};
                renderer.prepare(&gpu.device,&gpu.queue,&[draw],(w,h));
                assert_eq!(surface.last_error(),None);
                assert_eq!(renderer.len(),1);
                let mut enc=gpu.device.create_command_encoder(&Default::default());
                renderer.encode_waits(&mut enc);
                {
                    let mut pass=enc.begin_render_pass(&rune_gpu::RenderPassDescriptor{
                        color_attachments:&[Some(rune_gpu::RenderPassColorAttachment{view:&target.view,depth_slice:None,resolve_target:None,ops:rune_gpu::Operations{load:rune_gpu::LoadOp::Clear(rune_gpu::Color::TRANSPARENT),store:rune_gpu::StoreOp::Store}})],
                        timestamp_writes:renderer.timestamp_writes(),..Default::default()
                    });
                    renderer.draw(&mut pass,0);
                }
                target.copy(&mut enc);
                renderer.submit(&gpu.queue,enc);
                let pixels=target.read(&gpu.device);
                rx.recv_timeout(Duration::from_secs(10)).expect("frame completion");
                let elapsed=start.elapsed().as_nanos();
                fs::write(format!("{out}/phase-{phase}.rgba"),&pixels).unwrap();
                assert_eq!(pixels.len(),expected.len());
                let errors=pixels.iter().zip(&expected).filter(|(a,b)|a.abs_diff(**b)>2).count();
                let max=pixels.iter().zip(&expected).map(|(a,b)|a.abs_diff(*b)).max().unwrap();
                assert!(pixels.iter().skip(3).step_by(4).all(|v|*v==255));
                println!("{{\"phase\":{phase},\"pixels\":{},\"max_channel_error\":{max},\"channel_errors\":{errors},\"elapsed_ns\":{elapsed}}}",w*h);
                // Keep all phase outputs; independent Python oracle determines aggregate status.

            }
        }
    }
}
