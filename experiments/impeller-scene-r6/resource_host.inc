// Shared Vulkan device, immutable native producer buffers per Scene revision.
// Keep both revisions alive until final GPU completion/engine shutdown.
extern "C" void cavetto_fixture_prepare(void*,uint32_t);
extern "C" const uint8_t* cavetto_fixture_data(const void*,uint32_t);
extern "C" size_t cavetto_fixture_bytes(const void*,uint32_t);
extern "C" uint64_t cavetto_fixture_count(const void*,uint32_t);
extern "C" float cavetto_fixture_gamma(uint32_t);
// Persistent mapped slots; reuse only after consumer fence completion.
struct Resource{VkBuffer buffer=VK_NULL_HANDLE;VkDeviceMemory memory=VK_NULL_HANDLE;uint8_t* mapped=nullptr;uint64_t size=0,payload=0,allocation=0,capacity=0,last_serial=0,generation=0;bool coherent=false;};
static std::deque<Resource> pools[9];
static Resource* current[9]{};
static uint64_t resource_versions[9]{},resource_native_bytes[9]{},resource_compare_bytes[9]{},resource_zero_bytes[9]{};
static uint64_t resource_live=0,resource_peak=0,resource_allocations=0,resource_retirements=0,resource_reuses=0;
static int resource_phase=-1;static uint64_t batch_metadata_staging=0;
static constexpr uint64_t UBO_RANGE=6144;
struct PathBatch{uint32_t first,count,paint_offset,curve_offset;};static std::vector<PathBatch> path_batches;
static uint64_t Grow(uint64_t n){uint64_t v=64;while(v<n){if(v>UINT64_MAX/2)abort();v*=2;}return v;}
static void FreeResource(VkDevice device,Resource& res){
 if(!res.buffer)return;vkUnmapMemory(device,res.memory);vkDestroyBuffer(device,res.buffer,nullptr);vkFreeMemory(device,res.memory,nullptr);resource_live-=res.allocation;res={};resource_retirements++;
}
static Resource NewResource(Host& h,uint64_t capacity){
 Resource res;res.capacity=capacity;VkBufferCreateInfo bi{VK_STRUCTURE_TYPE_BUFFER_CREATE_INFO};bi.size=capacity;bi.usage=VK_BUFFER_USAGE_VERTEX_BUFFER_BIT|VK_BUFFER_USAGE_TRANSFER_SRC_BIT|VK_BUFFER_USAGE_STORAGE_BUFFER_BIT|VK_BUFFER_USAGE_UNIFORM_BUFFER_BIT;bi.sharingMode=VK_SHARING_MODE_EXCLUSIVE;VKCHECK(vkCreateBuffer(h.device,&bi,nullptr,&res.buffer));
 VkMemoryRequirements req{};vkGetBufferMemoryRequirements(h.device,res.buffer,&req);VkPhysicalDeviceMemoryProperties props{};vkGetPhysicalDeviceMemoryProperties(h.phys,&props);uint32_t type=UINT32_MAX;
 for(uint32_t j=0;j<props.memoryTypeCount;j++)if((req.memoryTypeBits&(1u<<j))&&(props.memoryTypes[j].propertyFlags&VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT)){type=j;if(props.memoryTypes[j].propertyFlags&VK_MEMORY_PROPERTY_HOST_COHERENT_BIT)break;}
 if(type==UINT32_MAX)abort();VkMemoryAllocateInfo ai{VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO};ai.allocationSize=req.size;ai.memoryTypeIndex=type;VKCHECK(vkAllocateMemory(h.device,&ai,nullptr,&res.memory));VKCHECK(vkBindBufferMemory(h.device,res.buffer,res.memory,0));
 void*m=nullptr;VKCHECK(vkMapMemory(h.device,res.memory,0,VK_WHOLE_SIZE,0,&m));res.mapped=static_cast<uint8_t*>(m);res.coherent=(props.memoryTypes[type].propertyFlags&VK_MEMORY_PROPERTY_HOST_COHERENT_BIT)!=0;
 res.allocation=req.size;resource_live+=req.size;resource_peak=std::max(resource_peak,resource_live);res.generation=++resource_allocations;return res;
}
static bool Same(Resource* r,const uint8_t* p,uint64_t n,uint64_t padded,uint32_t k){
 if(!r||r->payload!=n||r->size!=padded)return false;resource_compare_bytes[k]+=n;return memcmp(r->mapped,p,n)==0;
}
static Resource* UpdateResource(Host& h,uint32_t k,const uint8_t* ptr,uint64_t len,uint64_t padded,uint64_t serial,uint64_t done){
 auto* prev=current[k];if(prev)prev->last_serial=serial;
 if(!len){if(prev)resource_versions[k]++;return nullptr;}
 if(Same(prev,ptr,len,padded,k)){resource_reuses++;return prev;}
 resource_versions[k]++;auto& list=pools[k];Resource* best=nullptr;
 for(auto& r:list){if(r.buffer&&r.last_serial<=done&&r.capacity>=padded&&(!best||r.capacity<best->capacity))best=&r;}
 if(!best){for(auto& r:list)if(!r.buffer){r=NewResource(h,Grow(padded));best=&r;break;}}
 if(!best){list.push_back(NewResource(h,Grow(padded)));best=&list.back();}
 for(uint64_t off=0;off<len;){uint64_t amount=std::min<uint64_t>(64,len-off);bool initialized=off+amount<=best->payload;
  if(initialized)resource_compare_bytes[k]+=amount;
  if(!initialized||memcmp(best->mapped+off,ptr+off,amount)!=0){memcpy(best->mapped+off,ptr+off,amount);resource_native_bytes[k]+=amount;}off+=amount;
 }
 const uint64_t initialized_end=(k==2||k==3)?((len+15)&~uint64_t(15)):len;
 if(initialized_end>len){memset(best->mapped+len,0,initialized_end-len);resource_zero_bytes[k]+=initialized_end-len;}
 if(!best->coherent){VkMappedMemoryRange fr{VK_STRUCTURE_TYPE_MAPPED_MEMORY_RANGE};fr.memory=best->memory;fr.offset=0;fr.size=VK_WHOLE_SIZE;VKCHECK(vkFlushMappedMemoryRanges(h.device,1,&fr));}
 best->size=padded;best->payload=len;
 for(auto& r:list)if(&r!=best&&r.buffer&&r.last_serial<=done&&r.capacity<best->capacity/2)FreeResource(h.device,r);
 return best;
}
static void DestroyResources(VkDevice device){
 for(auto& pool:pools){for(auto& r:pool)FreeResource(device,r);pool.clear();}
 fprintf(stderr,"R6_RES_CLEANUP allocated=%llu freed=%llu live=%llu peak=%llu reused=%llu\n",(unsigned long long)resource_allocations,(unsigned long long)resource_retirements,(unsigned long long)resource_live,(unsigned long long)resource_peak,(unsigned long long)resource_reuses);
 fprintf(stderr,"R6_ATLAS_PHYSICAL_CLEANUP created=%llu destroyed=%llu live=%llu peak=%llu\n",(unsigned long long)cavetto_atlas_image_trace(0),(unsigned long long)cavetto_atlas_image_trace(1),(unsigned long long)cavetto_atlas_image_trace(2),(unsigned long long)cavetto_atlas_image_trace(3));if(resource_live||resource_allocations!=resource_retirements||cavetto_atlas_image_trace(2)!=0)abort();
}
extern "C" __attribute__((visibility("default"))) void cavetto_resource_prepare(int phase){
 if(phase!=resource_phase+1||phase>=210){fprintf(stderr,"R6_FAIL revision\n");abort();}
 resource_phase=phase;cavetto_fixture_prepare(scene_owner,phase);auto serial=gpu_host->presents.load();auto done=gpu_host->CompletedPresent();std::lock_guard<std::mutex> guard(scene_buffer_mutex);active_scene_buffers.clear();
 for(uint32_t k=0;k<8;k++){
  auto bytes=cavetto_fixture_bytes(scene_owner,k);auto padded=(k==2||k==3)?((bytes+15)&~uint64_t(15)):bytes;if(bytes&&(k==2||k==3)&&getenv("PATH_MODE")&&!strcmp(getenv("PATH_MODE"),"ubo"))padded+=UBO_RANGE;
  current[k]=UpdateResource(*gpu_host,k,cavetto_fixture_data(scene_owner,k),bytes,padded,serial,done);
  if(current[k]&&(k==0||k==1||k==4||k==5||k==7))active_scene_buffers.push_back(current[k]->buffer);
 }
 fprintf(stderr,"R6_RESOURCE_REVISION phase=%d completed=%llu live=%llu allocations=%llu\n",phase,(unsigned long long)done,(unsigned long long)resource_live,(unsigned long long)resource_allocations);
}
static Resource* at(int k){if(k<0||k>=9)abort();return current[k];}
extern "C" __attribute__((visibility("default"))) uint64_t cavetto_resource_handle(int k){return at(k)?reinterpret_cast<uint64_t>(at(k)->buffer):0;}
extern "C" __attribute__((visibility("default"))) uint64_t cavetto_resource_size(int k){return at(k)?at(k)->size:0;}
extern "C" __attribute__((visibility("default"))) uint64_t cavetto_resource_payload(int k){return at(k)?at(k)->payload:0;}
extern "C" __attribute__((visibility("default"))) uint64_t cavetto_resource_capacity(int k){return at(k)?at(k)->capacity:0;}
extern "C" __attribute__((visibility("default"))) uint64_t cavetto_resource_generation(int k){return at(k)?at(k)->generation:0;}
extern "C" __attribute__((visibility("default"))) uint64_t cavetto_resource_version(int k){if(k<0||k>=9)abort();return resource_versions[k];}
extern "C" __attribute__((visibility("default"))) int cavetto_resource_is_live(uint64_t generation){for(auto& p:pools)for(auto& r:p)if(r.buffer&&r.generation==generation)return 1;return 0;}
extern "C" __attribute__((visibility("default"))) uint64_t cavetto_resource_total(int k){if(k<0||k>=9)abort();return resource_native_bytes[k];}
extern "C" __attribute__((visibility("default"))) uint64_t cavetto_resource_compared(int k){if(k<0||k>=9)abort();return resource_compare_bytes[k];}
extern "C" __attribute__((visibility("default"))) uint64_t cavetto_resource_zeroed(int k){if(k<0||k>=9)abort();return resource_zero_bytes[k];}
extern "C" __attribute__((visibility("default"))) const uint8_t* cavetto_resource_metadata(){return cavetto_fixture_data(scene_owner,8);}
extern "C" __attribute__((visibility("default"))) uint64_t cavetto_resource_metadata_size(){return cavetto_fixture_bytes(scene_owner,8);}
extern "C" __attribute__((visibility("default"))) uint64_t cavetto_resource_count(int k){if(k==100)return resource_peak;if(k==101)return resource_allocations;if(k==102)return resource_retirements;if(k==103)return resource_reuses;if(k==104)return batch_metadata_staging;return cavetto_fixture_count(scene_owner,k);}
extern "C" __attribute__((visibility("default"))) float cavetto_resource_gamma(int k){return cavetto_fixture_gamma(k);}
extern "C" __attribute__((visibility("default"))) const uint32_t* cavetto_path_batches(uint32_t alignment){
 if(!alignment||alignment%16)abort();VkPhysicalDeviceProperties pp{};vkGetPhysicalDeviceProperties(gpu_host->phys,&pp);
 if(UBO_RANGE>pp.limits.maxUniformBufferRange||alignment%pp.limits.minUniformBufferOffsetAlignment)abort();
 path_batches.clear();const auto* tiles=cavetto_fixture_data(scene_owner,1);size_t len=cavetto_fixture_bytes(scene_owner,1);if(len%56)abort();
 uint64_t pmin=0,pmax=0,cmin=0,cmax=0;uint32_t first=0,num=0;
 auto base=[&](uint64_t n){return n/alignment*alignment;};
 auto append=[&](){if(!num)return;uint64_t pb=base(pmin),cb=base(cmin);if(pmax-pb>UBO_RANGE||cmax-cb>UBO_RANGE||pb+UBO_RANGE>current[3]->size||cb+UBO_RANGE>current[2]->size)abort();path_batches.push_back({first,num,uint32_t(pb),uint32_t(cb)});};
 const auto* spans=cavetto_fixture_data(scene_owner,11);auto span_bytes=cavetto_fixture_bytes(scene_owner,11);if(span_bytes%8||!span_bytes)abort();
 for(size_t off=0;off<span_bytes;off+=8){uint32_t span[2];memcpy(span,spans+off,8);if(uint64_t(span[0])+span[1]>len/56)abort();
 for(uint32_t i=span[0];i<span[0]+span[1];i++){if(num&&first+num!=i){append();num=0;}uint32_t header[4];memcpy(header,tiles+i*56,16);
  uint64_t p0=uint64_t(header[0])*112,p1=p0+112,c0=uint64_t(header[1])*40,c1=(uint64_t(header[1])+header[2])*40;
  // Round to the vector boundary so each last texel/vec4 load is fully in range.
  c0&=~uint64_t(15);c1=(c1+15)&~uint64_t(15);
  if(p1>current[3]->payload||c1>((current[2]->payload+15)&~uint64_t(15)))abort();
  uint64_t np0=num?std::min(pmin,p0):p0,np1=num?std::max(pmax,p1):p1,nc0=num?std::min(cmin,c0):c0,nc1=num?std::max(cmax,c1):c1;
  if(num&&(np1-base(np0)>UBO_RANGE||nc1-base(nc0)>UBO_RANGE)){append();num=0;}
  if(!num){first=i;pmin=p0;pmax=p1;cmin=c0;cmax=c1;}else{pmin=np0;pmax=np1;cmin=nc0;cmax=nc1;}num++;
 }
 }
 append();
 const uint64_t stride=alignment;std::vector<uint8_t> packed(stride*path_batches.size());
 for(size_t i=0;i<path_batches.size();i++){uint32_t offset[2]={path_batches[i].paint_offset/16,path_batches[i].curve_offset/16};memcpy(packed.data()+i*stride,offset,sizeof(offset));}
 batch_metadata_staging+=packed.size();
 const uint64_t serial=gpu_host->presents.load();const uint64_t done=gpu_host->CompletedPresent();
 current[8]=UpdateResource(*gpu_host,8,packed.data(),packed.size(),packed.size(),serial,done);
 return reinterpret_cast<const uint32_t*>(path_batches.data());
}
extern "C" __attribute__((visibility("default"))) uint64_t cavetto_path_batch_count(){return path_batches.size();}

