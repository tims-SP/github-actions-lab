use rune::text::TextSystem;
use rune::tok::{Family,TextStyle};
use std::{rc::Rc,time::Instant,hint::black_box};
fn corpus(lang:&str)->&'static str {
    match lang {
        "ascii"=>"ABC xyz 012",
        "rtl"=>"אבגדה",
        "bidi"=>"ABC אבג XYZ",
        "rtl_mixed"=>"אבג ABCD דהו",
        "rtl_arabic"=>"مرحبا",
        "combining"=>"e\u{301} X",
        "emoji"=>"A 👩‍💻 Z",
        "cjk"=>"中文 日本語 한국어",
        _=>panic!("unknown corpus")
    }
}
fn main() {
    use rune::text::{Cursor,Affinity};
    let args:Vec<_>=std::env::args().collect();
    let s=corpus(&args[1]);
    let mut ts=TextSystem::new(&[include_bytes!("font.ttf")],("Inter","Inter"));
    ts.set_respect_user_font_smoothing(false);
    let style=TextStyle::new(24.,400.).family(Family::Named("Inter"));
    let a=ts.layout_rich(s,&[],style,1.,None);
    let width=a.width();
    assert!(width.is_finite()&&width>0.&&width<4096.&&a.len()==1);
    println!("{{\"width\":{},\"len\":{}}}",width,s.len());
    let first=Cursor::from_byte_index(&a,0,Affinity::Downstream).geometry(&a,1.);
    let y=(first.y0+first.y1)/2.;
    assert!(y.is_finite()&&first.y1>first.y0);
    for i in s.char_indices().map(|(i,_)|i).chain(std::iter::once(s.len())) {
        let c=Cursor::from_byte_index(&a,i,Affinity::Downstream);
        let x=c.geometry(&a,1.).x0;
        println!("{{\"byte\":{},\"snapped\":{},\"x\":{},\"hit\":{}}}",i,c.index(),x,Cursor::from_point(&a,x,y).index());
    }
    for n in 0..=(width*2.).ceil() as usize {
        let x=n as f32/2.;
        println!("{{\"scan_x\":{},\"hit\":{}}}",x,Cursor::from_point(&a,x,y).index());
    }
}
