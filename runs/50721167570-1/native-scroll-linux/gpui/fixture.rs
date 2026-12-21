use gpui::{App,Bounds,Context,Render,Window,WindowBounds,WindowOptions,UniformListScrollHandle,uniform_list,div,prelude::*,px,rgb,size};
use gpui_platform::application;
struct List {scroll:UniformListScrollHandle}
fn color(i:usize)->u32{[0xff0000,0x0000ff,0x00ff00,0xffff00,0x00ffff,0xff00ff][i%6]}
impl Render for List {
    fn render(&mut self,_:&mut Window,_:&mut Context<Self>)->impl IntoElement{
        uniform_list("rows",10000,move |range,_,_|{
            eprintln!("LAB_VISIBLE {} {}",range.start,range.end);
            range.map(|i|{eprintln!("LAB_BUILD {i}");div().w(px(320.)).h(px(20.)).flex_none().bg(rgb(color(i)))}).collect::<Vec<_>>()
        }).w(px(320.)).h(px(400.)).track_scroll(&self.scroll)
    }
}
fn main(){
    application().run(|cx:&mut App|{
        let bounds=Bounds::centered(None,size(px(320.),px(400.)),cx);
        cx.open_window(WindowOptions{window_bounds:Some(WindowBounds::Windowed(bounds)),..Default::default()},
            |_,cx|cx.new(|_|List{scroll:UniformListScrollHandle::new()})).unwrap();
        cx.activate(true);
    });
}
