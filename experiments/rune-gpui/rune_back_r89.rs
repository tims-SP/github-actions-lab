// Lab-only, public predictive back input and presented geometry oracle.
use rune::{App,AppSpec,BackGestureEvent,BackSwipeEdge,Color,Cx,El,Env,Runtime,col,el};
struct Nav { progress:f32, sign:f32, depth:u32, events:u32 }
fn view(s:&Nav,_:&mut Cx<Nav>)->El {
    col().key("root").w_full().h_full().child(
        el().key("page").absolute(100.+s.sign*s.progress*80.,20.).size(120.,180.).fill(Color::WHITE)
        .on_back_gesture(|st:&mut Nav,ev,tx|{
            st.events+=1;
            tx.instant();
            match ev {
                BackGestureEvent::Started{edge,..}=>{st.sign=if edge==BackSwipeEdge::Left{1.}else{-1.};st.progress=0.;true}
                BackGestureEvent::Progressed{progress,..}=>{st.progress=progress;true}
                BackGestureEvent::Cancelled=>{st.progress=0.;true}
                BackGestureEvent::Committed=>{st.progress=0.;if st.depth>1{st.depth-=1;true}else{false}}
            }
        })
    )
}
fn verify(rt:&Runtime<Nav>,stage:&str,p:f32,sign:f32,depth:u32){
    let rect=rt.presented("page").expect("page presented").0;
    let expected=[100.+sign*p*80.,20.,120.,180.];
    println!("stage={stage} progress={} depth={} events={} rect={rect:?} expected={expected:?}",rt.state.progress,rt.state.depth,rt.state.events);
    assert!((rt.state.progress-p).abs()<0.001);
    assert_eq!(rt.state.depth,depth);
    assert!(rect.iter().zip(expected).all(|(a,b)|a.is_finite()&&(*a-b).abs()<=1.),"geometry mismatch");
}
fn main(){
    let a:Vec<_>=std::env::args().collect();assert_eq!(a.len(),4);
    let hz:u32=a[1].parse().unwrap();let scenario=&a[2];let side=&a[3];
    assert!([60,120].contains(&hz));assert!(["cancel","commit"].contains(&scenario.as_str()));assert!(["left","right"].contains(&side.as_str()));
    let (edge,sign)=if side=="left"{(BackSwipeEdge::Left,1.)}else{(BackSwipeEdge::Right,-1.)};
    let spec=AppSpec::new("Lab back gesture",(360.,260.),||Nav{progress:0.,sign:1.,depth:2,events:0},view);
    let mut rt=App::new(spec).headless_runtime((360.,260.),Env::default());
    rt.set_system_reduced_motion(false);rt.frame(0.);
    verify(&rt,"initial",0.,sign,2);
    assert!(rt.back_gesture(BackGestureEvent::Started{touch_y:80.,edge}));rt.frame(0.);
    verify(&rt,"started",0.,sign,2);
    for (i,p) in [0.1,0.25,0.55,0.85,0.4,0.7].into_iter().enumerate(){
        assert!(rt.back_gesture(BackGestureEvent::Progressed{progress:p,touch_y:80.,edge}));
        rt.frame(0.);
        verify(&rt,&format!("progress{i}"),p,sign,2);
        rt.frame(1./f64::from(hz));
        verify(&rt,&format!("next{i}"),p,sign,2);
    }
    if scenario=="cancel" {assert!(rt.back_gesture(BackGestureEvent::Cancelled));}
    else {assert!(rt.back_gesture(BackGestureEvent::Committed));}
    rt.frame(0.);verify(&rt,"end",0.,sign,if scenario=="cancel"{2}else{1});
    assert_eq!(rt.state.events,8);
    if scenario=="commit" {
        assert!(!rt.back_gesture(BackGestureEvent::Committed),"root must decline");
        rt.frame(0.);verify(&rt,"root-fallback",0.,sign,1);
    }
    println!("PASS {hz} {scenario} {side}");
}
