// Native public uniform_list and strict programmatic scroll, CPU draw-list only.
use gpui::{AppContext,Context,IntoElement,Render,Styled,TestAppContext,Window,UniformListScrollHandle,ScrollStrategy,uniform_list,div,px,rgb,size};
use std::{cell::Cell,rc::Rc,time::Instant};
fn color(i:usize)->u32{[0xff0000,0x0000ff,0x00ff00,0xffff00,0x00ffff,0xff00ff][i%6]}
struct List { n:usize, scroll:UniformListScrollHandle, builds:Rc<Cell<usize>> }
impl Render for List {
    fn render(&mut self,_:&mut Window,_:&mut Context<Self>)->impl IntoElement{
        let builds=self.builds.clone();
        uniform_list("rows",self.n,move |range,_,_| {
            builds.set(builds.get()+range.len());
            range.map(|i|div().w(px(320.)).h(px(20.)).flex_none().bg(rgb(color(i)))).collect::<Vec<_>>()
        }).w(px(320.)).h(px(400.)).track_scroll(&self.scroll)
    }
}
fn main(){
    let a:Vec<_>=std::env::args().collect();
    let n:usize=a[1].parse().unwrap();
    let runs:usize=a[2].parse().unwrap();
    let builds=Rc::new(Cell::new(0));
    let scroll=UniformListScrollHandle::new();
    let t=Instant::now();
    let mut cx=TestAppContext::single();cx.disable_accessibility();
    let win=cx.open_window(size(px(320.),px(400.)),|_,_|List{n,scroll:scroll.clone(),builds:builds.clone()});
    let handle=gpui::AnyWindowHandle::from(win);
    let draw=|cx:&mut TestAppContext|handle.update(cx,|_,w,app|{w.refresh();w.draw(app).clear(app);}).unwrap();
    draw(&mut cx);
    let init=t.elapsed().as_secs_f64()*1000.;
    let initial_builds=builds.get();
    let check=|cx:&mut TestAppContext,top:usize|{
        handle.update(cx,|_,w,_|{
            let scale=w.scale_factor();let mut seen=[false;20];
            for q in w.painted_quads(){
                let x=q.bounds.origin.x.0/scale;let y=q.bounds.origin.y.0/scale;
                if (q.bounds.size.width.0/scale-320.).abs()>0.1||(q.bounds.size.height.0/scale-20.).abs()>0.1||y< -0.1||y>=399.9{continue}
                assert!(x.abs()<0.1&&(y/20.-(y/20.).round()).abs()<0.01,"row geometry {x} {y}");
                let j=(y/20.).round() as usize;
                assert!(!seen[j],"duplicate visible row");
                let want:gpui::Background=gpui::Hsla::from(rgb(color(top+j))).into();
                assert_eq!(q.background,want,"row color mismatch top={top}, row={j}");
                seen[j]=true;
            }
            assert!(seen.iter().all(|v|*v),"missing rows at {top}: {seen:?}");
        }).unwrap()
    };
    check(&mut cx,0);
    assert!(initial_builds<200,"not bounded initial build: {initial_builds}");
    for i in 0..runs+3{
        let top=(i*7919+37)%(n-19);
        builds.set(0);
        let t=Instant::now();
        win.update(&mut cx,|s,_,cx|{s.scroll.scroll_to_item_strict(top,ScrollStrategy::Top);cx.notify();}).unwrap();
        draw(&mut cx);
        let ms=t.elapsed().as_secs_f64()*1000.;
        check(&mut cx,top);
        let b=builds.get();assert!(b<200,"unbounded row builds: {b}");
        if i>=3{println!("{{\"jump_ms\":{ms},\"top\":{top},\"row_builds\":{b},\"frames\":1}}");}
    }
    println!("{{\"init_ms\":{init},\"initial_builds\":{initial_builds},\"rows\":{n}}}");
}
