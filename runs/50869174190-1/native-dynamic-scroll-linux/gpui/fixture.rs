use gpui::{App,Bounds,Context,Render,Window,WindowBounds,WindowOptions,ListState,ListAlignment,list,div,prelude::*,px,rgb,size};
use gpui_platform::application;
struct List {state:ListState,expanded:bool}
fn color(i:usize)->u32{[0xff0000,0x0000ff,0x00ff00,0xffff00,0x00ffff,0xff00ff][i%6]}
impl Render for List {
    fn render(&mut self,_:&mut Window,cx:&mut Context<Self>)->impl IntoElement{
        eprintln!("LAB_TOP {}",self.state.logical_scroll_top().item_ix);
        let expanded=self.expanded;
        div().size_full().flex().flex_col().child(div().id("toggle").w(px(320.)).h(px(32.)).flex_none().bg(rgb(0x000000)).on_click(cx.listener(|s,_,_,cx|{s.expanded=!s.expanded;s.state.remeasure_items(0..10000);eprintln!("LAB_TOGGLE {}",s.expanded);cx.notify();}))).child(list(self.state.clone(),move |i,_,_|{
            eprintln!("LAB_BUILD {i}");
            let h=[16.,24.,32.,40.,48.,56.][i%6]+if expanded && (i%6==1 || i%6==4){12.}else{0.};
            div().w(px(320.)).h(px(h)).flex_none().bg(rgb(color(i))).into_any_element()
        }).w(px(320.)).h(px(400.)))
    }
}
fn main(){
    application().run(|cx:&mut App|{
        let bounds=Bounds::centered(None,size(px(320.),px(432.)),cx);
        cx.open_window(WindowOptions{window_bounds:Some(WindowBounds::Windowed(bounds)),..Default::default()},
            |_,cx|cx.new(|_|List{state:ListState::new(10000,ListAlignment::Top,px(400.)),expanded:false})).unwrap();
        cx.activate(true);
    });
}
