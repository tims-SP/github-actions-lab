#define VK_USE_PLATFORM_XLIB_KHR
#include <vulkan/vulkan.h>
#include <X11/Xlib.h>
#include <X11/Xutil.h>
#include <EGL/egl.h>
#include <EGL/eglext.h>
#include <GLES3/gl3.h>
#include <dlfcn.h>
#include <flutter_embedder.h>
#include <algorithm>
#include <atomic>
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <mutex>
#include <queue>
#include <string>
#include <thread>
#include <vector>
#include <deque>
#include <unordered_map>
extern "C" void* cavetto_scene_build(int,int,int);
extern "C" const uint8_t* cavetto_scene_data(const void*);
extern "C" size_t cavetto_scene_bytes(const void*);
extern "C" void cavetto_scene_free(void*);
static void* scene_owner=nullptr;
static VkBuffer producer_buffer=VK_NULL_HANDLE;
static VkDeviceMemory producer_memory=VK_NULL_HANDLE;
static size_t producer_write_bytes=0;
static std::vector<VkImage> swapchain_images;
static std::atomic<uint64_t> borrowed_binds{0},swapchain_passes{0},offscreen_passes{0},gpu_copy_buffers{0},gpu_copy_images{0},gpu_blits{0},gpu_copy_buffer_images{0},direct_acquires{0},direct_presents{0};
static std::mutex trace_mutex;
static std::unordered_map<VkImageView,VkImage> imageviews;
static std::unordered_map<VkFramebuffer,bool> framebuffers;
static PFN_vkCmdBindVertexBuffers real_bind_vertex=nullptr;
static PFN_vkCreateImageView real_create_view=nullptr;
static PFN_vkDestroyImageView real_destroy_view=nullptr;
static PFN_vkCreateFramebuffer real_create_fb=nullptr;
static PFN_vkDestroyFramebuffer real_destroy_fb=nullptr;
static PFN_vkCmdBeginRenderPass real_begin_pass=nullptr;
static PFN_vkCmdCopyBuffer real_copy_buffer=nullptr;
static PFN_vkCmdCopyImage real_copy_image=nullptr;
static PFN_vkCmdBlitImage real_blit=nullptr;
static PFN_vkCmdCopyBufferToImage real_copy_buffer_image=nullptr;
static PFN_vkCmdCopyBuffer2 real_copy_buffer2=nullptr;
static PFN_vkCmdCopyImage2 real_copy_image2=nullptr;
static PFN_vkCmdBlitImage2 real_blit2=nullptr;
static PFN_vkCmdCopyBufferToImage2 real_copy_buffer_image2=nullptr;
static PFN_vkCmdCopyImageToBuffer real_copy_image_buffer=nullptr;
static PFN_vkCmdCopyImageToBuffer2 real_copy_image_buffer2=nullptr;
static PFN_vkCmdUpdateBuffer real_update_buffer=nullptr;
static PFN_vkCreateRenderPass real_create_pass=nullptr;
static std::atomic<uint64_t> repaired_depth_dependencies{0};
static std::atomic<uint64_t> gpu_readback_calls{0},gpu_update_calls{0};
static VKAPI_ATTR void VKAPI_CALL TraceBind(VkCommandBuffer c,uint32_t first,uint32_t count,const VkBuffer*b,const VkDeviceSize*o){for(uint32_t i=0;i<count;i++)if(producer_buffer&&b[i]==producer_buffer)borrowed_binds++;real_bind_vertex(c,first,count,b,o);}
static VKAPI_ATTR VkResult VKAPI_CALL TraceView(VkDevice d,const VkImageViewCreateInfo*i,const VkAllocationCallbacks*a,VkImageView*v){auto r=real_create_view(d,i,a,v);if(r==VK_SUCCESS){std::lock_guard<std::mutex>g(trace_mutex);imageviews[*v]=i->image;}return r;}
static VKAPI_ATTR void VKAPI_CALL TraceDestroyView(VkDevice d,VkImageView v,const VkAllocationCallbacks*a){{std::lock_guard<std::mutex>g(trace_mutex);imageviews.erase(v);}real_destroy_view(d,v,a);}
static VKAPI_ATTR VkResult VKAPI_CALL TraceFramebuffer(VkDevice d,const VkFramebufferCreateInfo*i,const VkAllocationCallbacks*a,VkFramebuffer*f){auto r=real_create_fb(d,i,a,f);if(r==VK_SUCCESS){std::lock_guard<std::mutex>g(trace_mutex);bool swap=false;for(uint32_t j=0;j<i->attachmentCount;j++){auto it=imageviews.find(i->pAttachments[j]);if(it!=imageviews.end()&&std::find(swapchain_images.begin(),swapchain_images.end(),it->second)!=swapchain_images.end())swap=true;}framebuffers[*f]=swap;}return r;}
static VKAPI_ATTR void VKAPI_CALL TraceDestroyFramebuffer(VkDevice d,VkFramebuffer f,const VkAllocationCallbacks*a){{std::lock_guard<std::mutex>g(trace_mutex);framebuffers.erase(f);}real_destroy_fb(d,f,a);}
static VKAPI_ATTR void VKAPI_CALL TraceBeginPass(VkCommandBuffer c,const VkRenderPassBeginInfo*i,VkSubpassContents contents){{std::lock_guard<std::mutex>g(trace_mutex);auto it=framebuffers.find(i->framebuffer);if(it==framebuffers.end()){fprintf(stderr,"TRACE_FAIL unknown framebuffer\n");abort();}if(it->second)swapchain_passes++;else offscreen_passes++;}real_begin_pass(c,i,contents);}
static VKAPI_ATTR void VKAPI_CALL TraceCopyBuffer(VkCommandBuffer c,VkBuffer s,VkBuffer d,uint32_t n,const VkBufferCopy*r){gpu_copy_buffers++;real_copy_buffer(c,s,d,n,r);}
static VKAPI_ATTR void VKAPI_CALL TraceCopyImage(VkCommandBuffer c,VkImage s,VkImageLayout sl,VkImage d,VkImageLayout dl,uint32_t n,const VkImageCopy*r){gpu_copy_images++;real_copy_image(c,s,sl,d,dl,n,r);}
static VKAPI_ATTR void VKAPI_CALL TraceBlit(VkCommandBuffer c,VkImage s,VkImageLayout sl,VkImage d,VkImageLayout dl,uint32_t n,const VkImageBlit*r,VkFilter f){gpu_blits++;real_blit(c,s,sl,d,dl,n,r,f);}
static VKAPI_ATTR void VKAPI_CALL TraceCopyBufferImage(VkCommandBuffer c,VkBuffer s,VkImage d,VkImageLayout dl,uint32_t n,const VkBufferImageCopy*r){gpu_copy_buffer_images++;real_copy_buffer_image(c,s,d,dl,n,r);}
static VKAPI_ATTR void VKAPI_CALL TraceCopyBuffer2(VkCommandBuffer c,const VkCopyBufferInfo2*i){gpu_copy_buffers++;real_copy_buffer2(c,i);}
static VKAPI_ATTR void VKAPI_CALL TraceCopyImage2(VkCommandBuffer c,const VkCopyImageInfo2*i){gpu_copy_images++;real_copy_image2(c,i);}
static VKAPI_ATTR void VKAPI_CALL TraceBlit2(VkCommandBuffer c,const VkBlitImageInfo2*i){gpu_blits++;real_blit2(c,i);}
static VKAPI_ATTR void VKAPI_CALL TraceCopyBufferImage2(VkCommandBuffer c,const VkCopyBufferToImageInfo2*i){gpu_copy_buffer_images++;real_copy_buffer_image2(c,i);}
static VKAPI_ATTR void VKAPI_CALL TraceReadback(VkCommandBuffer c,VkImage s,VkImageLayout sl,VkBuffer d,uint32_t n,const VkBufferImageCopy*r){gpu_readback_calls++;real_copy_image_buffer(c,s,sl,d,n,r);}
static VKAPI_ATTR void VKAPI_CALL TraceReadback2(VkCommandBuffer c,const VkCopyImageToBufferInfo2*i){gpu_readback_calls++;real_copy_image_buffer2(c,i);}
static VKAPI_ATTR void VKAPI_CALL TraceUpdate(VkCommandBuffer c,VkBuffer b,VkDeviceSize o,VkDeviceSize n,const void*p){gpu_update_calls++;real_update_buffer(c,b,o,n,p);}
// Impeller 3.50.3 RenderPassBuilderVK supplies color-only incoming/outgoing
// external dependencies even for depth/stencil attachments. Extend the actual
// Vulkan dependencies, not the validator, for the experimental Canvas controls.
static VKAPI_ATTR VkResult VKAPI_CALL RepairCreateRenderPass(VkDevice d,const VkRenderPassCreateInfo*i,const VkAllocationCallbacks*a,VkRenderPass*r){
 if(i->subpassCount!=1 || !i->pSubpasses[0].pDepthStencilAttachment || i->pSubpasses[0].pDepthStencilAttachment->attachment==VK_ATTACHMENT_UNUSED)return real_create_pass(d,i,a,r);
 std::vector<VkSubpassDependency> deps(i->pDependencies,i->pDependencies+i->dependencyCount);
 constexpr VkPipelineStageFlags depth_stages=VK_PIPELINE_STAGE_EARLY_FRAGMENT_TESTS_BIT|VK_PIPELINE_STAGE_LATE_FRAGMENT_TESTS_BIT;
 constexpr VkAccessFlags depth_access=VK_ACCESS_DEPTH_STENCIL_ATTACHMENT_READ_BIT|VK_ACCESS_DEPTH_STENCIL_ATTACHMENT_WRITE_BIT;
 bool incoming=false,outgoing=false;
 for(auto &dep:deps){if(dep.srcSubpass==VK_SUBPASS_EXTERNAL&&dep.dstSubpass==0){dep.srcStageMask|=depth_stages;dep.srcAccessMask|=depth_access;dep.dstStageMask|=depth_stages;dep.dstAccessMask|=depth_access;incoming=true;}if(dep.srcSubpass==0&&dep.dstSubpass==VK_SUBPASS_EXTERNAL){dep.srcStageMask|=depth_stages;dep.srcAccessMask|=depth_access;dep.dstStageMask|=depth_stages;dep.dstAccessMask|=depth_access;outgoing=true;}}
 if(!incoming||!outgoing){fprintf(stderr,"TRACE_FAIL unexpected single-subpass dependency layout\n");abort();}
 VkRenderPassCreateInfo fixed=*i;fixed.dependencyCount=deps.size();fixed.pDependencies=deps.data();repaired_depth_dependencies++;
 return real_create_pass(d,&fixed,a,r);
}
#define VKCHECK(x) do{VkResult r=(x);if(r!=VK_SUCCESS){fprintf(stderr,"VK_FAIL %s=%d\n",#x,int(r));abort();}}while(0)
#define FLCHECK(x) do{auto r=(x);if(r!=kSuccess){fprintf(stderr,"ENGINE_FAIL %s=%d\n",#x,int(r));abort();}}while(0)
static std::mutex queue_mutex;
static std::atomic<unsigned> engine_wait_idle{0},engine_device_idle{0},engine_submit_count{0},instance_lookup_count{0},device_lookup_count{0};
static PFN_vkQueueSubmit real_submit=nullptr;
static PFN_vkQueueSubmit2 real_submit2=nullptr;
static PFN_vkQueueWaitIdle real_wait_idle=nullptr;
static PFN_vkDeviceWaitIdle real_device_idle=nullptr;
static VKAPI_ATTR VkResult VKAPI_CALL LockedSubmit(VkQueue q,uint32_t n,const VkSubmitInfo* s,VkFence f){std::lock_guard<std::mutex> g(queue_mutex);engine_submit_count++;return real_submit(q,n,s,f);}
static VKAPI_ATTR VkResult VKAPI_CALL LockedSubmit2(VkQueue q,uint32_t n,const VkSubmitInfo2* s,VkFence f){std::lock_guard<std::mutex> g(queue_mutex);engine_submit_count++;return real_submit2(q,n,s,f);}
static VKAPI_ATTR VkResult VKAPI_CALL LockedWait(VkQueue q){std::lock_guard<std::mutex> g(queue_mutex);engine_wait_idle++;return real_wait_idle(q);}
static VKAPI_ATTR VkResult VKAPI_CALL LockedDeviceWait(VkDevice d){std::lock_guard<std::mutex> g(queue_mutex);engine_device_idle++;return real_device_idle(d);}
static PFN_vkVoidFunction Wrap(const char* name,PFN_vkVoidFunction fp){
 if(!fp)return fp;
 #define TRACE(n,ptr,fn) if(!strcmp(name,#n)){ptr=reinterpret_cast<PFN_##n>(fp);return reinterpret_cast<PFN_vkVoidFunction>(fn);}
 TRACE(vkCmdBindVertexBuffers,real_bind_vertex,TraceBind)
 TRACE(vkCreateImageView,real_create_view,TraceView)
 TRACE(vkDestroyImageView,real_destroy_view,TraceDestroyView)
 TRACE(vkCreateFramebuffer,real_create_fb,TraceFramebuffer)
 TRACE(vkDestroyFramebuffer,real_destroy_fb,TraceDestroyFramebuffer)
 TRACE(vkCmdBeginRenderPass,real_begin_pass,TraceBeginPass)
 TRACE(vkCmdCopyBuffer,real_copy_buffer,TraceCopyBuffer)
 TRACE(vkCmdCopyImage,real_copy_image,TraceCopyImage)
 TRACE(vkCmdBlitImage,real_blit,TraceBlit)
 TRACE(vkCmdCopyBufferToImage,real_copy_buffer_image,TraceCopyBufferImage)
 TRACE(vkCmdCopyBuffer2,real_copy_buffer2,TraceCopyBuffer2)
 TRACE(vkCmdCopyImage2,real_copy_image2,TraceCopyImage2)
 TRACE(vkCmdBlitImage2,real_blit2,TraceBlit2)
 TRACE(vkCmdCopyBufferToImage2,real_copy_buffer_image2,TraceCopyBufferImage2)
 TRACE(vkCmdCopyImageToBuffer,real_copy_image_buffer,TraceReadback)
 TRACE(vkCmdCopyImageToBuffer2,real_copy_image_buffer2,TraceReadback2)
 TRACE(vkCmdUpdateBuffer,real_update_buffer,TraceUpdate)
 TRACE(vkCreateRenderPass,real_create_pass,RepairCreateRenderPass)
 TRACE(vkCmdCopyBuffer2KHR,real_copy_buffer2,TraceCopyBuffer2)
 TRACE(vkCmdCopyImage2KHR,real_copy_image2,TraceCopyImage2)
 TRACE(vkCmdBlitImage2KHR,real_blit2,TraceBlit2)
 TRACE(vkCmdCopyBufferToImage2KHR,real_copy_buffer_image2,TraceCopyBufferImage2)
 TRACE(vkCmdCopyImageToBuffer2KHR,real_copy_image_buffer2,TraceReadback2)
 #undef TRACE
 if(!strcmp(name,"vkQueueSubmit")){real_submit=reinterpret_cast<PFN_vkQueueSubmit>(fp);return reinterpret_cast<PFN_vkVoidFunction>(LockedSubmit);}
 if(!strcmp(name,"vkQueueSubmit2")||!strcmp(name,"vkQueueSubmit2KHR")){real_submit2=reinterpret_cast<PFN_vkQueueSubmit2>(fp);return reinterpret_cast<PFN_vkVoidFunction>(LockedSubmit2);}
 if(!strcmp(name,"vkQueueWaitIdle")){real_wait_idle=reinterpret_cast<PFN_vkQueueWaitIdle>(fp);return reinterpret_cast<PFN_vkVoidFunction>(LockedWait);}
 if(!strcmp(name,"vkDeviceWaitIdle")){real_device_idle=reinterpret_cast<PFN_vkDeviceWaitIdle>(fp);return reinterpret_cast<PFN_vkVoidFunction>(LockedDeviceWait);}
 return fp;
}
static VKAPI_ATTR PFN_vkVoidFunction VKAPI_CALL GetDevice(VkDevice dev,const char* name){
 device_lookup_count++;return Wrap(name,vkGetDeviceProcAddr(dev,name));
}
static VKAPI_ATTR PFN_vkVoidFunction VKAPI_CALL GetInstance(VkInstance inst,const char* name){
 instance_lookup_count++;
 if(!strcmp(name,"vkGetDeviceProcAddr"))return reinterpret_cast<PFN_vkVoidFunction>(GetDevice);
 if(!strcmp(name,"vkGetInstanceProcAddr"))return reinterpret_cast<PFN_vkVoidFunction>(GetInstance);
 return Wrap(name,vkGetInstanceProcAddr(inst,name));
}
static void* Proc(void*,FlutterVulkanInstanceHandle i,const char* name){
 return reinterpret_cast<void*>(GetInstance(reinterpret_cast<VkInstance>(i),name));
}
struct Task { uint64_t at; FlutterTask task; bool operator<(const Task& o) const{return at>o.at;} };
struct Host {
 int w,h; Display*d=nullptr;Window window=0;VkInstance instance=VK_NULL_HANDLE;VkPhysicalDevice phys=VK_NULL_HANDLE;VkDevice device=VK_NULL_HANDLE;VkQueue queue=VK_NULL_HANDLE;uint32_t family=0;VkSurfaceKHR surface=VK_NULL_HANDLE;VkSwapchainKHR swap=VK_NULL_HANDLE;VkFormat format;
 std::vector<VkImage> images;
 VkFence acquire_fence=VK_NULL_HANDLE;std::vector<VkSemaphore> render_done;VkCommandPool pool=VK_NULL_HANDLE;std::vector<VkCommandBuffer> cmds;std::vector<VkFence> cmd_fences;uint32_t idx=0;
 bool gpu_workload=false;std::mutex consumer_mutex;std::vector<uint64_t> fence_serial;std::deque<std::pair<uint64_t,EGLSync>> gl_consumer_fences;uint64_t completed_serial=0;
 bool gles=false;EGLDisplay ed=EGL_NO_DISPLAY;EGLContext ec=EGL_NO_CONTEXT,resource_ec=EGL_NO_CONTEXT;EGLSurface es=EGL_NO_SURFACE,resource_es=EGL_NO_SURFACE;Colormap cmap=0;
 const std::vector<const char*> instance_ext={VK_KHR_SURFACE_EXTENSION_NAME,VK_KHR_XLIB_SURFACE_EXTENSION_NAME};
 std::vector<const char*> device_ext={VK_KHR_SWAPCHAIN_EXTENSION_NAME};
 std::thread::id platform=std::this_thread::get_id();std::mutex tasks_mutex;std::priority_queue<Task> tasks;
 std::atomic<unsigned> presents{0};std::vector<uint64_t> present_times;std::mutex stats_mutex;
 FlutterEngine engine=nullptr;FlutterEngineAOTData aot=nullptr;
 Host(int W,int H,bool G):w(W),h(H),gles(G){const char* mode=getenv("DRAW_MODE");gpu_workload=mode&&strncmp(mode,"gpu_",4)==0;}

