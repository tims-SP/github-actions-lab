#![forbid(unsafe_code)]
use rune::{AppSpec, Color, Cx, El, Tx, WindowSpec, el};
struct State { id: &'static str, on: bool }
fn init() -> State { State { id: "A", on: false } }
fn view(s: &State, _: &mut Cx<State>) -> El {
    let (r,g,b) = match (s.id,s.on) {
        ("A",false)=>(1.0,0.0,0.0), ("A",true)=>(0.0,1.0,0.0),
        (_,false)=>(0.0,0.0,1.0), (_,true)=>(1.0,1.0,0.0),
    };
    el().w_full().h_full().center()
        .fill(Color {r:0.0,g:0.0,b:0.0,a:1.0})
        .child(el().size(100.0,80.0).fill(Color {r,g,b,a:1.0})
            .key("toggle").hit().on_press(|s: &mut State, tx: &mut Tx| {
                s.on=!s.on; tx.instant(); eprintln!("LAB_EVENT {} {}",s.id,s.on);
                if s.id=="B" && s.on {
                    rune::open_window(WindowSpec::new("A",AppSpec::new("Lab A",(320.0,240.0),init,view))
                        .state(State{id:"A",on:false}));
                    eprintln!("LAB_OPEN A");
                }
            }))
}
fn main() {
    rune::run_windows(|_| vec![
        WindowSpec::new("A",AppSpec::new("Lab A",(320.0,240.0),init,view))
            .state(State{id:"A",on:false}),
        WindowSpec::new("B",AppSpec::new("Lab B",(320.0,240.0),init,view))
            .state(State{id:"B",on:false}),
    ]);
}
