use gpui::*;
use gpui_wgpu::CosmicTextSystem;
use std::{fs, path::PathBuf, borrow::Cow};
use serde_json::json;

#[derive(Default)]
struct Capture { inserts: usize, pixels: Vec<u8> }
impl AtlasBackend for Capture {
    fn insert(&mut self, kind: AtlasTextureKind, size: Size<DevicePixels>, bytes: &[u8]) -> Result<AtlasTile> {
        self.inserts += 1;
        self.pixels = bytes.to_vec(); // fixture capture, not an assertion of zero-copy
        Ok(AtlasTile { texture_id: AtlasTextureId { index: 1, kind }, tile_id: TileId(1), padding: 0,
            bounds: Bounds { origin: point(DevicePixels(0), DevicePixels(0)), size } })
    }
    fn remove(&mut self, _: AtlasTile) {}
}
fn main() -> Result<()> {
    let out = PathBuf::from(std::env::args().nth(1).expect("output directory"));
    fs::create_dir_all(&out)?;
    let text = CosmicTextSystem::new_without_system_fonts("DejaVu Sans");
    text.add_fonts(vec![Cow::Owned(fs::read("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf")?)])?;
    let font_id = text.font_id(&font("DejaVu Sans"))?;
    let layout = text.layout_line("A", px(24.), &[FontRun { len: 1, font_id }]);
    let glyph = &layout.runs[0].glyphs[0];
    let glyph_id = glyph.id;
    let params = RenderGlyphParams { font_id: layout.runs[0].font_id, glyph_id, font_size: px(24.),
        subpixel_variant: point(0u8,0u8), scale_factor: 1.0, is_emoji: false, subpixel_rendering: false, dilation: 0 };
    let raster_bounds = text.glyph_raster_bounds(&params)?;
    let mut atlas = AtlasState::new(Capture::default());
    let mut build_calls = 0;
    let mut build = || { build_calls += 1; let (sz, pixels) = text.rasterize_glyph(&params, raster_bounds)?;
        Ok(Some((sz, Cow::Owned(pixels)))) };
    let tile1 = atlas.get_or_insert_with(params.clone().into(), &mut build)?.unwrap();
    let tile2 = atlas.get_or_insert_with(params.clone().into(), &mut build)?.unwrap();
    assert_eq!(tile1, tile2);
    assert_eq!(build_calls, 1);
    assert_eq!(atlas.backend.inserts, 1);
    let w = tile1.bounds.size.width.0;
    let h = tile1.bounds.size.height.0;
    let bytes = &atlas.backend.pixels;
    assert_eq!(bytes.len(), (w*h) as usize);
    assert!(bytes.iter().any(|&a| a>0));
    let mask = ContentMask{bounds: Bounds { origin: point(ScaledPixels(0.),ScaledPixels(0.)), size: size(ScaledPixels(128.),ScaledPixels(64.)) }};
    let mut scene = Scene::default();
    for x in [4., 64.] {
        scene.insert_primitive(MonochromeSprite { order:0, animation: SpriteAnimationId::NONE, tile:tile1,
          bounds: Bounds{origin:point(ScaledPixels(x),ScaledPixels(4.)), size:size(ScaledPixels(w as f32),ScaledPixels(h as f32))},
          content_mask:mask, color:hsla(0.,0.,1.,1.), transformation:TransformationMatrix::unit() });
    }
    let mut p=PathBuilder::fill();
    p.move_to(point(px(3.),px(3.)));
    p.curve_to(point(px(30.),px(20.)),point(px(14.),px(1.)));
    p.line_to(point(px(3.),px(30.))); p.close();
    let painted=PaintedPath::new(p.build()?,1.,ContentMask{bounds:Bounds{origin:point(px(0.),px(0.)),size:size(px(128.),px(64.))}},hsla(0.,0.,1.,1.).into());
    let mut paints=vec![]; let mut curves=vec![]; let mut tiles=vec![];
    painted.append_to(&mut paints,&mut curves,&mut tiles);
    assert!(!tiles.is_empty());
    scene.insert_primitive(painted); scene.finish();
    assert_eq!(scene.monochrome_sprites.len(),2);
    assert_eq!(scene.monochrome_sprites[0].tile,scene.monochrome_sprites[1].tile);
    let batches: Vec<String> = scene.batches().map(|b| b.label()).collect();
    fs::write(out.join("mask.a8"),bytes)?;
    fs::write(out.join("size.txt"),format!("{} {}\n",w,h))?;
    fs::write(out.join("gpui.json"),serde_json::to_string_pretty(&json!({"kind":"actual pinned GPUI CosmicTextSystem and Scene/AtlasState, synthetic sprite geometry","font":"DejaVu Sans", "width":w,"height":h,"glyph_id":glyph_id.0,"atlas_build_calls":build_calls,"atlas_inserts":atlas.backend.inserts,"sprites":scene.monochrome_sprites.len(),"path_tiles":tiles.len(),"path_curves":curves.len(),"batches":batches}))?)?;
    println!("GPUI fixture: {}x{}, {} bytes, build_calls={}, path tiles={}",w,h,bytes.len(),build_calls,tiles.len());
    Ok(())
}
