// Public Entity::cached, no Window::refresh during timed updates.
// CPU draw-list correctness gate; not GPU pixel parity.
use gpui::{AppContext, Context, Entity, IntoElement, ParentElement, Render, Styled, TestAppContext, Window, div, px, rgb, size};
use std::time::Instant;
use std::sync::atomic::{AtomicUsize, Ordering};
static CELL_RENDERS: AtomicUsize = AtomicUsize::new(0);
struct Cell { on: bool }
impl Render for Cell {
    fn render(&mut self,_:&mut Window,_:&mut Context<Self>)->impl IntoElement {
        CELL_RENDERS.fetch_add(1,Ordering::Relaxed);
        div().size_full().bg(rgb(if self.on {0xff0000} else {0x0000ff}))
    }
}
struct Grid { cells:Vec<Entity<Cell>>, columns:usize }
impl Render for Grid {
    fn render(&mut self,_:&mut Window,_:&mut Context<Self>)->impl IntoElement {
        let style=div().flex_none().w(px(2.)).h(px(2.)).style().clone();
        div().flex().flex_col().w_full().h_full().children(self.cells.chunks(self.columns).map(|cells|{
            div().flex().flex_none().h(px(2.)).children(cells.iter().cloned().map(|cell|cell.cached(style.clone())))
        }))
    }
}
fn main(){
    let args:Vec<String>=std::env::args().collect();
    let n:usize=args[1].parse().unwrap();
    let changed=match args[2].as_str(){"single"=>1,"all"=>n,p=>(n*p.parse::<usize>().unwrap()/100).max(1)};
    let runs:usize=args[3].parse().unwrap();
    let columns=(n as f64).sqrt().ceil() as usize;
    let start=Instant::now();
    let mut cx=TestAppContext::single();
    cx.disable_accessibility();
    let win=cx.open_window(size(px(800.),px(800.)),|_,cx|{
        Grid{cells:(0..n).map(|_|cx.new(|_|Cell{on:false})).collect(),columns}
    });
    let handle=gpui::AnyWindowHandle::from(win);
    let draw=|cx:&mut TestAppContext|handle.update(cx,|_,w,app|w.draw(app).clear(app)).unwrap();
    draw(&mut cx);
    let init=start.elapsed().as_secs_f64()*1000.;
    let check=|cx:&mut TestAppContext,on:bool|{
        handle.update(cx,|_,w,_|{
            let quads=w.painted_quads();
            let mut seen=vec![false;n];
            let scale=w.scale_factor();
            for q in &quads{
                let x=q.bounds.origin.x.0/scale;let y=q.bounds.origin.y.0/scale;
                if (q.bounds.size.width.0/scale-2.).abs()>0.01 || (q.bounds.size.height.0/scale-2.).abs()>0.01{continue}
                assert!((x/2.-(x/2.).round()).abs()<0.01 && (y/2.-(y/2.).round()).abs()<0.01 && x>=0. && y>=0.);
                let col=(x/2.).round() as usize;let row=(y/2.).round() as usize;
                assert!(col<columns);
                let i=row*columns+col;
                assert!(i<n && !seen[i],"duplicate or out of range cell {i}");
                let expected:gpui::Background=gpui::Hsla::from(rgb(if on && i<changed{0xff0000}else{0x0000ff})).into();
                assert_eq!(q.background,expected,"wrong color at {i}");
                seen[i]=true;
            }
            assert!(seen.iter().all(|x|*x),"missing cells");
            quads.len()
        }).unwrap()
    };
    check(&mut cx,false);
    let warm=if n==100000{1}else{3};
    for i in 0..(runs+warm){
        let on=i%2==0;
        CELL_RENDERS.store(0,Ordering::Relaxed);
        let t=Instant::now();
        win.update(&mut cx,|s,_,cx|{
            for cell in s.cells.iter().take(changed){
                cell.update(cx,|cell,cx|{cell.on=on;cx.notify();});
            }
        }).unwrap();
        draw(&mut cx);
        let ms=t.elapsed().as_secs_f64()*1000.;
        if i==0 || i==warm || i+1==runs+warm {check(&mut cx,on);}
        if i==0 || i==warm || i+1==runs+warm {eprintln!("update={i} cell_renders={} requested_changes={changed}",CELL_RENDERS.load(Ordering::Relaxed));}
        if i>=warm{println!("{{\"frame_ms\":{ms}}}");}
    }
    let last=check(&mut cx,(runs+warm-1)%2==0);
    println!("{{\"init_ms\":{init},\"primitives\":{last},\"nodes\":{n},\"correctness\":\"geometry_and_color\"}}");
}
