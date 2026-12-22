// Lab-only native CVPixelBuffer vs byte upload, actual GPU RGBA readback.
use rune::native_surface::{ByteFrame, ColorInfo, Format, ImageFilter, NativeSurface, SurfaceDraw, SurfaceFit, SurfacePlace, SurfaceRenderer, macos::PixelBuffer};
use rune::render::{Gpu, Offscreen, NO_CLIP};
use std::{fs, sync::{Arc,mpsc}, time::Duration};

fn make(format: Format, phase: u32) -> (ByteFrame, Vec<u8>) {
    let (w,h)=(64u32,32u32);
    let mut plane=Vec::new(); let mut expected=Vec::new();
    for y in 0..h { for x in 0..w {
        let v=((x*13+y*61+phase*37)%256) as u8;
        if format==Format::Bgra {
            let r=((y*17+phase*19)%256) as u8;
            plane.extend_from_slice(&[v,255-v,r,255]);
            expected.extend_from_slice(&[r,255-v,v,255]);
        } else {
            plane.push(v); expected.extend_from_slice(&[v,v,v,255]);
        }
    }}
    let uv=if format==Format::Bgra {vec![]} else {vec![128;(w*h/2) as usize]};
    (ByteFrame{width:w,height:h,format,color:ColorInfo::default(),planes:[plane,uv]},expected)
}

fn main() {
    let out=std::env::args().nth(1).expect("evidence dir");
    let gpu=Gpu::new(Gpu::instance(),None);
    let info=gpu.adapter.get_info();
    eprintln!("adapter={info:?}");
    assert_eq!(info.backend,rune_gpu::Backend::Metal);
    let target=Offscreen::new(&gpu.device,64,32);
    for format in [Format::Bgra,Format::Nv12Full] {
        let label=if format==Format::Bgra {"bgra"} else {"nv12full"};
        let mut paired=Vec::new();
        for native in [false,true] {
            let surface=NativeSurface::new();
            let mut renderer=SurfaceRenderer::new(&gpu.device,target.format());
            let (tx,rx)=mpsc::channel();
            surface.set_observer(Arc::new(move |t| {if t.completed_at.is_some(){let _=tx.send(());}}));
            for phase in 0..3 {
                let (frame,expected)=make(format,phase);
                if native {surface.push(PixelBuffer::from_bytes(&frame).unwrap(),phase as u64+1).unwrap();}
                else {surface.push_bytes(frame,phase as u64+1).unwrap();}
                let draw=SurfaceDraw{surface:surface.clone(),fit:SurfaceFit::Fit,place:SurfacePlace::CENTRED,filter:ImageFilter::Linear,before_instance:0,rect:[0.,0.,64.,32.],radii:[0.;4],clip:NO_CLIP,fade:[0;4],opacity:1.};
                renderer.prepare(&gpu.device,&gpu.queue,&[draw],(64,32));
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
                fs::write(format!("{out}/{label}-{native}-{phase}.rgba"),&pixels).unwrap();
                fs::write(format!("{out}/{label}-expected-{phase}.rgba"),&expected).unwrap();
                assert_eq!(pixels.len(),expected.len());
                let errors=pixels.iter().zip(&expected).filter(|(a,b)|a.abs_diff(**b)>1).count();
                println!("{{\"format\":\"{label}\",\"native\":{native},\"phase\":{phase},\"pixels\":2048,\"channel_errors\":{errors}}}");
                assert_eq!(errors,0,"pixel oracle {label} native={native} phase={phase}");
                if native { assert_eq!(pixels,paired[phase as usize],"native/byte parity"); }
                else { paired.push(pixels); }
            }
        }
    }
}
