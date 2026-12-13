#define VK_USE_PLATFORM_XLIB_KHR
#include <vulkan/vulkan.h>
#include <X11/Xlib.h>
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
#define VKCHECK(x) do{VkResult r=(x);if(r!=VK_SUCCESS){fprintf(stderr,"VK_FAIL %s=%d\n",#x,int(r));abort();}}while(0)
#define FLCHECK(x) do{auto r=(x);if(r!=kSuccess){fprintf(stderr,"ENGINE_FAIL %s=%d\n",#x,int(r));abort();}}while(0)
static std::mutex queue_mutex;
static PFN_vkQueueSubmit real_submit=nullptr;
static PFN_vkQueueWaitIdle real_wait_idle=nullptr;
static VKAPI_ATTR VkResult VKAPI_CALL LockedSubmit(VkQueue q,uint32_t n,const VkSubmitInfo* s,VkFence f){std::lock_guard<std::mutex> g(queue_mutex);return real_submit(q,n,s,f);}
static VKAPI_ATTR VkResult VKAPI_CALL LockedWait(VkQueue q){std::lock_guard<std::mutex> g(queue_mutex);return real_wait_idle(q);}
static VKAPI_ATTR PFN_vkVoidFunction VKAPI_CALL GetDevice(VkDevice dev,const char* name){
 if(!strcmp(name,"vkQueueSubmit")){real_submit=reinterpret_cast<PFN_vkQueueSubmit>(vkGetDeviceProcAddr(dev,name));return reinterpret_cast<PFN_vkVoidFunction>(LockedSubmit);}
 if(!strcmp(name,"vkQueueWaitIdle")){real_wait_idle=reinterpret_cast<PFN_vkQueueWaitIdle>(vkGetDeviceProcAddr(dev,name));return reinterpret_cast<PFN_vkVoidFunction>(LockedWait);}
 return vkGetDeviceProcAddr(dev,name);
}
static VKAPI_ATTR PFN_vkVoidFunction VKAPI_CALL GetInstance(VkInstance inst,const char* name){
 if(!strcmp(name,"vkGetDeviceProcAddr"))return reinterpret_cast<PFN_vkVoidFunction>(GetDevice);
 return vkGetInstanceProcAddr(inst,name);
}
static void* Proc(void*,FlutterVulkanInstanceHandle i,const char* name){
 if(!strcmp(name,"vkGetInstanceProcAddr"))return reinterpret_cast<void*>(GetInstance);
 return reinterpret_cast<void*>(GetInstance(reinterpret_cast<VkInstance>(i),name));
}
struct Task { uint64_t at; FlutterTask task; bool operator<(const Task& o) const{return at>o.at;} };
struct Host {
 int w,h; Display*d=nullptr;Window window=0;VkInstance instance=VK_NULL_HANDLE;VkPhysicalDevice phys=VK_NULL_HANDLE;VkDevice device=VK_NULL_HANDLE;VkQueue queue=VK_NULL_HANDLE;uint32_t family=0;VkSurfaceKHR surface=VK_NULL_HANDLE;VkSwapchainKHR swap=VK_NULL_HANDLE;VkFormat format;
 std::vector<VkImage> images;
 VkFence acquire_fence=VK_NULL_HANDLE;std::vector<VkSemaphore> render_done;VkCommandPool pool=VK_NULL_HANDLE;VkCommandBuffer cmd=VK_NULL_HANDLE;uint32_t idx=0;
 const std::vector<const char*> instance_ext={VK_KHR_SURFACE_EXTENSION_NAME,VK_KHR_XLIB_SURFACE_EXTENSION_NAME};
 std::vector<const char*> device_ext={VK_KHR_SWAPCHAIN_EXTENSION_NAME};
 std::thread::id platform=std::this_thread::get_id();std::mutex tasks_mutex;std::priority_queue<Task> tasks;
 std::atomic<unsigned> presents{0};std::vector<uint64_t> present_times;std::mutex stats_mutex;
 FlutterEngine engine=nullptr;FlutterEngineAOTData aot=nullptr;
 Host(int W,int H):w(W),h(H){}
 void Init(){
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
  VkSwapchainCreateInfoKHR sw{VK_STRUCTURE_TYPE_SWAPCHAIN_CREATE_INFO_KHR};sw.surface=surface;sw.minImageCount=std::max(2u,caps.minImageCount);if(caps.maxImageCount)sw.minImageCount=std::min(sw.minImageCount,caps.maxImageCount);sw.imageFormat=format;sw.imageColorSpace=it->colorSpace;sw.imageExtent={uint32_t(w),uint32_t(h)};sw.imageArrayLayers=1;sw.imageUsage=VK_IMAGE_USAGE_COLOR_ATTACHMENT_BIT;sw.imageSharingMode=VK_SHARING_MODE_EXCLUSIVE;sw.preTransform=caps.currentTransform;sw.compositeAlpha=VK_COMPOSITE_ALPHA_OPAQUE_BIT_KHR;if(!(caps.supportedCompositeAlpha&sw.compositeAlpha))sw.compositeAlpha=VkCompositeAlphaFlagBitsKHR(caps.supportedCompositeAlpha&-caps.supportedCompositeAlpha);sw.presentMode=VK_PRESENT_MODE_FIFO_KHR;sw.clipped=VK_TRUE;VKCHECK(vkCreateSwapchainKHR(device,&sw,nullptr,&swap));
  uint32_t count=0;VKCHECK(vkGetSwapchainImagesKHR(device,swap,&count,nullptr));images.resize(count);VKCHECK(vkGetSwapchainImagesKHR(device,swap,&count,images.data()));
  VkFenceCreateInfo fi{VK_STRUCTURE_TYPE_FENCE_CREATE_INFO};VKCHECK(vkCreateFence(device,&fi,nullptr,&acquire_fence));VkSemaphoreCreateInfo si{VK_STRUCTURE_TYPE_SEMAPHORE_CREATE_INFO};render_done.resize(count);for(auto &sem:render_done)VKCHECK(vkCreateSemaphore(device,&si,nullptr,&sem));
  VkCommandPoolCreateInfo pi{VK_STRUCTURE_TYPE_COMMAND_POOL_CREATE_INFO};pi.flags=VK_COMMAND_POOL_CREATE_RESET_COMMAND_BUFFER_BIT;pi.queueFamilyIndex=family;VKCHECK(vkCreateCommandPool(device,&pi,nullptr,&pool));VkCommandBufferAllocateInfo ai{VK_STRUCTURE_TYPE_COMMAND_BUFFER_ALLOCATE_INFO};ai.commandPool=pool;ai.level=VK_COMMAND_BUFFER_LEVEL_PRIMARY;ai.commandBufferCount=1;VKCHECK(vkAllocateCommandBuffers(device,&ai,&cmd));
  fprintf(stderr,"VK_SWAPCHAIN images=%u size=%dx%d format=%d FIFO\n",count,w,h,int(format));
 }
 FlutterVulkanImage Acquire(const FlutterFrameInfo* f){
  if(f->size.width!=(uint32_t)w||f->size.height!=(uint32_t)h){fprintf(stderr,"Unexpected surface size %u %u\n",f->size.width,f->size.height);abort();}
  VKCHECK(vkResetFences(device,1,&acquire_fence));VkResult r=vkAcquireNextImageKHR(device,swap,UINT64_MAX,VK_NULL_HANDLE,acquire_fence,&idx);if(r!=VK_SUCCESS&&r!=VK_SUBOPTIMAL_KHR){fprintf(stderr,"Acquire failed %d\n",int(r));abort();}VKCHECK(vkWaitForFences(device,1,&acquire_fence,VK_TRUE,UINT64_MAX));
  FlutterVulkanImage out{};out.struct_size=sizeof(out);out.image=reinterpret_cast<uint64_t>(images[idx]);out.format=format;return out;
 }
 bool Present(const FlutterVulkanImage* img){
  if(img->image!=reinterpret_cast<uint64_t>(images[idx]))abort();
  // P1 conservative synchronization isolates correctness; not a performance baseline.
  std::lock_guard<std::mutex> guard(queue_mutex);
  VKCHECK(vkResetCommandBuffer(cmd,0));VkCommandBufferBeginInfo bi{VK_STRUCTURE_TYPE_COMMAND_BUFFER_BEGIN_INFO};bi.flags=VK_COMMAND_BUFFER_USAGE_ONE_TIME_SUBMIT_BIT;VKCHECK(vkBeginCommandBuffer(cmd,&bi));
  VkImageMemoryBarrier barrier{VK_STRUCTURE_TYPE_IMAGE_MEMORY_BARRIER};barrier.srcAccessMask=VK_ACCESS_COLOR_ATTACHMENT_WRITE_BIT;barrier.oldLayout=VK_IMAGE_LAYOUT_COLOR_ATTACHMENT_OPTIMAL;barrier.newLayout=VK_IMAGE_LAYOUT_PRESENT_SRC_KHR;barrier.srcQueueFamilyIndex=VK_QUEUE_FAMILY_IGNORED;barrier.dstQueueFamilyIndex=VK_QUEUE_FAMILY_IGNORED;barrier.image=images[idx];barrier.subresourceRange={VK_IMAGE_ASPECT_COLOR_BIT,0,1,0,1};
  vkCmdPipelineBarrier(cmd,VK_PIPELINE_STAGE_COLOR_ATTACHMENT_OUTPUT_BIT,VK_PIPELINE_STAGE_BOTTOM_OF_PIPE_BIT,0,0,nullptr,0,nullptr,1,&barrier);VKCHECK(vkEndCommandBuffer(cmd));
  VkSubmitInfo sub{VK_STRUCTURE_TYPE_SUBMIT_INFO};sub.commandBufferCount=1;sub.pCommandBuffers=&cmd;sub.signalSemaphoreCount=1;sub.pSignalSemaphores=&render_done[idx];VKCHECK(vkQueueSubmit(queue,1,&sub,VK_NULL_HANDLE));
  VkPresentInfoKHR p{VK_STRUCTURE_TYPE_PRESENT_INFO_KHR};p.waitSemaphoreCount=1;p.pWaitSemaphores=&render_done[idx];p.swapchainCount=1;p.pSwapchains=&swap;p.pImageIndices=&idx;VkResult r=vkQueuePresentKHR(queue,&p);if(r!=VK_SUCCESS&&r!=VK_SUBOPTIMAL_KHR){fprintf(stderr,"Present failed %d\n",int(r));return false;}VKCHECK(vkQueueWaitIdle(queue));presents++;{std::lock_guard<std::mutex> g(stats_mutex);present_times.push_back(FlutterEngineGetCurrentTime());}return true;
 }
 void Destroy(){
  VKCHECK(vkDeviceWaitIdle(device));vkDestroyCommandPool(device,pool,nullptr);for(auto sem:render_done)vkDestroySemaphore(device,sem,nullptr);vkDestroyFence(device,acquire_fence,nullptr);vkDestroySwapchainKHR(device,swap,nullptr);vkDestroyDevice(device,nullptr);vkDestroySurfaceKHR(instance,surface,nullptr);vkDestroyInstance(instance,nullptr);XDestroyWindow(d,window);XCloseDisplay(d);
 }
};
int main(int argc,char**argv){
 bool aot=FlutterEngineRunsAOTCompiledDartCode();if(argc==2&&!strcmp(argv[1],"--mode")){printf("%s\n",aot?"AOT":"JIT");return 0;}
 if(argc!=4){fprintf(stderr,"Usage: host assets icu app.so\n");return 2;}
 const int w=atoi(getenv("DIRECT_WIDTH")),h=atoi(getenv("DIRECT_HEIGHT")),n=atoi(getenv("DIRECT_COUNT"));std::string dir=getenv("DIRECT_OUT");Host host(w,h);host.Init();fprintf(stderr,"ENGINE_MODE %s\n",aot?"AOT":"JIT");
 FlutterRendererConfig config{};config.type=kVulkan;config.vulkan.struct_size=sizeof(config.vulkan);config.vulkan.version=VK_API_VERSION_1_1;config.vulkan.instance=host.instance;config.vulkan.physical_device=host.phys;config.vulkan.device=host.device;config.vulkan.queue_family_index=host.family;config.vulkan.queue=host.queue;config.vulkan.enabled_instance_extension_count=host.instance_ext.size();config.vulkan.enabled_instance_extensions=const_cast<const char**>(host.instance_ext.data());config.vulkan.enabled_device_extension_count=host.device_ext.size();config.vulkan.enabled_device_extensions=host.device_ext.data();config.vulkan.get_instance_proc_address_callback=Proc;config.vulkan.get_next_image_callback=[](void*p,const FlutterFrameInfo*f){return ((Host*)p)->Acquire(f);};config.vulkan.present_image_callback=[](void*p,const FlutterVulkanImage*i){return ((Host*)p)->Present(i);};
 FlutterTaskRunnerDescription runner{};runner.struct_size=sizeof(runner);runner.user_data=&host;runner.identifier=1;runner.runs_task_on_current_thread_callback=[](void*p){return std::this_thread::get_id()==((Host*)p)->platform;};runner.post_task_callback=[](FlutterTask task,uint64_t at,void*p){auto*h=(Host*)p;std::lock_guard<std::mutex> g(h->tasks_mutex);h->tasks.push({at,task});};FlutterCustomTaskRunners runners{};runners.struct_size=sizeof(runners);runners.platform_task_runner=&runner;
 const char* flags[]={"cavetto-vulkan","--enable-impeller",nullptr};FlutterProjectArgs args{};args.struct_size=sizeof(args);args.assets_path=argv[1];args.icu_data_path=argv[2];args.command_line_argc=2;args.command_line_argv=flags;args.custom_task_runners=&runners;args.shutdown_dart_vm_when_done=true;args.log_message_callback=[](const char*tag,const char*msg,void*){fprintf(stderr,"%s: %s\n",tag?tag:"flutter",msg?msg:"");};
 if(aot){FlutterEngineAOTDataSource source{};source.type=kFlutterEngineAOTDataSourceTypeElfPath;source.elf_path=argv[3];FLCHECK(FlutterEngineCreateAOTData(&source,&host.aot));args.aot_data=host.aot;}
 FLCHECK(FlutterEngineRun(FLUTTER_ENGINE_VERSION,&config,&args,&host,&host.engine));FlutterEngineDisplay display{};display.struct_size=sizeof(display);display.single_display=true;display.display_id=0;display.refresh_rate=60;display.width=w;display.height=h;display.device_pixel_ratio=1;FLCHECK(FlutterEngineNotifyDisplayUpdate(host.engine,kFlutterEngineDisplaysUpdateTypeStartup,&display,1));FlutterWindowMetricsEvent ev{};ev.struct_size=sizeof(ev);ev.width=w;ev.height=h;ev.pixel_ratio=1.0;ev.display_id=0;ev.view_id=0;FLCHECK(FlutterEngineSendWindowMetricsEvent(host.engine,&ev));
 std::string id=std::to_string(w)+"-"+std::to_string(h)+"-"+std::to_string(n),ack=dir+"/ack-"+id;auto start=std::chrono::steady_clock::now();
 while(!std::filesystem::exists(ack)){
  while(XPending(host.d)){XEvent e;XNextEvent(host.d,&e);}
  FlutterTask task{};bool have=false;{std::lock_guard<std::mutex> g(host.tasks_mutex);if(!host.tasks.empty()&&host.tasks.top().at<=FlutterEngineGetCurrentTime()){task=host.tasks.top().task;host.tasks.pop();have=true;}}
  if(have)FLCHECK(FlutterEngineRunTask(host.engine,&task));else std::this_thread::sleep_for(std::chrono::microseconds(250));
  if(std::chrono::steady_clock::now()-start>std::chrono::seconds(80)){fprintf(stderr,"P1_TIMEOUT presents=%u\n",host.presents.load());return 3;}
 }
 FLCHECK(FlutterEngineShutdown(host.engine));if(host.aot)FLCHECK(FlutterEngineCollectAOTData(host.aot));fprintf(stderr,"P1_VULKAN_PRESENTS %u\n",host.presents.load());std::ofstream f(dir+"/vk-present-"+id+".csv");f<<"present_ns\n";for(auto t:host.present_times)f<<t<<"\n";f.close();host.Destroy();puts("P1_CLEAN_SHUTDOWN");return 0;
}