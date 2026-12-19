// Public GPUI test window: CPU layout and draw-list production, not GPU presentation.
use gpui::{AppContext, Context, IntoElement, ParentElement, Render, Styled, TestAppContext, Window, div, px, rgb, size};
use std::time::Instant;

struct Grid { n: usize, tick: usize, all: bool }
impl Render for Grid {
    fn render(&mut self, _: &mut Window, _: &mut Context<Self>) -> impl IntoElement {
        let columns = (self.n as f64).sqrt().ceil() as usize;
        div().flex().flex_col().w_full().h_full().children(
            (0..self.n.div_ceil(columns)).map(|r| {
                div().flex().flex_none().h(px(2.)).children(
                    (r*columns..((r+1)*columns).min(self.n)).map(|i| {
                        let changed = (self.all || i == 0) && self.tick % 2 == 1;
                        div().flex_none().w(px(2.)).h(px(2.)).bg(rgb(if changed {0xe65930} else {0x3065e6}))
                    })
                )
            })
        )
    }
}
fn main() {
    let args: Vec<String> = std::env::args().collect();
    let n: usize = args[1].parse().unwrap();
    let all = args[2] == "all";
    let runs: usize = args[3].parse().unwrap();
    let start = Instant::now();
    let mut cx = TestAppContext::single();
    cx.disable_accessibility();
    let win = cx.open_window(size(px(800.), px(800.)), |_,_| Grid {n, tick:0, all});
    let handle = gpui::AnyWindowHandle::from(win);
    let draw = |cx: &mut TestAppContext| {
        handle.update(cx, |_, window, app| {
            window.refresh();
            window.draw(app).clear(app);
        }).unwrap();
    };
    draw(&mut cx);
    let init = start.elapsed().as_secs_f64()*1000.;
    let count = |cx: &mut TestAppContext| handle.update(cx, |_, w, _| w.painted_quads().len()).unwrap();
    assert!(count(&mut cx) >= n, "missing painted quads");
    for i in 0..runs+3 {
        let t = Instant::now();
        win.update(&mut cx, |s,_,cx| { s.tick += 1; cx.notify(); }).unwrap();
        draw(&mut cx);
        let ms = t.elapsed().as_secs_f64()*1000.;
        if i >= 3 { println!("{{\"frame_ms\":{ms}}}"); }
    }
    let last = count(&mut cx);
    assert!(last >= n, "missing painted quads after updates");
    println!("{{\"init_ms\":{init},\"primitives\":{last},\"nodes\":{n}}}");
}
