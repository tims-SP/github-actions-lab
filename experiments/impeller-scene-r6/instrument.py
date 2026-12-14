import pathlib,sys
root=pathlib.Path(sys.argv[1])
def edit(path,changes,tail):
 p=root/path;s=p.read_text()
 for old,new in changes:
  assert s.count(old)==1,(old,s.count(old))
  s=s.replace(old,new)
 p.write_text(s+tail)
edit('crates/gpui_wgpu/src/wgpu_renderer.rs',[
 ('    pub fn lab_native_upload(&self)', '    pub fn lab_path_packs(&self)->u64 { LAB_PATH_PACKS.load(std::sync::atomic::Ordering::Relaxed) }\n    pub fn lab_native_upload(&self)'),
 ('            path.append_to(&mut paint_data, &mut curve_data, &mut tile_data);','            LAB_PATH_PACKS.fetch_add(1,std::sync::atomic::Ordering::Relaxed);\n            path.append_to(&mut paint_data, &mut curve_data, &mut tile_data);')
 ],'\nstatic LAB_PATH_PACKS:std::sync::atomic::AtomicU64=std::sync::atomic::AtomicU64::new(0);\n')
edit('crates/gpui_wgpu/src/wgpu_atlas.rs',[
 ('impl WgpuAtlas {','impl WgpuAtlas {\n    pub fn lab_atlas_bytes(&self)->u64{LAB_ATLAS_BYTES.load(std::sync::atomic::Ordering::Relaxed)}\n    pub fn lab_atlas_calls(&self)->u64{LAB_ATLAS_CALLS.load(std::sync::atomic::Ordering::Relaxed)}'),
 ('            self.queue.write_texture(','            LAB_ATLAS_BYTES.fetch_add(upload.data.len() as u64,std::sync::atomic::Ordering::Relaxed);\n            LAB_ATLAS_CALLS.fetch_add(1,std::sync::atomic::Ordering::Relaxed);\n            self.queue.write_texture(')
 ],'\nstatic LAB_ATLAS_BYTES:std::sync::atomic::AtomicU64=std::sync::atomic::AtomicU64::new(0);\nstatic LAB_ATLAS_CALLS:std::sync::atomic::AtomicU64=std::sync::atomic::AtomicU64::new(0);\n')


# Lab-only identity: the retained clone prevents allocator-address reuse.
edit('crates/gpui/src/scene.rs',[
 ('impl PaintedPath {','impl PaintedPath {\n    pub fn lab_tiles_identity(&self)->usize{Rc::as_ptr(&self.tiles) as usize}')
 ], '')
