#![forbid(unsafe_code)]
use rune::{AppSpec,Color,Cx,El,GrowthSpec,ScrollSpec,Tx,col,el};
struct List { expanded: bool, version: u32 }
fn init()->List { List { expanded:false, version:0 } }
fn color(i:usize)->[f32;4]{[[1.,0.,0.,1.],[0.,0.,1.,1.],[0.,1.,0.,1.],[1.,1.,0.,1.],[0.,1.,1.,1.],[1.,0.,1.,1.]][i%6]}
fn height(i:usize,expanded:bool)->f32{let base=[16.,24.,32.,40.,48.,56.][i%6];base+if expanded && (i%6==1 || i%6==4){12.}else{0.}}
fn view(s: &List,_:&mut Cx<List>)->El {
    col().size(320.,432.).gap(0.).child(el().key("toggle").size(320.,32.).fill(Color{r:0.,g:0.,b:0.,a:1.}).hit().on_press(|s:&mut List,tx:&mut Tx|{s.expanded=!s.expanded;s.version+=1;tx.instant();eprintln!("LAB_TOGGLE {}",s.expanded);})).child(col().key("scroll").size(320.,400.).scroll(ScrollSpec{stick_bottom:false}).child(
        col().key("rows").w_full().growth(GrowthSpec::default()).instant_changes().virtual_rows(
            10000,36.,|_:&List,i|format!("r{i}").into(),
            |s:&List,i|{let [r,g,b,a]=color(i);eprintln!("LAB_BUILD {i}");el().w_full().h(height(i,s.expanded)).fill(Color{r,g,b,a}).instant_changes()}
        ).virtual_row_heights(|s:&List,i|height(i,s.expanded)).virtual_row_heights_version(s.version).virtual_rows_version(s.version).on_visible_rows(|_:&mut List,r|{eprintln!("LAB_TOP {}",r.start);eprintln!("LAB_VISIBLE {} {}",r.start,r.end);false})
    ))
}
fn main(){
    rune::run_windows(|_|vec![rune::WindowSpec::new("A",AppSpec::new("Lab Native List",(320.,432.),init,view))]);
}
