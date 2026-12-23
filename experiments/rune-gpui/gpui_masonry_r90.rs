mod masonry;
use masonry::*;
use gpui::{AppContext,Context,IntoElement,Render,Styled,Window,HeadlessAppContext,ParentElement,RenderImage,div,img,px,rgb,size};
use std::sync::Arc;
struct Gallery(i32);
impl Render for Gallery{
    fn render(&mut self,_:&mut Window,_:&mut Context<Self>)->impl IntoElement{
        let mut root=div().relative().overflow_hidden().size_full().bg(rgb(0));
        for tile in visible(self.0){
            let data=image::RgbaImage::from_raw(80,tile.h as u32,pixels(tile,true)).unwrap();
            let frames:smallvec::SmallVec<[image::Frame;1]>=smallvec::smallvec![image::Frame::new(data)];
            let image=Arc::new(RenderImage::new(frames));
            root=root.child(div().absolute().left(px(tile.x as f32)).top(px(tile.y as f32)).w(px(80.)).h(px(tile.h as f32)).child(img(image).size_full()));
        }
        root
    }
}
fn main(){
    let dir=std::path::PathBuf::from(std::env::args().nth(1).unwrap());
    let mut cx=HeadlessAppContext::with_platform(gpui_platform::current_platform(true).text_system(),Arc::new(()),gpui_platform::current_headless_renderer);
    let win=cx.open_window(size(px(W as f32),px(H as f32)),|_,cx|cx.new(|_|Gallery(0))).unwrap();
    // Match the Rune fixture's 1 physical pixel per logical pixel.
    cx.simulate_window_scale_factor_change(win.into(),1.0);
    for(i,offset)in OFFSETS.into_iter().enumerate(){
        win.update(&mut cx,|s,_,cx|{s.0=offset;cx.notify()}).unwrap();
        // Draw outside the typed root entity update; rendering re-enters Gallery.
        cx.update_window(win.into(),|_,w,app|{w.refresh();w.draw(app).clear(app);}).unwrap();
        let screenshot=cx.capture_screenshot(win.into()).unwrap();
        assert_eq!(screenshot.dimensions(),(W,H));
        std::fs::write(dir.join(format!("{i}.rgba")),screenshot.into_raw()).unwrap();
        println!("stage={i} offset={offset} visible={}",visible(offset).len());
    }
}
