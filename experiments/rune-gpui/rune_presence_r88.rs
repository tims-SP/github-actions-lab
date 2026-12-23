// Lab-only public Runtime presence lifecycle probe. No GPU/presentation claim.
use rune::{Color,Cx,El,Env,Runtime,Spring,SpringPair,Transition,col,el};
struct State { open:bool, scale:bool }
fn view(s:&State,_:&mut Cx<State>)->El {
    let mut root=col().w_full().h_full();
    if s.open {
        let tr=if s.scale {Transition::opacity().combined(Transition::scale(0.92))} else {Transition::opacity()};
        root=root.child(el().key("panel").absolute(20.,20.).size(120.,80.).fill(Color::WHITE)
            .transition(tr.springs(SpringPair::new(Spring::new(0.24,0.0),Spring::new(0.24,0.0)))));
    }
    root
}
fn sample(rt:&Runtime<State>,stage:&str,step:u32)->Option<f32> {
    let elems=rt.elements();
    let panels:Vec<_>=elems.iter().filter(|e|e.key.as_deref()==Some("panel")).collect();
    assert!(panels.len()<=1,"duplicate keyed panel");
    let op=rt.presented("panel").map(|(rect,op)|{
        assert!(rect.iter().all(|x|x.is_finite())&&op.is_finite());
        assert!((-0.01..=1.01).contains(&op),"invalid opacity {op}");
        op
    });
    println!("stage={stage} step={step} count={} open={} opacity={op:?}",panels.len(),rt.state.open);
    op
}
fn settle(rt:&mut Runtime<State>,dt:f64,hz:u32,stage:&str)->Option<f32>{
    let mut last=None;
    for i in 0..=hz*3 {rt.frame(dt);last=sample(rt,stage,i);}
    last
}
fn main(){
    let a:Vec<_>=std::env::args().collect();assert_eq!(a.len(),4);
    let hz:u32=a[1].parse().unwrap();let scenario=&a[2];let effect=&a[3];
    assert!([60,120].contains(&hz));assert!(["complete","reenter"].contains(&scenario.as_str()));assert!(["opacity","scale"].contains(&effect.as_str()));
    let dt=1./f64::from(hz);
    let mut rt=Runtime::new(State{open:false,scale:effect=="scale"},view,(240.,180.),Env::new(true,1.));
    rt.set_system_reduced_motion(false);rt.frame(0.);
    assert!(sample(&rt,"absent",0).is_none());
    rt.update(|s,tx|{s.open=true;tx.animated();});
    let mut intermediate=false;
    for i in 0..hz {rt.frame(dt);if let Some(op)=sample(&rt,"enter",i){intermediate|=op>0.01&&op<0.99;}}
    assert!(intermediate,"no intermediate entry opacity");
    let full=settle(&mut rt,dt,hz,"entered").expect("panel must enter");
    assert!((full-1.).abs()<0.01,"entry endpoint {full}");
    rt.update(|s,tx|{s.open=false;tx.animated();});
    let mut partial=None;
    for i in 0..hz {
        rt.frame(dt);
        if let Some(op)=sample(&rt,"exit",i){
            if op>0.05&&op<0.95 {partial=Some(op);if scenario=="reenter"{break;}}
        }
    }
    assert!(partial.is_some(),"no retained intermediate exit");
    if scenario=="reenter" {
        rt.update(|s,tx|{s.open=true;tx.animated();});
        rt.frame(0.);
        println!("REENTER before={partial:?} after={:?}",sample(&rt,"reenter",0));
        let full=settle(&mut rt,dt,hz,"reentered").expect("panel must reenter");
        assert!((full-1.).abs()<0.01,"reentry endpoint {full}");
        rt.update(|s,tx|{s.open=false;tx.animated();});
    }
    assert!(settle(&mut rt,dt,hz,"removed").is_none(),"stale presented panel");
    assert!(!rt.elements().iter().any(|e|e.key.as_deref()==Some("panel")),"stale element after exit");
    println!("PASS {hz} {scenario} {effect}");
}
