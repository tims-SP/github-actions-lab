use gpui::{Bounds, ContentMask, DevicePixels, PaintSurface, PlatformHeadlessRenderer, Point, ScaledPixels, Scene, size};
use gpui_apple::metal_renderer::MetalHeadlessRenderer;
use objc2_core_foundation::{CFDictionary, CFRetained, CFType};
use objc2_core_video::{CVPixelBufferCreate, CVPixelBufferGetBaseAddressOfPlane, CVPixelBufferGetBytesPerRowOfPlane, CVPixelBufferGetHeightOfPlane, CVPixelBufferLockBaseAddress, CVPixelBufferLockFlags, CVPixelBufferUnlockBaseAddress, kCVPixelBufferIOSurfacePropertiesKey, kCVPixelFormatType_420YpCbCr8BiPlanarFullRange, kCVReturnSuccess};
use std::{ptr, slice, fs};
fn main() {
    let out=std::env::args().nth(1).expect("output directory");
    let mut renderer=MetalHeadlessRenderer::new().expect("Metal renderer");
    for phase in 0..3usize {
        let attributes=CFDictionary::from_slices(
            &[unsafe { kCVPixelBufferIOSurfacePropertiesKey }],
            &[&*CFDictionary::<CFType, CFType>::empty()]);
        let mut raw=ptr::null_mut();
        assert_eq!(unsafe { CVPixelBufferCreate(None,64,32,kCVPixelFormatType_420YpCbCr8BiPlanarFullRange,Some(attributes.as_opaque()),ptr::NonNull::from(&mut raw)) },kCVReturnSuccess);
        let buffer=unsafe { CFRetained::from_raw(ptr::NonNull::new(raw).unwrap()) };
        let mut expected=Vec::new();
        unsafe {
            assert_eq!(CVPixelBufferLockBaseAddress(&buffer,CVPixelBufferLockFlags::empty()),kCVReturnSuccess);
            for plane in 0..2 {
                let stride=CVPixelBufferGetBytesPerRowOfPlane(&buffer,plane);
                let height=CVPixelBufferGetHeightOfPlane(&buffer,plane);
                assert_eq!(height,if plane==0 {32} else {16});
                assert!(stride>=64);
                let address=CVPixelBufferGetBaseAddressOfPlane(&buffer,plane).cast::<u8>();
                assert!(!address.is_null());
                let bytes=slice::from_raw_parts_mut(address,stride*height);
                bytes.fill(128);
                if plane==0 {
                    for y in 0..32 { for x in 0..64 {
                        let v=((x*13+y*61+phase*37)%256) as u8;
                        bytes[y*stride+x]=v;
                        expected.extend_from_slice(&[v,v,v,255]);
                    }}
                }
            }
            assert_eq!(CVPixelBufferUnlockBaseAddress(&buffer,CVPixelBufferLockFlags::empty()),kCVReturnSuccess);
        }
        let bounds=Bounds{origin:Point::default(),size:size(ScaledPixels(64.),ScaledPixels(32.))};
        let mut scene=Scene::default();
        scene.insert_primitive(PaintSurface{order:0,bounds,content_mask:ContentMask{bounds},image_buffer:buffer});
        scene.finish();
        let image=renderer.render_scene_to_image(&scene,size(DevicePixels(64),DevicePixels(32))).expect("Metal surface render/readback");
        assert_eq!(image.dimensions(),(64,32));
        let actual=image.into_raw();
        fs::write(format!("{out}/nv12full-{phase}.rgba"),&actual).unwrap();
        fs::write(format!("{out}/nv12full-expected-{phase}.rgba"),&expected).unwrap();
        assert_eq!(actual.len(),expected.len());
        let max=actual.iter().zip(&expected).map(|(a,b)|a.abs_diff(*b)).max().unwrap();
        let errors=actual.iter().zip(&expected).enumerate().filter(|(i,(a,b))|a.abs_diff(**b)>if i%4==3 {0} else {2}).count();
        println!("{{\"phase\":{phase},\"pixels\":2048,\"max_channel_error\":{max},\"channel_errors\":{errors}}}");
        assert_eq!(errors,0,"NV12 phase {phase}");
    }
}