 static void CheckEGL(bool ok,const char* stage){if(!ok){fprintf(stderr,"EGL_FAIL %s 0x%x\n",stage,eglGetError());abort();}}
 void InitGLES(){
   XInitThreads();d=XOpenDisplay(nullptr);if(!d)abort();
   ed=eglGetDisplay((EGLNativeDisplayType)d);CheckEGL(ed!=EGL_NO_DISPLAY,"display");
   EGLint major,minor;CheckEGL(eglInitialize(ed,&major,&minor),"init");CheckEGL(eglBindAPI(EGL_OPENGL_ES_API),"bind");
   const EGLint attrs[]={EGL_SURFACE_TYPE,EGL_WINDOW_BIT|EGL_PBUFFER_BIT,EGL_RENDERABLE_TYPE,EGL_OPENGL_ES3_BIT,EGL_RED_SIZE,8,EGL_GREEN_SIZE,8,EGL_BLUE_SIZE,8,EGL_ALPHA_SIZE,0,EGL_STENCIL_SIZE,8,EGL_DEPTH_SIZE,0,EGL_SAMPLE_BUFFERS,0,EGL_NONE};
   EGLConfig cfgs[64];EGLint count=0;CheckEGL(eglChooseConfig(ed,attrs,cfgs,64,&count)&&count>0,"choose config");
   EGLConfig cfg=nullptr;XVisualInfo* visual=nullptr;
   for(int c=0;c<count;c++){EGLint vid=0;eglGetConfigAttrib(ed,cfgs[c],EGL_NATIVE_VISUAL_ID,&vid);XVisualInfo vi{};vi.visualid=vid;int nc=0;auto* v=XGetVisualInfo(d,VisualIDMask,&vi,&nc);if(v&&nc){visual=v;cfg=cfgs[c];break;}if(v)XFree(v);}
   if(!visual){fprintf(stderr,"No EGL X11 visual\n");abort();}
   Window root=RootWindow(d,visual->screen);cmap=XCreateColormap(d,root,visual->visual,AllocNone);XSetWindowAttributes wa{};wa.colormap=cmap;wa.border_pixel=0;wa.event_mask=StructureNotifyMask|ExposureMask;
   window=XCreateWindow(d,root,0,0,w,h,0,visual->depth,InputOutput,visual->visual,CWColormap|CWBorderPixel|CWEventMask,&wa);XFree(visual);XStoreName(d,window,"cavetto-direct-gles");XMapRaised(d,window);XSync(d,False);
   es=eglCreateWindowSurface(ed,cfg,(EGLNativeWindowType)window,nullptr);CheckEGL(es!=EGL_NO_SURFACE,"window surface");
   const EGLint ca[]={EGL_CONTEXT_CLIENT_VERSION,3,EGL_NONE};ec=eglCreateContext(ed,cfg,EGL_NO_CONTEXT,ca);CheckEGL(ec!=EGL_NO_CONTEXT,"ES3 context");
   resource_ec=eglCreateContext(ed,cfg,ec,ca);CheckEGL(resource_ec!=EGL_NO_CONTEXT,"shared upload context");
   const EGLint pb[]={EGL_WIDTH,1,EGL_HEIGHT,1,EGL_NONE};resource_es=eglCreatePbufferSurface(ed,cfg,pb);CheckEGL(resource_es!=EGL_NO_SURFACE,"upload pbuffer");
   CheckEGL(eglMakeCurrent(ed,es,es,ec),"initial current");CheckEGL(eglSwapInterval(ed,1),"swap interval");
   fprintf(stderr,"GLES_DEVICE %s version %s EGL %d.%d swap_interval=1\n",glGetString(GL_RENDERER),glGetString(GL_VERSION),major,minor);CheckEGL(eglMakeCurrent(ed,EGL_NO_SURFACE,EGL_NO_SURFACE,EGL_NO_CONTEXT),"initial clear");
 }
 bool GLESCurrent(){return eglMakeCurrent(ed,es,es,ec)==EGL_TRUE;}
 bool GLESResource(){return eglMakeCurrent(ed,resource_es,resource_es,resource_ec)==EGL_TRUE;}
 bool GLESClear(){return eglMakeCurrent(ed,EGL_NO_SURFACE,EGL_NO_SURFACE,EGL_NO_CONTEXT)==EGL_TRUE;}
 void MarkComplete(uint64_t serial){completed_serial=std::max(completed_serial,serial);}
 uint64_t CompletedPresent(){std::lock_guard<std::mutex> g(consumer_mutex);if(gles){while(!gl_consumer_fences.empty()){auto f=gl_consumer_fences.front();EGLint r=eglClientWaitSync(ed,f.second,0,0);if(r==EGL_TIMEOUT_EXPIRED)break;CheckEGL(r==EGL_CONDITION_SATISFIED,"consumer fence wait");CheckEGL(eglDestroySync(ed,f.second),"consumer fence destroy");MarkComplete(f.first);gl_consumer_fences.pop_front();}}else{for(size_t i=0;i<cmd_fences.size();i++){if(!fence_serial[i]||fence_serial[i]<=completed_serial)continue;VkResult r=vkGetFenceStatus(device,cmd_fences[i]);if(r==VK_SUCCESS)MarkComplete(fence_serial[i]);else if(r!=VK_NOT_READY){fprintf(stderr,"VK_FAIL fence status %d\n",int(r));abort();}}}return std::min(completed_serial,uint64_t(presents.load()));}
 bool GLESPresent(){auto t=FlutterEngineGetCurrentTime();if(!eglSwapBuffers(ed,es)){fprintf(stderr,"EGL_FAIL swap 0x%x\n",eglGetError());return false;} if(gpu_workload){std::lock_guard<std::mutex> g(consumer_mutex);EGLSync f=eglCreateSync(ed,EGL_SYNC_FENCE,nullptr);CheckEGL(f!=EGL_NO_SYNC,"consumer fence create");glFlush();gl_consumer_fences.emplace_back(uint64_t(presents.load())+1,f);} RecordPresent(t,0,0,0,0,FlutterEngineGetCurrentTime()-t);return true;}
 void GLESDestroy(){{std::lock_guard<std::mutex> g(consumer_mutex);for(auto f:gl_consumer_fences)CheckEGL(eglDestroySync(ed,f.second),"cleanup consumer fence");gl_consumer_fences.clear();}eglMakeCurrent(ed,EGL_NO_SURFACE,EGL_NO_SURFACE,EGL_NO_CONTEXT);eglDestroySurface(ed,resource_es);eglDestroyContext(ed,resource_ec);eglDestroySurface(ed,es);eglDestroyContext(ed,ec);eglTerminate(ed);XDestroyWindow(d,window);XFreeColormap(d,cmap);XCloseDisplay(d);}
 std::vector<uint64_t> present_call_ns, acquire_wait_ns, lock_wait_ns, transition_ns, submit_ns, native_present_ns;
 uint64_t last_acquire_wait=0;
 void RecordPresent(uint64_t start,uint64_t acq,uint64_t lock,uint64_t transition,uint64_t submit,uint64_t native_present){presents++;uint64_t end=FlutterEngineGetCurrentTime();std::lock_guard<std::mutex> g(stats_mutex);present_times.push_back(end);present_call_ns.push_back(end-start);acquire_wait_ns.push_back(acq);lock_wait_ns.push_back(lock);transition_ns.push_back(transition);submit_ns.push_back(submit);native_present_ns.push_back(native_present);}

