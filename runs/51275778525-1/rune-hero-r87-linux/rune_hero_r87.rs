use rune::{Color,Curve,Cx,Easing,El,Env,Runtime,col,el};
struct State { zoom:bool, presses:u32, tween:bool }
fn view(s:&State,_:&mut Cx<State>)->El{
    let (x,y,w,h,k)=if s.zoom {(20.,20.,300.,220.,"large-parent")}else{(180.,120.,80.,60.,"small-parent")};
    let tile=el().key("tile").matched("hero").size(w,h).fill(Color::BLACK).on_press(|s:&mut State|{s.zoom=!s.zoom;s.presses+=1;});
    let tile=if s.tween {tile.matched_motion(Curve::tween(0.24,Easing::EASE_IN_OUT))} else {tile};
    col().w_full().h_full().child(el().key(k).absolute(x,y).size(w,h).child(tile))
}
fn sample(rt:&Runtime<State>,hz:u32,scenario:&str,step:u32)->[f32;4]{
    let r=rt.presented("tile").expect("tile presented").0;
    println!("{{\"hz\":{hz},\"scenario\":\"{scenario}\",\"step\":{step},\"presses\":{},\"zoom\":{},\"rect\":{:?}}}",rt.state.presses,rt.state.zoom,r);
    assert!(r.iter().all(|x|x.is_finite()));r
}
fn close(a:[f32;4],b:[f32;4],tol:f32)->bool{a.iter().zip(b).all(|(x,y)|(*x-y).abs()<=tol)}
fn trigger(rt:&mut Runtime<State>,input:&str){
    if input=="pointer" {
        let [x,y,w,h]=rt.presented("tile").expect("target presented").0;
        let (px,py)=(x+w/2.,y+h/2.);
        println!("POINTER target={:?} centre=({px},{py})",[x,y,w,h]);
        rt.pointer_move(px,py);
        rt.pointer_down(px,py);
        println!("AFTER_DOWN presses={} rect={:?}",rt.state.presses,rt.presented("tile").map(|v|v.0));
        rt.pointer_up(px,py);
        println!("AFTER_UP presses={} rect={:?}",rt.state.presses,rt.presented("tile").map(|v|v.0));
    } else {rt.update(|s,_|{s.zoom=!s.zoom;s.presses+=1;});}
}
fn main(){
    let args:Vec<String>=std::env::args().collect();
    assert_eq!(args.len(),5,"usage: rune-hero HZ SCENARIO CURVE INPUT");
    let hz:u32=args[1].parse().unwrap(); let scenario=args[2].as_str(); let curve=args[3].as_str(); let input=args[4].as_str();
    assert!([60,120].contains(&hz)); assert!(["roundtrip","reverse-midflight"].contains(&scenario));
    assert!(["tween","default"].contains(&curve)); assert!(["pointer","update"].contains(&input));
    println!("CASE {hz} {scenario} {curve} {input}");
            let dt=1./f64::from(hz);
            let mut rt=Runtime::new(State{zoom:false,presses:0,tween:curve=="tween"},view,(360.,260.),Env::new(true,1.));
            rt.set_system_reduced_motion(false);
            rt.frame(0.);
            let initial=sample(&rt,hz,scenario,0);
            assert!(close(initial,[180.,120.,80.,60.],1.),"initial endpoint");
            trigger(&mut rt,input);
            rt.frame(0.); // Drain queued input without advancing animation time.
            assert_eq!(rt.state.presses,1,"opening event not dispatched after frame");
            let first=sample(&rt,hz,scenario,1);
            assert!(close(first,initial,8.),"opening discontinuity");
            let n=if scenario=="roundtrip"{hz}else{hz/10};
            let mut mid=false;
            for f in 1..=n {
                rt.frame(dt);
                let r=sample(&rt,hz,scenario,1+f);
                mid |= r[2]>85.&&r[2]<295.;
            }
            assert!(mid,"no intermediate geometry");
            let before=rt.presented("tile").unwrap().0;
            if scenario=="roundtrip"{assert!(close(before,[20.,20.,300.,220.],1.),"expanded endpoint");}
            trigger(&mut rt,input);
            rt.frame(0.); // Drain queued input without settling the current motion.
            assert_eq!(rt.state.presses,2,"closing event not dispatched after frame");
            let reverse=sample(&rt,hz,scenario,n+2);
            let continuous=close(reverse,before,8.);
            println!("REVERSAL before={before:?} after={reverse:?} max_delta={}",before.iter().zip(reverse).map(|(x,y)|(*x-y).abs()).fold(0.,f32::max));
            for f in 1..=hz {
                rt.frame(dt);
                sample(&rt,hz,scenario,n+2+f);
            }
            let end=rt.presented("tile").unwrap().0;
            assert!(close(end,initial,1.),"return endpoint");
            assert!(continuous,"closing discontinuity");
            println!("PASS {hz} {scenario} {curve} {input}");
}