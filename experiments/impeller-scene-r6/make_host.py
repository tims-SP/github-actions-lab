import pathlib,sys
src,inc,dst=map(pathlib.Path,sys.argv[1:4]);s=src.read_text()
def edit(a,b):
 global s
 assert s.count(a)==1,(a,s.count(a))
 s=s.replace(a,b)
edit("static VkBuffer producer_buffer=VK_NULL_HANDLE;","static VkBuffer producer_buffer=VK_NULL_HANDLE;\nstatic std::vector<VkBuffer> active_scene_buffers;\nstatic std::mutex scene_buffer_mutex;")
edit("if(producer_buffer&&b[i]==producer_buffer)borrowed_binds++;","{std::lock_guard<std::mutex> guard(scene_buffer_mutex);if(std::find(active_scene_buffers.begin(),active_scene_buffers.end(),b[i])!=active_scene_buffers.end())borrowed_binds++;}")
# Instrument physical atlas-sized sampled images separately from logical page IDs.
edit("static PFN_vkCreateImageView real_create_view=nullptr;", """static PFN_vkCreateImageView real_create_view=nullptr;
static PFN_vkCreateImage real_atlas_create=nullptr;static PFN_vkDestroyImage real_atlas_destroy=nullptr;
static std::unordered_map<VkImage,bool> atlas_images;
static uint64_t atlas_created=0,atlas_destroyed=0,atlas_peak=0;
static VKAPI_ATTR VkResult VKAPI_CALL TraceAtlasCreate(VkDevice d,const VkImageCreateInfo*i,const VkAllocationCallbacks*a,VkImage*v){auto r=real_atlas_create(d,i,a,v);if(r==VK_SUCCESS&&i->extent.width==1024&&i->extent.height==1024&&(i->format==VK_FORMAT_R8_UNORM||i->format==VK_FORMAT_B8G8R8A8_UNORM)&&(i->usage&VK_IMAGE_USAGE_SAMPLED_BIT)){std::lock_guard<std::mutex>g(trace_mutex);atlas_images[*v]=true;atlas_created++;atlas_peak=std::max(atlas_peak,uint64_t(atlas_images.size()));}return r;}
static VKAPI_ATTR void VKAPI_CALL TraceAtlasDestroy(VkDevice d,VkImage v,const VkAllocationCallbacks*a){{std::lock_guard<std::mutex>g(trace_mutex);if(atlas_images.erase(v))atlas_destroyed++;}real_atlas_destroy(d,v,a);}
extern "C" __attribute__((visibility("default"))) uint64_t cavetto_atlas_image_trace(int k){std::lock_guard<std::mutex>g(trace_mutex);switch(k){case 0:return atlas_created;case 1:return atlas_destroyed;case 2:return atlas_images.size();case 3:return atlas_peak;default:abort();}}
""")
edit(" TRACE(vkCreateImageView,real_create_view,TraceView)", " TRACE(vkCreateImage,real_atlas_create,TraceAtlasCreate)\n TRACE(vkDestroyImage,real_atlas_destroy,TraceAtlasDestroy)\n TRACE(vkCreateImageView,real_create_view,TraceView)")
edit("struct Host {","static void DestroyResources(VkDevice device);\nstruct Host {")
edit("if(producer_buffer)vkDestroyBuffer(device,producer_buffer,nullptr);if(producer_memory)vkFreeMemory(device,producer_memory,nullptr);","DestroyResources(device);")
edit("static Host* gpu_host=nullptr;","static Host* gpu_host=nullptr;\n"+inc.read_text())
edit('const bool needs_input_attachment=!strcmp(getenv("DRAW_MODE"),"raw_direct");','const bool needs_input_attachment=true;')
edit('direct_mode=!strcmp(mode,"raw_direct");bool borrow=direct_mode||!strcmp(mode,"raw_borrow");host.InitProducer(n,borrow);','direct_mode=true;host.InitProducer(n,false);')
dst.write_text(s)

