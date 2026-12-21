#![forbid(unsafe_code)]
use rune::{AppSpec,Color,Cx,El,GrowthSpec,ScrollSpec,col,el};
struct List;
fn init()->List { List }
fn color(i:usize)->[f32;4]{[[1.,0.,0.,1.],[0.,0.,1.,1.],[0.,1.,0.,1.],[1.,1.,0.,1.],[0.,1.,1.,1.],[1.,0.,1.,1.]][i%6]}
fn view(_: &List,_:&mut Cx<List>)->El {
    col().key("scroll").size(320.,400.).scroll(ScrollSpec{stick_bottom:false}).child(
        col().key("rows").w_full().growth(GrowthSpec::default()).instant_changes().virtual_rows(
            10000,20.,|_:&List,i|format!("r{i}").into(),
            |_:&List,i|{let [r,g,b,a]=color(i);eprintln!("LAB_BUILD {i}");el().w_full().h(20.).fill(Color{r,g,b,a}).instant_changes()}
        ).virtual_rows_version(0u32).on_visible_rows(|_:&mut List,r|{eprintln!("LAB_VISIBLE {} {}",r.start,r.end);false})
    )
}
fn main(){
    rune::run_windows(|_|vec![rune::WindowSpec::new("A",AppSpec::new("Lab Native List",(320.,400.),init,view))]);
}
