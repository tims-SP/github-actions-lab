use gpui::{App, Bounds, Context, Window, WindowBounds, WindowOptions, div, prelude::*, px, rgb, size};
use gpui_platform::application;
struct State { id: &'static str, on: bool }
impl Render for State {
    fn render(&mut self, _: &mut Window, cx: &mut Context<Self>) -> impl IntoElement {
        let color=match (self.id,self.on) {
            ("A",false)=>0xff0000, ("A",true)=>0x00ff00,
            (_,false)=>0x0000ff, (_,true)=>0xffff00,
        };
        div().size_full().flex().items_center().justify_center().bg(rgb(0x000000))
            .child(div().id("toggle").w(px(100.)).h(px(80.)).bg(rgb(color))
                .on_click(cx.listener(|s, _, _, cx| {
                    s.on=!s.on; eprintln!("LAB_EVENT {} {}",s.id,s.on); cx.notify();
                })))
    }
}
fn main() {
    application().run(|cx: &mut App| {
        for id in ["A","B"] {
            let bounds=Bounds::centered(None,size(px(480.),px(440.)),cx);
            cx.open_window(WindowOptions{window_bounds:Some(WindowBounds::Windowed(bounds)),..Default::default()},
                |window,cx|{ window.set_window_title(&format!("Lab {}",id)); cx.new(|_|State{id,on:false}) }).unwrap();
        }
        cx.activate(true);
    });
}
