// R6.1: one persistently mapped producer VkBuffer per acquired swapchain image.
// The already-validated Host::Acquire waits that image's consumer fence before
// any write or retirement. This is not a modulo ring without completion proof.
struct DirtySpan { uint32_t first,count; };
extern "C" void cavetto_scene_step(void*,uint32_t);
extern "C" const DirtySpan* cavetto_scene_spans(const void*);
extern "C" size_t cavetto_scene_span_count(const void*);
extern "C" uint64_t cavetto_scene_meta(const void*,uint32_t);
extern "C" void cavetto_scene_expected(const void*,const char*);
struct DynSlot {VkBuffer buffer=VK_NULL_HANDLE;VkDeviceMemory memory=VK_NULL_HANDLE;uint8_t* mapped=nullptr;uint64_t capacity=0,allocated=0,generation=0;bool coherent=false;int last=-1;};
struct DynRev{int tick;std::vector<DirtySpan> spans;};
struct DynFrame {uint64_t tick=0,records=0,logical=0,united=0,bytes=0,calls=0,flush_bytes=0,flush_calls=0,mutate_ns=0,plan_ns=0,copy_ns=0,allocate_ns=0,slot=0,generation=0,capacity=0,live=0,allocs=0,frees=0,verified=0,full_reason=0,fence_checked=0;};
static std::vector<DynSlot> dyn_slots;
static std::deque<DynRev> dyn_journal;
static std::vector<DynFrame> dyn_frames;
static uint64_t dyn_allocs=0,dyn_frees=0,dyn_live=0,dyn_peak=0,dyn_gen=0;
static uint64_t dyn_current_capacity=0,dyn_current_generation=0;
static bool dyn_validation=false;
static std::string dyn_mode;
static uint64_t Now(){return FlutterEngineGetCurrentTime();}
static uint64_t Rounded(uint64_t n){uint64_t s=256;while(s<n){if(s>UINT64_MAX/2)abort();s*=2;}return s;}
static void DestroySlot(VkDevice device,DynSlot&s){
 if(!s.buffer)return;
 if(s.mapped)vkUnmapMemory(device,s.memory);
 vkDestroyBuffer(device,s.buffer,nullptr);vkFreeMemory(device,s.memory,nullptr);
 if(dyn_live<s.allocated)abort();dyn_live-=s.allocated;dyn_frees++;s=DynSlot{};
}
static void destroy_dynamic_slots(VkDevice device){
 for(auto &s:dyn_slots)DestroySlot(device,s);
 fprintf(stderr,"DYN_CLEANUP allocs=%llu frees=%llu live=%llu peak=%llu\n",(unsigned long long)dyn_allocs,(unsigned long long)dyn_frees,(unsigned long long)dyn_live,(unsigned long long)dyn_peak);
 if(dyn_live||dyn_allocs!=dyn_frees)abort();
}
static void InitSlot(Host&h,DynSlot&s,uint64_t capacity){
 s.capacity=capacity;s.generation=++dyn_gen;
 VkBufferCreateInfo bi{VK_STRUCTURE_TYPE_BUFFER_CREATE_INFO};bi.size=capacity;bi.usage=VK_BUFFER_USAGE_STORAGE_BUFFER_BIT|VK_BUFFER_USAGE_VERTEX_BUFFER_BIT|VK_BUFFER_USAGE_TRANSFER_DST_BIT;bi.sharingMode=VK_SHARING_MODE_EXCLUSIVE;VKCHECK(vkCreateBuffer(h.device,&bi,nullptr,&s.buffer));
 VkMemoryRequirements req{};vkGetBufferMemoryRequirements(h.device,s.buffer,&req);VkPhysicalDeviceMemoryProperties props{};vkGetPhysicalDeviceMemoryProperties(h.phys,&props);uint32_t type=UINT32_MAX;
 for(uint32_t j=0;j<props.memoryTypeCount;j++)if((req.memoryTypeBits&(1u<<j))&&(props.memoryTypes[j].propertyFlags&VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT)){type=j;if(props.memoryTypes[j].propertyFlags&VK_MEMORY_PROPERTY_HOST_COHERENT_BIT)break;}
 if(type==UINT32_MAX){fprintf(stderr,"DYN_FAIL no host visible memory\n");abort();}
 s.coherent=(props.memoryTypes[type].propertyFlags&VK_MEMORY_PROPERTY_HOST_COHERENT_BIT)!=0;
 VkMemoryAllocateInfo ai{VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO};ai.allocationSize=req.size;ai.memoryTypeIndex=type;VKCHECK(vkAllocateMemory(h.device,&ai,nullptr,&s.memory));VKCHECK(vkBindBufferMemory(h.device,s.buffer,s.memory,0));
 void* p=nullptr;VKCHECK(vkMapMemory(h.device,s.memory,0,VK_WHOLE_SIZE,0,&p));s.mapped=static_cast<uint8_t*>(p);s.allocated=req.size;dyn_live+=req.size;dyn_peak=std::max(dyn_peak,dyn_live);dyn_allocs++;
}
using ByteRange=std::pair<uint64_t,uint64_t>;
static std::vector<ByteRange> Merge(std::vector<ByteRange> ranges,uint64_t end){
 std::sort(ranges.begin(),ranges.end());std::vector<ByteRange> r;
 for(auto v:ranges){if(v.first>=end)continue;v.second=std::min(v.second,end);if(v.second<=v.first)continue;if(!r.empty()&&r.back().second>=v.first)r.back().second=std::max(r.back().second,v.second);else r.push_back(v);}return r;
}
extern "C" __attribute__((visibility("default"))) uint64_t cavetto_dynamic_prepare(uint32_t tick){
 auto &h=*gpu_host;DynFrame f;f.tick=tick;f.slot=h.idx;
 if(tick!=dyn_frames.size()||h.presents.load()!=tick||direct_acquires.load()!=tick+1)abort();
 if(dyn_slots.empty()){dyn_slots.resize(h.images.size());dyn_validation=std::string(getenv("DYNAMIC_VALIDATE"))=="1";dyn_mode=getenv("DRAW_MODE");}
 auto &slot=dyn_slots[h.idx];auto before=Now();
 if(slot.last>=0){if(h.fence_serial[h.idx]!=uint64_t(slot.last+1)||vkGetFenceStatus(h.device,h.cmd_fences[h.idx])!=VK_SUCCESS){fprintf(stderr,"DYN_FAIL unsafe slot reuse\n");abort();}f.fence_checked=1;}
 cavetto_scene_step(scene_owner,tick);const uint8_t* src=cavetto_scene_data(scene_owner);uint64_t required=cavetto_scene_bytes(scene_owner);if(required==0||required%160)abort();f.records=required/160;
 auto ptr=cavetto_scene_spans(scene_owner);size_t count=cavetto_scene_span_count(scene_owner);
 for(size_t i=0;i<count;i++){auto x=ptr[i];if(!x.count||uint64_t(x.first+x.count)*160>required)abort();f.logical+=uint64_t(x.count)*160;}
 // Full-upload baseline must not pay the cost of a dirty journal it never uses.
 if(dyn_mode!="dyn_full"){std::vector<DirtySpan> spans(ptr,ptr+count);dyn_journal.push_back({int(tick),std::move(spans)});while(dyn_journal.size()>32)dyn_journal.pop_front();}
 auto after_mut=Now();f.mutate_ns=after_mut-before;
 bool reallocate=slot.capacity<required || slot.capacity>required*4;
 if(reallocate){DestroySlot(h.device,slot);InitSlot(h,slot,Rounded(required));f.full_reason=1;}
 auto after_alloc=Now();f.allocate_ns=after_alloc-after_mut;
 std::vector<ByteRange> plan;
 if(!f.full_reason && dyn_mode=="dyn_full")f.full_reason=3;
 if(!f.full_reason && (slot.last<0||dyn_journal.front().tick>slot.last+1))f.full_reason=2;
 if(!f.full_reason){
  for(const auto &rev:dyn_journal)if(rev.tick>slot.last)for(auto sp:rev.spans)plan.emplace_back(uint64_t(sp.first)*160,uint64_t(sp.first+sp.count)*160);
  plan=Merge(std::move(plan),required);
  for(auto r:plan)f.united+=r.second-r.first;
  if(dyn_mode=="dyn_adaptive"&&(plan.size()>128||f.united*100>=required*55))f.full_reason=4;
  else if(dyn_mode!="dyn_dirty"&&dyn_mode!="dyn_adaptive")abort();
 }
 if(f.full_reason)plan={{0,required}};
 auto after_plan=Now();f.plan_ns=after_plan-after_alloc;
 for(auto r:plan){memcpy(slot.mapped+r.first,src+r.first,r.second-r.first);f.bytes+=r.second-r.first;f.calls++;}
 if(!slot.coherent&&!plan.empty()){
  VkPhysicalDeviceProperties props{};vkGetPhysicalDeviceProperties(h.phys,&props);uint64_t atom=props.limits.nonCoherentAtomSize;std::vector<ByteRange> aligned;
  for(auto r:plan)aligned.emplace_back((r.first/atom)*atom,((r.second+atom-1)/atom)*atom);
  aligned=Merge(std::move(aligned),slot.allocated);
  std::vector<VkMappedMemoryRange> rs;
  for(auto r:aligned){VkMappedMemoryRange range{VK_STRUCTURE_TYPE_MAPPED_MEMORY_RANGE};range.memory=slot.memory;range.offset=r.first;range.size=(r.second==slot.allocated?VK_WHOLE_SIZE:r.second-r.first);rs.push_back(range);f.flush_bytes+=r.second-r.first;}
  VKCHECK(vkFlushMappedMemoryRanges(h.device,rs.size(),rs.data()));f.flush_calls=1;
 }
 f.copy_ns=Now()-after_plan;
 // Diagnostic CPU memory comparison only during smoke, NEVER in timed matrix.
 if(dyn_validation){if(memcmp(slot.mapped,src,required)!=0){fprintf(stderr,"DYN_FAIL stale/incomplete update tick=%u slot=%u\n",tick,h.idx);abort();}f.verified=required;}
 slot.last=tick;producer_buffer=slot.buffer;dyn_current_capacity=slot.capacity;dyn_current_generation=slot.generation;
 f.generation=slot.generation;f.capacity=slot.capacity;f.live=dyn_live;f.allocs=dyn_allocs;f.frees=dyn_frees;dyn_frames.push_back(f);
 return reinterpret_cast<uint64_t>(producer_buffer);
}
extern "C" __attribute__((visibility("default"))) uint64_t cavetto_dynamic_capacity(){return dyn_current_capacity;}
extern "C" __attribute__((visibility("default"))) uint64_t cavetto_dynamic_generation(){return dyn_current_generation;}
extern "C" __attribute__((visibility("default"))) uint64_t cavetto_dynamic_meta(int field){if(field<4)return cavetto_scene_meta(scene_owner,field);if(field==4)return dyn_peak;if(field==5)return dyn_allocs;if(field==6)return dyn_frees;if(field==7)return dyn_slots.size();abort();}
extern "C" __attribute__((visibility("default"))) void cavetto_dynamic_dump(){
 auto &h=*gpu_host;auto n=getenv("DIRECT_COUNT");std::string id=std::to_string(h.w)+"-"+std::to_string(h.h)+"-"+n,dir=getenv("DIRECT_OUT");
 cavetto_scene_expected(scene_owner,(dir+"/expected-"+id+".rgb").c_str());
 std::ofstream csv(dir+"/dynamic-"+id+".csv");csv<<"tick,records,logical_dirty_bytes,union_dirty_bytes,copied_bytes,copy_calls,flush_bytes,flush_calls,mutate_ns,plan_ns,copy_ns,allocate_ns,slot,generation,capacity,live,allocs,frees,verified_bytes,full_reason,fence_checked\n";
 for(auto &f:dyn_frames)csv<<f.tick<<","<<f.records<<","<<f.logical<<","<<f.united<<","<<f.bytes<<","<<f.calls<<","<<f.flush_bytes<<","<<f.flush_calls<<","<<f.mutate_ns<<","<<f.plan_ns<<","<<f.copy_ns<<","<<f.allocate_ns<<","<<f.slot<<","<<f.generation<<","<<f.capacity<<","<<f.live<<","<<f.allocs<<","<<f.frees<<","<<f.verified<<","<<f.full_reason<<","<<f.fence_checked<<"\n";
 csv.flush();
}
