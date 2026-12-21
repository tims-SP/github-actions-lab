use gpui::{App,Bounds,Context,Render,Window,WindowBounds,WindowOptions,ListState,ListAlignment,list,div,prelude::*,px,rgb,size};
use gpui_platform::application;
struct List {state:ListState}
fn color(i:usize)->u32{[0xff0000,0x0000ff,0x00ff00,0xffff00,0x00ffff,0xff00ff][i%6]}
impl Render for List {
    fn render(&mut self,_:&mut Window,_:&mut Context<Self>)->impl IntoElement{
        eprintln!("LAB_TOP {}",self.state.logical_scroll_top().item_ix);
        list(self.state.clone(),move |i,_,_|{
            eprintln!("LAB_BUILD {i}");
            div().w(px(320.)).h(px([16.,24.,32.,40.,48.,56.][i%6])).flex_none().bg(rgb(color(i))).into_any_element()
        }).w(px(320.)).h(px(400.))
    }
}
fn main(){
    application().run(|cx:&mut App|{
        let bounds=Bounds::centered(None,size(px(320.),px(400.)),cx);
        cx.open_window(WindowOptions{window_bounds:Some(WindowBounds::Windowed(bounds)),..Default::default()},
            |_,cx|cx.new(|_|List{state:ListState::new(10000,ListAlignment::Top,px(400.))})).unwrap();
        cx.activate(true);
    });
}
