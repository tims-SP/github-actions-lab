use gpui::{font,px,TextRun,TextSystem,WindowTextSystem,SharedString};
use gpui_wgpu::CosmicTextSystem;
use std::{sync::Arc,borrow::Cow,time::Instant,hint::black_box};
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
    let args:Vec<_>=std::env::args().collect();
    let s=corpus(&args[1]);
    let system=Arc::new(TextSystem::new(Arc::new(CosmicTextSystem::new("Inter"))));
    system.add_fonts(vec![Cow::Borrowed(include_bytes!("font.ttf").as_slice())]).unwrap();
    let ts=WindowTextSystem::new(system);
    let text:SharedString=s.into();
    let r=TextRun{len:s.len(),font:font("Inter"),color:gpui::black(),background_color:None,underline:None,strikethrough:None};
    let a=ts.layout_line(text,px(24.),std::slice::from_ref(&r),None);
    let width=a.width.as_f32();
    assert!(width.is_finite()&&width>0.&&width<4096.);
    println!("{{\"width\":{},\"len\":{}}}",width,s.len());
    for i in s.char_indices().map(|(i,_)|i).chain(std::iter::once(s.len())) {
        let x=a.x_for_index(i);
        println!("{{\"byte\":{},\"x\":{},\"hit\":{}}}",i,x.as_f32(),a.closest_index_for_x(x));
    }
    for n in 0..=(width*2.).ceil() as usize {
        let x=n as f32/2.;
        println!("{{\"scan_x\":{},\"hit\":{}}}",x,a.closest_index_for_x(px(x)));
    }
    for (ri,run) in a.runs.iter().enumerate() {
        for glyph in &run.glyphs {
            println!("{{\"run\":{},\"glyph\":{},\"index\":{},\"x\":{}}}",ri,glyph.id.0,glyph.index,glyph.position.x.as_f32());
        }
    }
}
