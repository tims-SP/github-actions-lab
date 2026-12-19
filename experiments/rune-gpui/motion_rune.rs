use rune::{Color,Cx,El,Env,Runtime,Spring,col,el};
use std::time::Instant;
fn target(f:usize,hz:usize,mode:&str)->f32{if mode=="retarget" && f>=hz/4 {40.} else {100.}}
fn color(i:usize)->u32{if i%2==0{0xff0000}else{0x0000ff}}

struct Demo{n:usize,target:f32}
fn view(s:&Demo,_:&mut Cx<Demo>)->El{
 col().w_full().h_full().children((0..s.n).map(|i|{
  let c=color(i);let r=((c>>16)&255) as f32/255.;let b=(c&255) as f32/255.;
  el().key(format!("r{i}")).w(s.target).h(2.).fill(Color{r,g:0.,b,a:1.}).motion(Spring::new(0.5,0.))
 }))
}
fn main(){
 let a:Vec<_>=std::env::args().collect();let n:usize=a[1].parse().unwrap();let hz:usize=a[2].parse().unwrap();let mode=&a[3];
 let mut rt=Runtime::new(Demo{n,target:20.},view,(160.,2.*n as f32),Env::new(true,1.));
 let check=|rt:&Runtime<Demo>|{
  let mut widths=vec![f32::NAN;n];
  for q in rt.instances(){
   let [x,y,w,h]=q.rect;if (h-2.).abs()>0.1||y<0.||y>=2.*n as f32{continue}
   let i=(y/2.).round() as usize;assert!(x.abs()<0.1&&(y-2.*i as f32).abs()<0.1);
   let c=color(i);let want=[((c>>16)&255) as f32/255.,0.,(c&255) as f32/255.,1.];
   assert!(q.fill.iter().zip(want).all(|(a,b)|(*a-b).abs()<0.02));
   assert!(widths[i].is_nan());widths[i]=w;
  }
  assert!(widths.iter().all(|x|x.is_finite()&&(*x-widths[0]).abs()<0.1));widths[0]
 };
 rt.frame(0.);assert!((check(&rt)-20.).abs()<0.1);
 let mut last=20.;
 for f in 0..=hz*2{
  let goal=target(f,hz,mode);
  let t=Instant::now();
  let dt=if f==0{0.}else{1.0/hz as f64};
  if goal!=last{
   // The input event happens at t=f/hz, not at the preceding sample.
   // Advance the old target first, then commit the new target at the same time.
   // Use documented frame/update APIs only; the event frame costs two passes.
   if dt>0.{rt.frame(dt);}
   rt.update(|s,_|s.target=goal);last=goal;
   rt.frame(0.);
  }else{rt.frame(dt);}
  let ms=t.elapsed().as_secs_f64()*1000.;
  let width=check(&rt);
  println!("{{\"frame\":{f},\"width\":{width},\"frame_ms\":{ms},\"target\":{goal}}}");
 }
}
