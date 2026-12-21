#![forbid(unsafe_code)]
use rune::{AppSpec,Color,Cx,El,Tx,Spring,WindowSpec,el};
struct State { on: bool }
fn init()->State {State{on:false}}
fn view(s:&State,_:&mut Cx<State>)->El {
    el().w_full().h_full().center().fill(Color{r:0.05,g:0.05,b:0.05,a:1.})
        .key("root").hit().on_press(|s:&mut State,_:&mut Tx|{s.on=!s.on;eprintln!("LAB_EVENT {}",s.on);})
        .child(el().key("bar").w(if s.on{220.}else{40.}).h(60.)
            .fill(Color{r:1.,g:0.,b:0.,a:1.}).motion(Spring::new(0.5,0.)))
}
fn main(){rune::run_windows(|_|vec![WindowSpec::new("A",AppSpec::new("Lab Native Motion",(320.,240.),init,view))]);}
