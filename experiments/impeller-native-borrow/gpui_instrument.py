import pathlib,sys,re
root=pathlib.Path(sys.argv[1])
p=root/'crates/gpui_wgpu/src/wgpu_renderer.rs';s=p.read_text()
needle='impl WgpuRenderer {'
assert s.count(needle)>=1
s=s.replace(needle,needle+'''
    pub fn lab_native_upload(&self)->u64 { LAB_NATIVE_UPLOAD.load(std::sync::atomic::Ordering::Relaxed) }
    pub fn lab_native_passes(&self)->u64 { LAB_NATIVE_PASSES.load(std::sync::atomic::Ordering::Relaxed) }
''',1)
needle='        if !data.is_empty() {\n            match &resources.instance_data {'
assert s.count(needle)==1
s=s.replace(needle,'        if !data.is_empty() {\n            LAB_NATIVE_UPLOAD.fetch_add(data.len() as u64,std::sync::atomic::Ordering::Relaxed);\n            match &resources.instance_data {')
s,count=re.subn(r'(?m)^([ \t]*)let mut pass = encoder\.begin_render_pass\(',lambda m:m.group(1)+'LAB_NATIVE_PASSES.fetch_add(1,std::sync::atomic::Ordering::Relaxed);\n'+m.group(0),s)
assert count>=1, count
print('INSTRUMENTED_RENDERPASS_SITES',count)
s+='\nstatic LAB_NATIVE_UPLOAD: std::sync::atomic::AtomicU64 = std::sync::atomic::AtomicU64::new(0);\nstatic LAB_NATIVE_PASSES: std::sync::atomic::AtomicU64 = std::sync::atomic::AtomicU64::new(0);\n'
p.write_text(s)
# Select the same graphics API rather than silently comparing WGPU GL with Vulkan.
p=root/'crates/gpui_wgpu/src/wgpu_context.rs';s=p.read_text()
needle='backends: wgpu::Backends::VULKAN | wgpu::Backends::GL,'
assert s.count(needle)==1
p.write_text(s.replace(needle,'backends: wgpu::Backends::VULKAN,'))
