use gpui::{font,px,TextRun,TextSystem,WindowTextSystem,SharedString};
use gpui_wgpu::CosmicTextSystem;
use std::{sync::Arc,borrow::Cow,time::Instant,hint::black_box};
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
    let system=Arc::new(TextSystem::new(Arc::new(CosmicTextSystem::new("Inter"))));
    system.add_fonts(vec![Cow::Borrowed(include_bytes!("font.ttf").as_slice())]).unwrap();
    let ts=WindowTextSystem::new(system);
    let text:SharedString=corpus(lang).into();
    let mk=|s:&str|TextRun{len:s.len(),font:font("Inter"),color:gpui::black(),background_color:None,underline:None,strikethrough:None};
    let r=mk(text.as_ref());
    let a=ts.layout_line(text.clone(),px(14.),std::slice::from_ref(&r),None);
    let b=ts.layout_line(text.clone(),px(14.),std::slice::from_ref(&r),None);
    assert!(Arc::ptr_eq(&a,&b),"warm cache not reused");
    let width=a.width.as_f32();
    assert!(width.is_finite()&&width>0.);
    let glyphs=a.runs.iter().map(|r|r.glyphs.len()).sum::<usize>();
    assert!(glyphs>0);
    let missing=a.runs.iter().flat_map(|r|r.glyphs.iter()).filter(|g|g.id.0==0).count();
    for step in 0..runs+3 {
        let inputs:Vec<SharedString>=(0..32).map(|i|if mode=="warm"{text.clone()}else{format!("{:06} {}",step*32+i,corpus(lang)).into()}).collect();
        let styles:Vec<_>=inputs.iter().map(|s|mk(s.as_ref())).collect();
        let t=Instant::now();
        for (s,r) in inputs.iter().zip(&styles) {
            let l=ts.layout_line(s.clone(),px(14.),std::slice::from_ref(r),None);
            black_box(l);
        }
        let us=t.elapsed().as_secs_f64()*1e6/32.;
        if step>=3 {println!("{{\"us_per_line\":{us}}}");}
    }
    println!("{{\"width\":{width},\"glyphs\":{glyphs},\"missing_glyph_id_zero\":{missing},\"cache_reused\":true}}");
}
