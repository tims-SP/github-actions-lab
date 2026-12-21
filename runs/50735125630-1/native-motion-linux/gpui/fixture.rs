use gpui::{App,Bounds,Context,Render,Window,WindowBounds,WindowOptions,AnimationExt,SpringAnimation,SpringConfig,div,prelude::*,px,rgb,size};
use gpui_platform::application;
struct State{on:bool}
impl Render for State{
    fn render(&mut self,_:&mut Window,cx:&mut Context<Self>)->impl IntoElement{
        let omega=std::f32::consts::TAU/0.5;
        let cfg=SpringConfig::new(omega*omega,2.*omega,1.);
        div().id("root").size_full().flex().items_center().justify_center().bg(rgb(0x0d0d0d))
            .on_click(cx.listener(|s,_,_,cx|{s.on=!s.on;eprintln!("LAB_EVENT {}",s.on);cx.notify();}))
            .child(div().flex_none().h(px(60.)).bg(rgb(0xff0000))
                .with_spring("bar",SpringAnimation::new(cfg).to(if self.on{220.}else{40.}).with_epsilon(0.01),|el,w|el.w(px(w))))
    }
}
fn main(){application().run(|cx:&mut App|{
    let bounds=Bounds::centered(None,size(px(320.),px(240.)),cx);
    cx.open_window(WindowOptions{window_bounds:Some(WindowBounds::Windowed(bounds)),..Default::default()},
        |_,cx|cx.new(|_|State{on:false})).unwrap();cx.activate(true);
});}