 void Init(){
  if(gles){InitGLES();return;}
  XInitThreads();d=XOpenDisplay(nullptr);if(!d){fprintf(stderr,"XOpenDisplay failed\n");abort();}window=XCreateSimpleWindow(d,DefaultRootWindow(d),0,0,w,h,0,0,0);XStoreName(d,window,"cavetto-direct-vulkan");XMapRaised(d,window);XSync(d,False);
  VkApplicationInfo app{VK_STRUCTURE_TYPE_APPLICATION_INFO};app.pApplicationName="cavetto-impeller-vulkan-p1";app.apiVersion=VK_API_VERSION_1_1;
  VkInstanceCreateInfo ic{VK_STRUCTURE_TYPE_INSTANCE_CREATE_INFO};ic.pApplicationInfo=&app;ic.enabledExtensionCount=instance_ext.size();ic.ppEnabledExtensionNames=instance_ext.data();VKCHECK(vkCreateInstance(&ic,nullptr,&instance));
  VkXlibSurfaceCreateInfoKHR sc{VK_STRUCTURE_TYPE_XLIB_SURFACE_CREATE_INFO_KHR};sc.dpy=d;sc.window=window;VKCHECK(vkCreateXlibSurfaceKHR(instance,&sc,nullptr,&surface));
  uint32_t num=0;VKCHECK(vkEnumeratePhysicalDevices(instance,&num,nullptr));std::vector<VkPhysicalDevice> ds(num);VKCHECK(vkEnumeratePhysicalDevices(instance,&num,ds.data()));
  for(auto pd:ds){uint32_t c=0;vkGetPhysicalDeviceQueueFamilyProperties(pd,&c,nullptr);std::vector<VkQueueFamilyProperties> fs(c);vkGetPhysicalDeviceQueueFamilyProperties(pd,&c,fs.data());for(uint32_t f=0;f<c;f++){VkBool32 sup=0;VKCHECK(vkGetPhysicalDeviceSurfaceSupportKHR(pd,f,surface,&sup));if(sup&&(fs[f].queueFlags&VK_QUEUE_GRAPHICS_BIT)){phys=pd;family=f;break;}}if(phys)break;}
  if(!phys){fprintf(stderr,"No graphics/present Vulkan queue\n");abort();}
  VkPhysicalDeviceProperties props{};vkGetPhysicalDeviceProperties(phys,&props);fprintf(stderr,"VK_DEVICE %s api %u.%u queue %u\n",props.deviceName,VK_VERSION_MAJOR(props.apiVersion),VK_VERSION_MINOR(props.apiVersion),family);
  uint32_t ec=0;VKCHECK(vkEnumerateDeviceExtensionProperties(phys,nullptr,&ec,nullptr));std::vector<VkExtensionProperties> exts(ec);VKCHECK(vkEnumerateDeviceExtensionProperties(phys,nullptr,&ec,exts.data()));
  for(const char* ex:{VK_KHR_GET_MEMORY_REQUIREMENTS_2_EXTENSION_NAME,VK_KHR_EXTERNAL_MEMORY_EXTENSION_NAME,VK_KHR_EXTERNAL_SEMAPHORE_EXTENSION_NAME})if(std::any_of(exts.begin(),exts.end(),[&](auto &e){return strcmp(e.extensionName,ex)==0;}))device_ext.push_back(ex);
  float pr=1;VkDeviceQueueCreateInfo qc{VK_STRUCTURE_TYPE_DEVICE_QUEUE_CREATE_INFO};qc.queueFamilyIndex=family;qc.queueCount=1;qc.pQueuePriorities=&pr;
  VkPhysicalDeviceFeatures feat{};vkGetPhysicalDeviceFeatures(phys,&feat);
  VkDeviceCreateInfo dc{VK_STRUCTURE_TYPE_DEVICE_CREATE_INFO};dc.queueCreateInfoCount=1;dc.pQueueCreateInfos=&qc;dc.enabledExtensionCount=device_ext.size();dc.ppEnabledExtensionNames=device_ext.data();dc.pEnabledFeatures=&feat;VKCHECK(vkCreateDevice(phys,&dc,nullptr,&device));vkGetDeviceQueue(device,family,0,&queue);
  VkSurfaceCapabilitiesKHR caps{};VKCHECK(vkGetPhysicalDeviceSurfaceCapabilitiesKHR(phys,surface,&caps));
  if(caps.currentExtent.width!=UINT32_MAX&&(caps.currentExtent.width!=(uint32_t)w||caps.currentExtent.height!=(uint32_t)h)){fprintf(stderr,"Wrong X11 surface extent %ux%u\n",caps.currentExtent.width,caps.currentExtent.height);abort();}
  uint32_t fc=0;VKCHECK(vkGetPhysicalDeviceSurfaceFormatsKHR(phys,surface,&fc,nullptr));std::vector<VkSurfaceFormatKHR> fmt(fc);VKCHECK(vkGetPhysicalDeviceSurfaceFormatsKHR(phys,surface,&fc,fmt.data()));
  auto it=std::find_if(fmt.begin(),fmt.end(),[](auto f){return f.format==VK_FORMAT_B8G8R8A8_UNORM||f.format==VK_FORMAT_R8G8B8A8_UNORM;});if(it==fmt.end()){fprintf(stderr,"No UNORM RGBA/BGRA surface format\n");abort();}format=it->format;
  VkSwapchainCreateInfoKHR sw{VK_STRUCTURE_TYPE_SWAPCHAIN_CREATE_INFO_KHR};sw.surface=surface;sw.minImageCount=std::max(2u,caps.minImageCount);if(caps.maxImageCount)sw.minImageCount=std::min(sw.minImageCount,caps.maxImageCount);sw.imageFormat=format;sw.imageColorSpace=it->colorSpace;sw.imageExtent={uint32_t(w),uint32_t(h)};sw.imageArrayLayers=1;sw.imageUsage=VK_IMAGE_USAGE_COLOR_ATTACHMENT_BIT;const bool needs_input_attachment=!strcmp(getenv("DRAW_MODE"),"raw_direct");if(needs_input_attachment){if(!(caps.supportedUsageFlags&VK_IMAGE_USAGE_INPUT_ATTACHMENT_BIT)){fprintf(stderr,"TRACE_FAIL surface cannot provide direct Impeller input-attachment usage (supported=0x%x)\n",caps.supportedUsageFlags);abort();}sw.imageUsage|=VK_IMAGE_USAGE_INPUT_ATTACHMENT_BIT;}fprintf(stderr,"VK_SWAPCHAIN_USAGE 0x%x supported=0x%x\n",sw.imageUsage,caps.supportedUsageFlags);sw.imageSharingMode=VK_SHARING_MODE_EXCLUSIVE;sw.preTransform=caps.currentTransform;sw.compositeAlpha=VK_COMPOSITE_ALPHA_OPAQUE_BIT_KHR;if(!(caps.supportedCompositeAlpha&sw.compositeAlpha))sw.compositeAlpha=VkCompositeAlphaFlagBitsKHR(caps.supportedCompositeAlpha&-caps.supportedCompositeAlpha);sw.presentMode=VK_PRESENT_MODE_FIFO_KHR;sw.clipped=VK_TRUE;VKCHECK(vkCreateSwapchainKHR(device,&sw,nullptr,&swap));
  uint32_t count=0;VKCHECK(vkGetSwapchainImagesKHR(device,swap,&count,nullptr));images.resize(count);VKCHECK(vkGetSwapchainImagesKHR(device,swap,&count,images.data()));swapchain_images=images;
  VkFenceCreateInfo fi{VK_STRUCTURE_TYPE_FENCE_CREATE_INFO};VKCHECK(vkCreateFence(device,&fi,nullptr,&acquire_fence));VkSemaphoreCreateInfo si{VK_STRUCTURE_TYPE_SEMAPHORE_CREATE_INFO};render_done.resize(count);for(auto &sem:render_done)VKCHECK(vkCreateSemaphore(device,&si,nullptr,&sem));
  VkCommandPoolCreateInfo pi{VK_STRUCTURE_TYPE_COMMAND_POOL_CREATE_INFO};pi.flags=VK_COMMAND_POOL_CREATE_RESET_COMMAND_BUFFER_BIT;pi.queueFamilyIndex=family;VKCHECK(vkCreateCommandPool(device,&pi,nullptr,&pool));VkCommandBufferAllocateInfo ai{VK_STRUCTURE_TYPE_COMMAND_BUFFER_ALLOCATE_INFO};ai.commandPool=pool;ai.level=VK_COMMAND_BUFFER_LEVEL_PRIMARY;ai.commandBufferCount=count;cmds.resize(count);VKCHECK(vkAllocateCommandBuffers(device,&ai,cmds.data()));cmd_fences.resize(count);fence_serial.resize(count,0);VkFenceCreateInfo cf{VK_STRUCTURE_TYPE_FENCE_CREATE_INFO};cf.flags=VK_FENCE_CREATE_SIGNALED_BIT;for(auto &f:cmd_fences)VKCHECK(vkCreateFence(device,&cf,nullptr,&f));
  fprintf(stderr,"VK_SWAPCHAIN images=%u size=%dx%d format=%d FIFO\n",count,w,h,int(format));
 }
 FlutterVulkanImage Acquire(const FlutterFrameInfo* f){
  if(f->size.width!=(uint32_t)w||f->size.height!=(uint32_t)h){fprintf(stderr,"Unexpected surface size %u %u\n",f->size.width,f->size.height);abort();}
  auto acquire_start=FlutterEngineGetCurrentTime();VKCHECK(vkResetFences(device,1,&acquire_fence));VkResult r=vkAcquireNextImageKHR(device,swap,UINT64_MAX,VK_NULL_HANDLE,acquire_fence,&idx);if(r!=VK_SUCCESS&&r!=VK_SUBOPTIMAL_KHR){fprintf(stderr,"Acquire failed %d\n",int(r));abort();}VKCHECK(vkWaitForFences(device,1,&acquire_fence,VK_TRUE,UINT64_MAX));VKCHECK(vkWaitForFences(device,1,&cmd_fences[idx],VK_TRUE,UINT64_MAX));{std::lock_guard<std::mutex> g(consumer_mutex);MarkComplete(fence_serial[idx]);}last_acquire_wait=FlutterEngineGetCurrentTime()-acquire_start;
  FlutterVulkanImage out{};out.struct_size=sizeof(out);out.image=reinterpret_cast<uint64_t>(images[idx]);out.format=format;return out;
 }
 bool Present(const FlutterVulkanImage* img,bool direct=false){
  if(img->image!=reinterpret_cast<uint64_t>(images[idx]))abort();
  // Per-image command buffer and semaphore; acquire fence protects previous presentation; no host queue idle in timed path.
  auto start=FlutterEngineGetCurrentTime();std::lock_guard<std::mutex> guard(queue_mutex);auto after_lock=FlutterEngineGetCurrentTime();auto cmd=cmds[idx];
  VKCHECK(vkResetCommandBuffer(cmd,0));VkCommandBufferBeginInfo bi{VK_STRUCTURE_TYPE_COMMAND_BUFFER_BEGIN_INFO};bi.flags=VK_COMMAND_BUFFER_USAGE_ONE_TIME_SUBMIT_BIT;VKCHECK(vkBeginCommandBuffer(cmd,&bi));
  VkImageMemoryBarrier barrier{VK_STRUCTURE_TYPE_IMAGE_MEMORY_BARRIER};barrier.srcAccessMask=VK_ACCESS_COLOR_ATTACHMENT_WRITE_BIT;barrier.oldLayout=direct?VK_IMAGE_LAYOUT_GENERAL:VK_IMAGE_LAYOUT_COLOR_ATTACHMENT_OPTIMAL;barrier.newLayout=VK_IMAGE_LAYOUT_PRESENT_SRC_KHR;barrier.srcQueueFamilyIndex=VK_QUEUE_FAMILY_IGNORED;barrier.dstQueueFamilyIndex=VK_QUEUE_FAMILY_IGNORED;barrier.image=images[idx];barrier.subresourceRange={VK_IMAGE_ASPECT_COLOR_BIT,0,1,0,1};
  vkCmdPipelineBarrier(cmd,VK_PIPELINE_STAGE_COLOR_ATTACHMENT_OUTPUT_BIT,VK_PIPELINE_STAGE_BOTTOM_OF_PIPE_BIT,0,0,nullptr,0,nullptr,1,&barrier);VKCHECK(vkEndCommandBuffer(cmd));auto after_transition=FlutterEngineGetCurrentTime();
  VkSubmitInfo sub{VK_STRUCTURE_TYPE_SUBMIT_INFO};sub.commandBufferCount=1;sub.pCommandBuffers=&cmd;sub.signalSemaphoreCount=1;sub.pSignalSemaphores=&render_done[idx];{std::lock_guard<std::mutex> g(consumer_mutex);VKCHECK(vkResetFences(device,1,&cmd_fences[idx]));VKCHECK(vkQueueSubmit(queue,1,&sub,cmd_fences[idx]));fence_serial[idx]=uint64_t(presents.load())+1;}auto after_submit=FlutterEngineGetCurrentTime();
  VkPresentInfoKHR p{VK_STRUCTURE_TYPE_PRESENT_INFO_KHR};p.waitSemaphoreCount=1;p.pWaitSemaphores=&render_done[idx];p.swapchainCount=1;p.pSwapchains=&swap;p.pImageIndices=&idx;VkResult r=vkQueuePresentKHR(queue,&p);if(r!=VK_SUCCESS&&r!=VK_SUBOPTIMAL_KHR){fprintf(stderr,"Present failed %d\n",int(r));return false;}auto after_present=FlutterEngineGetCurrentTime();RecordPresent(start,last_acquire_wait,after_lock-start,after_transition-after_lock,after_submit-after_transition,after_present-after_submit);return true;
 }
 void InitProducer(int n,bool borrow){
  scene_owner=cavetto_scene_build(w,h,n);if(!scene_owner)abort();if(!borrow)return;
  size_t bytes=cavetto_scene_bytes(scene_owner);VkBufferCreateInfo bi{VK_STRUCTURE_TYPE_BUFFER_CREATE_INFO};bi.size=bytes;bi.usage=VK_BUFFER_USAGE_STORAGE_BUFFER_BIT|VK_BUFFER_USAGE_VERTEX_BUFFER_BIT|VK_BUFFER_USAGE_TRANSFER_DST_BIT;bi.sharingMode=VK_SHARING_MODE_EXCLUSIVE;VKCHECK(vkCreateBuffer(device,&bi,nullptr,&producer_buffer));VkMemoryRequirements req{};vkGetBufferMemoryRequirements(device,producer_buffer,&req);VkPhysicalDeviceMemoryProperties props{};vkGetPhysicalDeviceMemoryProperties(phys,&props);uint32_t type=UINT32_MAX;for(uint32_t j=0;j<props.memoryTypeCount;j++)if((req.memoryTypeBits&(1u<<j))&&(props.memoryTypes[j].propertyFlags&VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT)){type=j;if(props.memoryTypes[j].propertyFlags&VK_MEMORY_PROPERTY_HOST_COHERENT_BIT)break;}if(type==UINT32_MAX)abort();VkMemoryAllocateInfo ai{VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO};ai.allocationSize=req.size;ai.memoryTypeIndex=type;VKCHECK(vkAllocateMemory(device,&ai,nullptr,&producer_memory));VKCHECK(vkBindBufferMemory(device,producer_buffer,producer_memory,0));void* mapped=nullptr;VKCHECK(vkMapMemory(device,producer_memory,0,VK_WHOLE_SIZE,0,&mapped));memcpy(mapped,cavetto_scene_data(scene_owner),bytes);producer_write_bytes=bytes;if(!(props.memoryTypes[type].propertyFlags&VK_MEMORY_PROPERTY_HOST_COHERENT_BIT)){VkMappedMemoryRange flush_range{VK_STRUCTURE_TYPE_MAPPED_MEMORY_RANGE};flush_range.memory=producer_memory;flush_range.size=VK_WHOLE_SIZE;VKCHECK(vkFlushMappedMemoryRanges(device,1,&flush_range));}vkUnmapMemory(device,producer_memory);fprintf(stderr,"GPUI_NATIVE_VKBUFFER handle=%llu uploaded=%zu memory_flags=0x%x\n",(unsigned long long)reinterpret_cast<uint64_t>(producer_buffer),bytes,props.memoryTypes[type].propertyFlags);
 }
 void Destroy(){
  if(gles){GLESDestroy();return;}
  VKCHECK(vkDeviceWaitIdle(device));if(producer_buffer)vkDestroyBuffer(device,producer_buffer,nullptr);if(producer_memory)vkFreeMemory(device,producer_memory,nullptr);if(scene_owner)cavetto_scene_free(scene_owner);for(auto f:cmd_fences)vkDestroyFence(device,f,nullptr);vkDestroyCommandPool(device,pool,nullptr);for(auto sem:render_done)vkDestroySemaphore(device,sem,nullptr);vkDestroyFence(device,acquire_fence,nullptr);vkDestroySwapchainKHR(device,swap,nullptr);vkDestroyDevice(device,nullptr);vkDestroySurfaceKHR(instance,surface,nullptr);vkDestroyInstance(instance,nullptr);XDestroyWindow(d,window);XCloseDisplay(d);
 }
};
static Host* gpu_host=nullptr;
static bool direct_mode=false;
extern "C" __attribute__((visibility("default"))) uint64_t cavetto_native_buffer(){return reinterpret_cast<uint64_t>(producer_buffer);}
extern "C" __attribute__((visibility("default"))) uint64_t cavetto_native_device(){return reinterpret_cast<uint64_t>(gpu_host->device);}
extern "C" __attribute__((visibility("default"))) const uint8_t* cavetto_raw_scene(){return cavetto_scene_data(scene_owner);}
extern "C" __attribute__((visibility("default"))) uint64_t cavetto_raw_scene_bytes(){return cavetto_scene_bytes(scene_owner);}
extern "C" __attribute__((visibility("default"))) uint64_t cavetto_producer_upload(){return producer_write_bytes;}
extern "C" __attribute__((visibility("default"))) int cavetto_swapchain_format(){return gpu_host->format;}
extern "C" __attribute__((visibility("default"))) uint64_t cavetto_direct_acquire(){if(!direct_mode)abort();FlutterFrameInfo f{};f.struct_size=sizeof(f);f.size.width=gpu_host->w;f.size.height=gpu_host->h;auto i=gpu_host->Acquire(&f);direct_acquires++;return i.image;}
extern "C" __attribute__((visibility("default"))) int cavetto_direct_present(uint64_t image,int layout){if(!direct_mode||layout!=VK_IMAGE_LAYOUT_GENERAL)abort();FlutterVulkanImage i{};i.struct_size=sizeof(i);i.image=image;i.format=gpu_host->format;direct_presents++;return gpu_host->Present(&i,true)?1:0;}
extern "C" __attribute__((visibility("default"))) void cavetto_reset_trace(){borrowed_binds=0;swapchain_passes=0;offscreen_passes=0;gpu_copy_buffers=0;gpu_copy_images=0;gpu_blits=0;gpu_copy_buffer_images=0;gpu_readback_calls=0;gpu_update_calls=0;repaired_depth_dependencies=0;}
extern "C" __attribute__((visibility("default"))) uint64_t cavetto_trace(int field){switch(field){case 0:return borrowed_binds;case 1:return swapchain_passes;case 2:return offscreen_passes;case 3:return gpu_copy_buffers;case 4:return gpu_copy_images;case 5:return gpu_blits;case 6:return gpu_copy_buffer_images;case 7:return direct_acquires;case 8:return direct_presents;case 9:return gpu_readback_calls;case 10:return gpu_update_calls;case 11:return repaired_depth_dependencies;default:abort();}}
extern "C" __attribute__((visibility("default"))) uint64_t cavetto_gpu_completed_present(){return gpu_host?gpu_host->CompletedPresent():0;}
int main(int argc,char**argv){
 bool aot=FlutterEngineRunsAOTCompiledDartCode();if(argc==2&&!strcmp(argv[1],"--mode")){printf("%s\n",aot?"AOT":"JIT");return 0;}
 if(argc!=4){fprintf(stderr,"Usage: host assets icu app.so\n");return 2;}
 const int w=atoi(getenv("DIRECT_WIDTH")),h=atoi(getenv("DIRECT_HEIGHT")),n=atoi(getenv("DIRECT_COUNT"));std::string dir=getenv("DIRECT_OUT");bool gles=std::string(getenv("HOST_API"))=="gles";Host host(w,h,gles);host.Init();gpu_host=&host;const char* mode=getenv("DRAW_MODE");direct_mode=!strcmp(mode,"raw_direct");bool borrow=direct_mode||!strcmp(mode,"raw_borrow");host.InitProducer(n,borrow);fprintf(stderr,"ENGINE_MODE %s\n",aot?"AOT":"JIT");
 FlutterRendererConfig config{};if(gles){config.type=kOpenGL;config.open_gl.struct_size=sizeof(config.open_gl);config.open_gl.make_current=[](void*p){return ((Host*)p)->GLESCurrent();};config.open_gl.clear_current=[](void*p){return ((Host*)p)->GLESClear();};config.open_gl.present=[](void*p){return ((Host*)p)->GLESPresent();};config.open_gl.fbo_callback=[](void*)->uint32_t{return 0;};config.open_gl.make_resource_current=[](void*p){return ((Host*)p)->GLESResource();};config.open_gl.gl_proc_resolver=[](void*,const char*name)->void*{auto p=eglGetProcAddress(name);return p?reinterpret_cast<void*>(p):dlsym(RTLD_DEFAULT,name);};}else{config.type=kVulkan;config.vulkan.struct_size=sizeof(config.vulkan);config.vulkan.version=VK_API_VERSION_1_1;config.vulkan.instance=host.instance;config.vulkan.physical_device=host.phys;config.vulkan.device=host.device;config.vulkan.queue_family_index=host.family;config.vulkan.queue=host.queue;config.vulkan.enabled_instance_extension_count=host.instance_ext.size();config.vulkan.enabled_instance_extensions=const_cast<const char**>(host.instance_ext.data());config.vulkan.enabled_device_extension_count=host.device_ext.size();config.vulkan.enabled_device_extensions=host.device_ext.data();config.vulkan.get_instance_proc_address_callback=Proc;config.vulkan.get_next_image_callback=[](void*p,const FlutterFrameInfo*f){if(direct_mode){fprintf(stderr,"TRACE_FAIL concurrent engine acquire in direct mode\n");abort();}return ((Host*)p)->Acquire(f);};config.vulkan.present_image_callback=[](void*p,const FlutterVulkanImage*i){if(direct_mode){fprintf(stderr,"TRACE_FAIL concurrent engine present in direct mode\n");abort();}return ((Host*)p)->Present(i);};}
 FlutterTaskRunnerDescription runner{};runner.struct_size=sizeof(runner);runner.user_data=&host;runner.identifier=1;runner.runs_task_on_current_thread_callback=[](void*p){return std::this_thread::get_id()==((Host*)p)->platform;};runner.post_task_callback=[](FlutterTask task,uint64_t at,void*p){auto*h=(Host*)p;std::lock_guard<std::mutex> g(h->tasks_mutex);h->tasks.push({at,task});};FlutterCustomTaskRunners runners{};runners.struct_size=sizeof(runners);runners.platform_task_runner=&runner;
 const char* flags[]={"cavetto-paired","--enable-impeller","--impeller-use-sdfs","--disable-vm-service","--enable-flutter-gpu",nullptr};FlutterProjectArgs args{};args.struct_size=sizeof(args);args.assets_path=argv[1];args.icu_data_path=argv[2];args.command_line_argc=5;args.command_line_argv=flags;args.custom_task_runners=&runners;args.shutdown_dart_vm_when_done=true;args.log_message_callback=[](const char*tag,const char*msg,void*){fprintf(stderr,"%s: %s\n",tag?tag:"flutter",msg?msg:"");};
 if(aot){FlutterEngineAOTDataSource source{};source.type=kFlutterEngineAOTDataSourceTypeElfPath;source.elf_path=argv[3];FLCHECK(FlutterEngineCreateAOTData(&source,&host.aot));args.aot_data=host.aot;}
 FLCHECK(FlutterEngineRun(FLUTTER_ENGINE_VERSION,&config,&args,&host,&host.engine));FlutterEngineDisplay display{};display.struct_size=sizeof(display);display.single_display=true;display.display_id=0;display.refresh_rate=60;display.width=w;display.height=h;display.device_pixel_ratio=1;FLCHECK(FlutterEngineNotifyDisplayUpdate(host.engine,kFlutterEngineDisplaysUpdateTypeStartup,&display,1));FlutterWindowMetricsEvent ev{};ev.struct_size=sizeof(ev);ev.width=w;ev.height=h;ev.pixel_ratio=1.0;ev.display_id=0;ev.view_id=0;FLCHECK(FlutterEngineSendWindowMetricsEvent(host.engine,&ev));
 std::string id=std::to_string(w)+"-"+std::to_string(h)+"-"+std::to_string(n),ack=dir+"/ack-"+id;auto start=std::chrono::steady_clock::now();
 while(!std::filesystem::exists(ack)){
  while(XPending(host.d)){XEvent e;XNextEvent(host.d,&e);}
  FlutterTask task{};bool have=false;{std::lock_guard<std::mutex> g(host.tasks_mutex);if(!host.tasks.empty()&&host.tasks.top().at<=FlutterEngineGetCurrentTime()){task=host.tasks.top().task;host.tasks.pop();have=true;}}
  if(have)FLCHECK(FlutterEngineRunTask(host.engine,&task));else std::this_thread::sleep_for(std::chrono::microseconds(250));
  if(std::chrono::steady_clock::now()-start>std::chrono::seconds(80)){fprintf(stderr,"P2_TIMEOUT presents=%u\n",host.presents.load());return 3;}
 }
 fprintf(stderr,"P2_ENGINE_QUEUE_IDLE_BEFORE_SHUTDOWN %u ENGINE_DEVICE_IDLE %u ENGINE_SUBMITS %u GIPA %u GDPA %u\n",engine_wait_idle.load(),engine_device_idle.load(),engine_submit_count.load(),instance_lookup_count.load(),device_lookup_count.load());if(!gles&&engine_submit_count.load()==0){fprintf(stderr,"P2_INSTRUMENTATION_INCOMPLETE no intercepted Vulkan engine submits\n");return 4;}FLCHECK(FlutterEngineShutdown(host.engine));if(host.aot)FLCHECK(FlutterEngineCollectAOTData(host.aot));fprintf(stderr,"P2_PRESENTS %u\n",host.presents.load());std::ofstream f(dir+"/present-"+id+".csv");f<<"present_ns,present_call_ns,acquire_wait_ns,lock_wait_ns,transition_ns,submit_ns,native_present_ns\n";for(size_t i=0;i<host.present_times.size();i++)f<<host.present_times[i]<<","<<host.present_call_ns[i]<<","<<host.acquire_wait_ns[i]<<","<<host.lock_wait_ns[i]<<","<<host.transition_ns[i]<<","<<host.submit_ns[i]<<","<<host.native_present_ns[i]<<"\n";f.close();fprintf(stderr,"P2_HOST_QUEUE_IDLE_DURING_PRESENT 0 ENGINE_QUEUE_IDLE %u ENGINE_SUBMITS %u\n",engine_wait_idle.load(),engine_submit_count.load());host.Destroy();puts("P2_CLEAN_SHUTDOWN");return 0;
}