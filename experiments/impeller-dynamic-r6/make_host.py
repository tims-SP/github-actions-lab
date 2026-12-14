import pathlib,sys
source=pathlib.Path(sys.argv[1]);inc=pathlib.Path(sys.argv[2]);dest=pathlib.Path(sys.argv[3])
s=source.read_text()
def edit(a,b):
 global s
 assert s.count(a)==1,(a,s.count(a))
 s=s.replace(a,b)
edit('struct Host {','static void destroy_dynamic_slots(VkDevice device);\nstruct Host {')
edit('if(producer_buffer)vkDestroyBuffer(device,producer_buffer,nullptr);if(producer_memory)vkFreeMemory(device,producer_memory,nullptr);','destroy_dynamic_slots(device);')
edit('static Host* gpu_host=nullptr;','static Host* gpu_host=nullptr;\n'+inc.read_text())
edit('const bool needs_input_attachment=!strcmp(getenv("DRAW_MODE"),"raw_direct");','const bool needs_input_attachment=true;')
edit('direct_mode=!strcmp(mode,"raw_direct");bool borrow=direct_mode||!strcmp(mode,"raw_borrow");host.InitProducer(n,borrow);','direct_mode=true;host.InitProducer(n,false);')
dest.write_text(s)
