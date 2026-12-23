use gpui::{Bounds, ContentMask, DevicePixels, PaintSurface, PlatformHeadlessRenderer, Point, ScaledPixels, Scene, size};
use gpui_apple::metal_renderer::MetalHeadlessRenderer;
use objc2_core_foundation::{CFDictionary, CFRetained, CFType};
use objc2_core_video::{CVPixelBufferCreate, CVPixelBufferGetBaseAddressOfPlane, CVPixelBufferGetBytesPerRowOfPlane, CVPixelBufferGetHeightOfPlane, CVPixelBufferLockBaseAddress, CVPixelBufferLockFlags, CVPixelBufferUnlockBaseAddress, kCVPixelBufferIOSurfacePropertiesKey, kCVPixelFormatType_420YpCbCr8BiPlanarFullRange, kCVReturnSuccess};
use std::{ptr, slice, fs, time::Instant};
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

fn main() {
    let out=std::env::args().nth(1).expect("output directory");
    let mut renderer=MetalHeadlessRenderer::new().expect("Metal renderer");
    let w:usize=std::env::args().nth(2).unwrap().parse().unwrap();
    let h:usize=std::env::args().nth(3).unwrap().parse().unwrap();
    for phase in 0..15usize {
        let attributes=CFDictionary::from_slices(
            &[unsafe { kCVPixelBufferIOSurfacePropertiesKey }],
            &[&*CFDictionary::<CFType, CFType>::empty()]);
        let mut raw=ptr::null_mut();
        assert_eq!(unsafe { CVPixelBufferCreate(None,w,h,kCVPixelFormatType_420YpCbCr8BiPlanarFullRange,Some(attributes.as_opaque()),ptr::NonNull::from(&mut raw)) },kCVReturnSuccess);
        let buffer=unsafe { CFRetained::from_raw(ptr::NonNull::new(raw).unwrap()) };
        let mut expected=Vec::new();
        let (u,c)=chroma(phase as u32);
        unsafe {
            assert_eq!(CVPixelBufferLockBaseAddress(&buffer,CVPixelBufferLockFlags::empty()),kCVReturnSuccess);
            for plane in 0..2 {
                let stride=CVPixelBufferGetBytesPerRowOfPlane(&buffer,plane);
                let height=CVPixelBufferGetHeightOfPlane(&buffer,plane);
                assert_eq!(height,if plane==0 {h} else {h/2});
                assert!(stride>=w);
                let address=CVPixelBufferGetBaseAddressOfPlane(&buffer,plane).cast::<u8>();
                assert!(!address.is_null());
                let bytes=slice::from_raw_parts_mut(address,stride*height);
                bytes.fill(128);
                if plane==0 {
                    for y in 0..h { for x in 0..w {
                        let v=((x*13+y*61+phase*37)%256) as u8;
                        bytes[y*stride+x]=v;
                        expected.extend_from_slice(&rgb601(v,u,c));
                    }}
                } else {
                    for y in 0..height { for x in (0..w).step_by(2) { bytes[y*stride+x]=u; bytes[y*stride+x+1]=c; } }
                }
            }
            assert_eq!(CVPixelBufferUnlockBaseAddress(&buffer,CVPixelBufferLockFlags::empty()),kCVReturnSuccess);
        }
        let start=Instant::now();
        let bounds=Bounds{origin:Point::default(),size:size(ScaledPixels(w as f32),ScaledPixels(h as f32))};
        let mut scene=Scene::default();
        scene.insert_primitive(PaintSurface{order:0,bounds,content_mask:ContentMask{bounds},image_buffer:buffer});
        scene.finish();
        let image=renderer.render_scene_to_image(&scene,size(DevicePixels(w as i32),DevicePixels(h as i32))).expect("Metal surface render/readback");
        assert_eq!(image.dimensions(),(w as u32,h as u32));
        let actual=image.into_raw();
        let elapsed=start.elapsed().as_nanos();
        fs::write(format!("{out}/phase-{phase}.rgba"),&actual).unwrap();
        assert_eq!(actual.len(),expected.len());
        let max=actual.iter().zip(&expected).map(|(a,b)|a.abs_diff(*b)).max().unwrap();
        let errors=actual.iter().zip(&expected).enumerate().filter(|(i,(a,b))|a.abs_diff(**b)>if i%4==3 {0} else {2}).count();
        println!("{{\"phase\":{phase},\"pixels\":{},\"max_channel_error\":{max},\"channel_errors\":{errors},\"elapsed_ns\":{elapsed}}}",w*h);
        // Keep all phase outputs; independent Python oracle determines aggregate status.
    }
}
