use rune::text::TextSystem;
use rune::tok::{Family,TextStyle};
use std::{rc::Rc,time::Instant,hint::black_box};
fn corpus(lang:&str)->&'static str {
    match lang {
        "latin"=>"Office affine efficient AV To typography 0123456789",
        "cjk"=>"中文排版测试 日本語かなカナ 한국어 글꼴",
        "emoji"=>"A 😀 🕸 ❤️ 👍🏽 🇯🇵 👩‍💻 Z",
        "bidi"=>"English שלום العربية 123 text",
        "combining"=>"Cafe\u{301} A\u{30A} か\u{3099} 각 각",
        _=>panic!("unknown corpus")
    }
}

fn main(){
    let a:Vec<_>=std::env::args().collect();
    let lang=&a[1];let mode=&a[2];let runs:usize=a[3].parse().unwrap();
    let mut ts=TextSystem::new(&[include_bytes!("font.ttf")],("Inter","Inter"));
    ts.set_respect_user_font_smoothing(false);
    let style=TextStyle::new(14.,400.).family(Family::Named("Inter"));
    assert_eq!(ts.resolved_family(Family::Named("Inter")).as_deref(),Some("Inter"));
    let text=corpus(lang);
    let a=ts.layout_rich(text,&[],style,1.,None);
    let b=ts.layout_rich(text,&[],style,1.,None);
    assert!(Rc::ptr_eq(&a,&b),"warm cache not reused");
    let width=a.width();
    assert!(width.is_finite()&&width>0.&&a.len()>0);
    let before=ts.shaped;
    for step in 0..runs+3 {
        let inputs:Vec<String>=(0..32).map(|i|if mode=="warm"{text.to_owned()}else{format!("{:06} {}",step*32+i,text)}).collect();
        let t=Instant::now();
        for s in &inputs{black_box(ts.layout_rich(s,&[],style,1.,None));}
        let us=t.elapsed().as_secs_f64()*1e6/32.;
        if step>=3{println!("{{\"us_per_line\":{us}}}");}
    }
    let shapes=ts.shaped.saturating_sub(before);
    if mode=="cold"{assert!(shapes as usize >= (runs+3)*32,"not all cold strings were shaped");}
    println!("{{\"width\":{width},\"lines\":{},\"shapes\":{shapes},\"cache_reused\":true}}",a.len());
}
