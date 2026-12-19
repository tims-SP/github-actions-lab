// Public Rune Runtime: CPU layout and draw-list production, not GPU presentation.
use rune::{Color, Cx, El, Env, Runtime, col, el, row};
use std::time::Instant;

struct Grid { n: usize, tick: usize, all: bool }
fn view(s: &Grid, _: &mut Cx<Grid>) -> El {
    let columns = (s.n as f64).sqrt().ceil() as usize;
    col().w_full().h_full().children(
        (0..s.n.div_ceil(columns)).map(|r| {
            row().h(2.).children(
                (r*columns..((r+1)*columns).min(s.n)).map(|i| {
                    let changed = (s.all || i == 0) && s.tick % 2 == 1;
                    let (r,g,b) = if changed {(230.,89.,48.)} else {(48.,101.,230.)};
                    el().w(2.).h(2.).fill(Color { r:r/255., g:g/255., b:b/255., a:1. })
                })
            )
        })
    )
}
fn main() {
    let args: Vec<String> = std::env::args().collect();
    let n: usize = args[1].parse().unwrap();
    let all = args[2] == "all";
    let runs: usize = args[3].parse().unwrap();
    let start = Instant::now();
    let mut rt = Runtime::new(Grid {n,tick:0,all},view,(800.,800.),Env::new(true,1.));
    rt.frame(0.);
    let init = start.elapsed().as_secs_f64()*1000.;
    assert!(rt.instances().len() >= n,"missing initial instances");
    for i in 0..runs+3 {
        let t = Instant::now();
        rt.state.tick += 1;
        rt.invalidate();
        rt.frame(1./60.);
        let ms = t.elapsed().as_secs_f64()*1000.;
        if i >= 3 { println!("{{\"frame_ms\":{ms}}}"); }
    }
    let last = rt.instances().len();
    assert!(last >= n,"missing instances after updates");
    println!("{{\"init_ms\":{init},\"primitives\":{last},\"nodes\":{n}}}");
}
