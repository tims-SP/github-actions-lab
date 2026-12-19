// Native virtual_rows and programmatic key reveal, CPU draw-list only.
use rune::{Color,Cx,El,Env,GrowthSpec,Runtime,ScrollSpec,col,el};
use std::{cell::Cell,ops::Range,time::Instant};
fn color(i:usize)->[f32;4]{[[1.,0.,0.,1.],[0.,0.,1.,1.],[0.,1.,0.,1.],[1.,1.,0.,1.],[0.,1.,1.,1.],[1.,0.,1.,1.]][i%6]}
struct List {n:usize,builds:Cell<usize>,visible:Range<usize>}
fn view(s:&List,_:&mut Cx<List>)->El{
    col().key("scroll").size(320.,400.).scroll(ScrollSpec{stick_bottom:false}).child(
        col().key("rows").w_full().growth(GrowthSpec::default()).instant_changes().virtual_rows(
            s.n,20.,|_:&List,i|format!("r{i}").into(),
            |s:&List,i|{s.builds.set(s.builds.get()+1);let [r,g,b,a]=color(i);el().w_full().h(20.).fill(Color{r,g,b,a}).instant_changes()}
        ).virtual_rows_version(0u32).on_visible_rows(|s:&mut List,r|{s.visible=r;false})
    )
}
fn settle(rt:&mut Runtime<List>)->usize{
    for i in 1..=240{if !rt.frame(1./60.){return i}}
    panic!("runtime not settled after 240 frames")
}
fn check(rt:&Runtime<List>,top:usize){
    assert_eq!(rt.state.visible,top..top+20,"visible range");
    let elements=rt.elements();
    for j in 0..20{
        let key=format!("r{}",top+j);
        let e=elements.iter().find(|e|e.key.as_deref()==Some(key.as_str())&&!e.exiting).expect("visible row missing");
        assert!(e.rect[0].abs()<0.1&&(e.rect[1]-j as f32*20.).abs()<0.1&&(e.rect[2]-320.).abs()<0.1&&(e.rect[3]-20.).abs()<0.1,"row geometry {key}: {:?}",e.rect);
    }
    let mut seen=[false;20];
    for q in rt.instances(){
        let [x,y,w,h]=q.rect;
        if (w-320.).abs()>0.1||(h-20.).abs()>0.1||y< -0.1||y>=399.9{continue}
        assert!(x.abs()<0.1&&(y/20.-(y/20.).round()).abs()<0.01,"row geometry {x} {y}");
        let j=(y/20.).round() as usize;
        assert!(!seen[j],"duplicate visible row");
        assert!(q.fill.iter().zip(color(top+j)).all(|(a,b)|(*a-b).abs()<0.02),"row color mismatch {top} {j} {:?}",q.fill);
        seen[j]=true;
    }
    assert!(seen.iter().all(|v|*v),"missing visible primitives {top}: {seen:?}");
}
fn main(){
    let a:Vec<_>=std::env::args().collect();
    let n:usize=a[1].parse().unwrap();let runs:usize=a[2].parse().unwrap();
    let t=Instant::now();
    let mut rt=Runtime::new(List{n,builds:Cell::new(0),visible:0..0},view,(320.,400.),Env::new(true,1.));
    rt.set_system_reduced_motion(true);
    settle(&mut rt);
    let init=t.elapsed().as_secs_f64()*1000.;
    let initial_builds=rt.state.builds.get();
    check(&rt,0);
    assert!(initial_builds<200,"unbounded initial builds {initial_builds}");
    for i in 0..runs+3{
        let top=(i*7919+37)%(n-19);
        rt.state.builds.set(0);
        let t=Instant::now();
        rt.update(|_,tx|{tx.scroll_key_to(format!("r{top}"),0.);});
        let frames=settle(&mut rt);
        let ms=t.elapsed().as_secs_f64()*1000.;
        check(&rt,top);
        let b=rt.state.builds.get();assert!(b<200,"unbounded row builds {b}");
        if i>=3{println!("{{\"jump_ms\":{ms},\"top\":{top},\"row_builds\":{b},\"frames\":{frames}}}");}
    }
    println!("{{\"init_ms\":{init},\"initial_builds\":{initial_builds},\"rows\":{n}}}");
}