// Fence for the last submitted consumer frame. Required before public GPU
// regional copy transitions an atlas already sampled by a previous frame.
extern "C" __attribute__((visibility("default"))) void cavetto_wait_resource_readers(){
 Host& h=*gpu_host;uint64_t serial=h.presents.load();if(!serial)return;
 std::lock_guard<std::mutex> guard(h.consumer_mutex);
 for(size_t i=0;i<h.fence_serial.size();i++)if(h.fence_serial[i]==serial){
  VKCHECK(vkWaitForFences(h.device,1,&h.cmd_fences[i],VK_TRUE,30000000000ull));h.MarkComplete(serial);return;
 }
 if(h.completed_serial<serial){fprintf(stderr,"R6_FAIL missing consumer fence\n");abort();}
}


extern "C" __attribute__((visibility("default"))) const uint8_t* cavetto_text_batches(){return cavetto_fixture_data(scene_owner,9);}
extern "C" __attribute__((visibility("default"))) uint64_t cavetto_text_batches_size(){return cavetto_fixture_bytes(scene_owner,9);}
extern "C" __attribute__((visibility("default"))) const uint8_t* cavetto_atlas_retired(){return cavetto_fixture_data(scene_owner,10);}
extern "C" __attribute__((visibility("default"))) uint64_t cavetto_atlas_retired_size(){return cavetto_fixture_bytes(scene_owner,10);}
