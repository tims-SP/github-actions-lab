import pathlib,sys
src,inc,dst=map(pathlib.Path,sys.argv[1:4]);s=src.read_text()
def edit(a,b):
 global s
 assert s.count(a)==1,(a,s.count(a))
 s=s.replace(a,b)
edit("static VkBuffer producer_buffer=VK_NULL_HANDLE;","static VkBuffer producer_buffer=VK_NULL_HANDLE;\nstatic std::vector<VkBuffer> active_scene_buffers;\nstatic std::mutex scene_buffer_mutex;")
edit("if(producer_buffer&&b[i]==producer_buffer)borrowed_binds++;","{std::lock_guard<std::mutex> guard(scene_buffer_mutex);if(std::find(active_scene_buffers.begin(),active_scene_buffers.end(),b[i])!=active_scene_buffers.end())borrowed_binds++;}")
edit("struct Host {","static void DestroyResources(VkDevice device);\nstruct Host {")
edit("if(producer_buffer)vkDestroyBuffer(device,producer_buffer,nullptr);if(producer_memory)vkFreeMemory(device,producer_memory,nullptr);","DestroyResources(device);")
edit("static Host* gpu_host=nullptr;","static Host* gpu_host=nullptr;\n"+inc.read_text())
edit('const bool needs_input_attachment=!strcmp(getenv("DRAW_MODE"),"raw_direct");','const bool needs_input_attachment=true;')
edit('direct_mode=!strcmp(mode,"raw_direct");bool borrow=direct_mode||!strcmp(mode,"raw_borrow");host.InitProducer(n,borrow);','direct_mode=true;host.InitProducer(n,false);')
dst.write_text(s)
