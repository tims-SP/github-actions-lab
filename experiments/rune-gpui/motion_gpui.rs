use gpui::{AppContext,Context,IntoElement,ParentElement,Render,Styled,TestAppContext,Window,AnimationExt,SpringAnimation,SpringConfig,div,px,rgb,size};
use std::time::{Instant,Duration};
fn target(f:usize,hz:usize,mode:&str)->f32{if mode=="retarget" && f>=hz/4 {40.} else {100.}}
fn color(i:usize)->u32{if i%2==0{0xff0000}else{0x0000ff}}

struct Demo{n:usize,target:f32}
impl Render for Demo {
 fn render(&mut self,_:&mut Window,_:&mut Context<Self>)->impl IntoElement{
  let omega=std::f32::consts::TAU/0.5;
  let cfg=SpringConfig::new(omega*omega,2.*omega,1.);
  div().flex().flex_col().size_full().children((0..self.n).map(|i|
   div().flex_none().h(px(2.)).bg(rgb(color(i))).with_spring(i,SpringAnimation::new(cfg).to(self.target).with_epsilon(0.01),|el,w|el.w(px(w)))
  ))
 }
}
fn main(){
 let a:Vec<_>=std::env::args().collect();let n:usize=a[1].parse().unwrap();let hz:usize=a[2].parse().unwrap();let mode=&a[3];
 let mut cx=TestAppContext::single();cx.disable_accessibility();
 let win=cx.open_window(size(px(160.),px(2.*n as f32)),|_,_|Demo{n,target:20.});
 let h=gpui::AnyWindowHandle::from(win);
 let draw=|cx:&mut TestAppContext|h.update(cx,|_,w,app|{w.refresh();w.draw(app).clear(app);}).unwrap();
 let check=|cx:&mut TestAppContext|h.update(cx,|_,w,_|{
  let scale=w.scale_factor();let mut widths=vec![f32::NAN;n];
  for q in w.painted_quads(){
   let y=q.bounds.origin.y.0/scale;let ht=q.bounds.size.height.0/scale;
   if (ht-2.).abs()>0.1||y<0.||y>=2.*n as f32{continue}
   let i=(y/2.).round() as usize;
   assert!((y-2.*i as f32).abs()<0.1&&q.bounds.origin.x.0.abs()<0.1);
   let want:gpui::Background=gpui::Hsla::from(rgb(color(i))).into();
   assert_eq!(q.background,want);
   assert!(widths[i].is_nan());widths[i]=q.bounds.size.width.0/scale;
  }
  assert!(widths.iter().all(|x|x.is_finite()&&(*x-widths[0]).abs()<0.1));widths[0]
 }).unwrap();
 draw(&mut cx);assert!((check(&mut cx)-20.).abs()<0.1);
 let mut last=20.;
 for f in 0..=hz*2{
  let goal=target(f,hz,mode);
  let t=Instant::now();
  if goal!=last{win.update(&mut cx,|s,_,cx|{s.target=goal;cx.notify()}).unwrap();last=goal;}
  draw(&mut cx);
  let ms=t.elapsed().as_secs_f64()*1000.;
  let width=check(&mut cx);
  println!("{{\"frame\":{f},\"width\":{width},\"frame_ms\":{ms},\"target\":{goal}}}");
  cx.executor().advance_clock(Duration::from_secs_f64(1./hz as f64));
 }
}
