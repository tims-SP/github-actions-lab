use rune::{Color,Curve,Cx,Easing,El,Env,Runtime,col,el};
struct State { zoom:bool, presses:u32 }
fn view(s:&State,_:&mut Cx<State>)->El{
    let (x,y,w,h,k)=if s.zoom {(20.,20.,300.,220.,"large-parent")}else{(180.,120.,80.,60.,"small-parent")};
    col().w_full().h_full().child(el().key(k).absolute(x,y).size(w,h).child(
        el().key("tile").matched("hero").matched_motion(Curve::tween(0.24,Easing::EASE_IN_OUT))
            .size(w,h).fill(Color::BLACK).on_press(|s:&mut State|{s.zoom=!s.zoom;s.presses+=1;})
    ))
}
fn sample(rt:&Runtime<State>,hz:u32,scenario:&str,step:u32)->[f32;4]{
    let r=rt.presented("tile").expect("tile presented").0;
    println!("{{\"hz\":{hz},\"scenario\":\"{scenario}\",\"step\":{step},\"presses\":{},\"zoom\":{},\"rect\":{:?}}}",rt.state.presses,rt.state.zoom,r);
    assert!(r.iter().all(|x|x.is_finite()));r
}
fn close(a:[f32;4],b:[f32;4],tol:f32)->bool{a.iter().zip(b).all(|(x,y)|(*x-y).abs()<=tol)}
fn main(){
    for hz in [60u32,120] {
        for scenario in ["roundtrip","reverse-midflight"] {
            let dt=1./f64::from(hz);
            let mut rt=Runtime::new(State{zoom:false,presses:0},view,(360.,260.),Env::new(true,1.));
            rt.set_system_reduced_motion(false);
            rt.frame(0.);
            let initial=sample(&rt,hz,scenario,0);
            assert!(close(initial,[180.,120.,80.,60.],1.),"initial endpoint");
            rt.click("tile");
            assert_eq!(rt.state.presses,1);
            rt.frame(0.);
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
            rt.click("tile");
            assert_eq!(rt.state.presses,2);
            rt.frame(0.);
            let reverse=sample(&rt,hz,scenario,n+2);
            assert!(close(reverse,before,8.),"closing discontinuity");
            for f in 1..=hz {
                rt.frame(dt);
                sample(&rt,hz,scenario,n+2+f);
            }
            let end=rt.presented("tile").unwrap().0;
            assert!(close(end,initial,1.),"return endpoint");
            println!("PASS {hz} {scenario}");
        }
    }
}