from pathlib import Path
import sys
root=Path(sys.argv[1])
def replace(p,a,b):
    t=p.read_text(); n=t.count(a); assert n==1,(str(p),a,n);p.write_text(t.replace(a,b,1))
a=root/'crates/gpui_wgpu/src/wgpu_atlas.rs'
replace(a,'        let data = self\n            .storage\n            .get(id)', '        LAB_ATLAS_STAGING_BYTES.fetch_add(bytes.len() as u64, std::sync::atomic::Ordering::Relaxed);\n        let data = self\n            .storage\n            .get(id)')
replace(a,'            self.queue.write_texture(', '            LAB_ATLAS_UPLOAD_BYTES.fetch_add(upload.data.len() as u64, std::sync::atomic::Ordering::Relaxed);\n            LAB_ATLAS_UPLOAD_CALLS.fetch_add(1, std::sync::atomic::Ordering::Relaxed);\n            self.queue.write_texture(')
with a.open('a') as f:
 for name in ['LAB_ATLAS_STAGING_BYTES','LAB_ATLAS_UPLOAD_BYTES','LAB_ATLAS_UPLOAD_CALLS']:
  f.write('\npub static '+name+': std::sync::atomic::AtomicU64 = std::sync::atomic::AtomicU64::new(0);\n')
p=root/'crates/gpui_wgpu/src/wgpu_renderer.rs'
replace(p,'impl WgpuHeadlessRenderer {\n','''impl WgpuHeadlessRenderer {
    pub fn lab_wait(&mut self) -> anyhow::Result<()> {
        self.context.device.poll(wgpu::PollType::Wait {submission_index: None, timeout: Some(std::time::Duration::from_secs(30))})?;
        self.check_gpu_errors()
    }
    pub fn lab_adapter(&self) -> String { format!("{:?}", self.context.adapter.get_info()) }
    pub fn lab_counters(&self) -> [u64; 4] {
        use std::sync::atomic::Ordering::Relaxed;
        [crate::LAB_ATLAS_STAGING_BYTES.load(Relaxed), crate::LAB_ATLAS_UPLOAD_BYTES.load(Relaxed),
         crate::LAB_ATLAS_UPLOAD_CALLS.load(Relaxed), LAB_BUFFER_UPLOAD_BYTES.load(Relaxed)]
    }
''')
replace(p,'        self.resources.queue.write_buffer(\n            &self.resources.globals_buffer,','        LAB_BUFFER_UPLOAD_BYTES.fetch_add(std::mem::size_of::<GammaParams>() as u64,std::sync::atomic::Ordering::Relaxed);\n        self.resources.queue.write_buffer(\n            &self.resources.globals_buffer,')
replace(p,'        self.resources().queue.write_buffer(\n            &self.resources().globals_buffer,','        LAB_BUFFER_UPLOAD_BYTES.fetch_add(std::mem::size_of::<GlobalParams>() as u64,std::sync::atomic::Ordering::Relaxed);\n        self.resources().queue.write_buffer(\n            &self.resources().globals_buffer,')
replace(p,'        if !data.is_empty() {\n            match &resources.instance_data {','        if !data.is_empty() {\n            LAB_BUFFER_UPLOAD_BYTES.fetch_add(data.len() as u64,std::sync::atomic::Ordering::Relaxed);\n            match &resources.instance_data {')
with p.open('a') as f:f.write('\nstatic LAB_BUFFER_UPLOAD_BYTES: std::sync::atomic::AtomicU64 = std::sync::atomic::AtomicU64::new(0);\n')
print('Instrumentation installed: lab-only counters and wait; no change to rendering algorithm.')
