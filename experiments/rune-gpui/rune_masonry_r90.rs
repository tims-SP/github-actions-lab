mod masonry;
use masonry::*;
use rune::{el, App, AppSpec, Color, Pixels};
use rune::tooling::{HeadlessStepper,HeadlessStepperConfig};
use std::io::Write;
fn main(){
    let dir=std::path::PathBuf::from(std::env::args().nth(1).unwrap());
    let app=App::new(AppSpec::new("Masonry", (W as f32,H as f32), ||0i32, |offset:&i32,_|{
        let mut root=el().w_full().h_full().fill(Color::BLACK);
        for tile in visible(*offset){
            let p=Pixels::from_rgba(80,tile.h as u32,pixels(tile,false));
            root=root.child(el().key(format!("tile-{}",tile.id)).absolute(tile.x as f32,tile.y as f32).size(80.,tile.h as f32).pixels(&p));
        }
        root
    }));
    let mut step=HeadlessStepper::new(app,HeadlessStepperConfig::default().size(W as f32,H as f32).scale(1.).fps(60.)).unwrap();
    step.runtime_mut().set_system_reduced_motion(true);
    for (i,offset) in OFFSETS.into_iter().enumerate(){
        step.update(|s,tx|{*s=offset;tx.instant();});
        let (frame,_)=step.step_and_read_rgba().unwrap();
        let mut f=std::fs::File::create(dir.join(format!("{i}.rgba"))).unwrap();
        frame.write_raw(&mut f).unwrap();f.flush().unwrap();
        println!("stage={i} offset={offset} visible={}",visible(offset).len());
    }
    step.finish().unwrap();
}
