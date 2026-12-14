// Shared Vulkan device, immutable native producer buffers per Scene revision.
// Keep both revisions alive until final GPU completion/engine shutdown.
extern "C" void cavetto_fixture_prepare(void*,uint32_t);
extern "C" const uint8_t* cavetto_fixture_data(const void*,uint32_t);
extern "C" size_t cavetto_fixture_bytes(const void*,uint32_t);
extern "C" uint64_t cavetto_fixture_count(const void*,uint32_t);
extern "C" float cavetto_fixture_gamma(uint32_t);
struct Resource{VkBuffer buffer=VK_NULL_HANDLE;VkDeviceMemory memory=VK_NULL_HANDLE;uint64_t size=0,payload=0,allocation=0;};
static std::vector<Resource> resources;
static Resource current[7];
static uint64_t resource_native_bytes[7]{};
static uint64_t resource_live=0,resource_peak=0;
static int resource_phase=-1;
static constexpr uint64_t UBO_RANGE=6144;
struct PathBatch{uint32_t first,count,paint_offset,curve_offset;};
static std::vector<PathBatch> path_batches;
static Resource UploadResource(Host& h,const uint8_t* ptr,uint64_t len,uint64_t padded){
 Resource res;res.size=padded;res.payload=len;if(!len)return res;VkBufferCreateInfo bi{VK_STRUCTURE_TYPE_BUFFER_CREATE_INFO};bi.size=padded;bi.usage=VK_BUFFER_USAGE_VERTEX_BUFFER_BIT|VK_BUFFER_USAGE_TRANSFER_SRC_BIT|VK_BUFFER_USAGE_STORAGE_BUFFER_BIT|VK_BUFFER_USAGE_UNIFORM_BUFFER_BIT;bi.sharingMode=VK_SHARING_MODE_EXCLUSIVE;VKCHECK(vkCreateBuffer(h.device,&bi,nullptr,&res.buffer));
 VkMemoryRequirements req{};vkGetBufferMemoryRequirements(h.device,res.buffer,&req);VkPhysicalDeviceMemoryProperties props{};vkGetPhysicalDeviceMemoryProperties(h.phys,&props);uint32_t type=UINT32_MAX;
 for(uint32_t j=0;j<props.memoryTypeCount;j++)if((req.memoryTypeBits&(1u<<j))&&(props.memoryTypes[j].propertyFlags&VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT)){type=j;if(props.memoryTypes[j].propertyFlags&VK_MEMORY_PROPERTY_HOST_COHERENT_BIT)break;}
 if(type==UINT32_MAX)abort();VkMemoryAllocateInfo ai{VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO};ai.allocationSize=req.size;ai.memoryTypeIndex=type;VKCHECK(vkAllocateMemory(h.device,&ai,nullptr,&res.memory));VKCHECK(vkBindBufferMemory(h.device,res.buffer,res.memory,0));
 void*mapped=nullptr;VKCHECK(vkMapMemory(h.device,res.memory,0,VK_WHOLE_SIZE,0,&mapped));memcpy(mapped,ptr,len);if(padded>len)memset(static_cast<uint8_t*>(mapped)+len,0,padded-len);
 if(!(props.memoryTypes[type].propertyFlags&VK_MEMORY_PROPERTY_HOST_COHERENT_BIT)){VkMappedMemoryRange fr{VK_STRUCTURE_TYPE_MAPPED_MEMORY_RANGE};fr.memory=res.memory;fr.offset=0;fr.size=VK_WHOLE_SIZE;VKCHECK(vkFlushMappedMemoryRanges(h.device,1,&fr));}vkUnmapMemory(h.device,res.memory);
 res.allocation=req.size;resource_live+=req.size;resource_peak=std::max(resource_peak,resource_live);resources.push_back(res);return res;
}
static void DestroyResources(VkDevice device){
 const size_t count=resources.size();for(auto r:resources){vkDestroyBuffer(device,r.buffer,nullptr);vkFreeMemory(device,r.memory,nullptr);resource_live-=r.allocation;}
 resources.clear();fprintf(stderr,"R6_RES_CLEANUP allocated=%zu freed=%zu live=%llu peak=%llu\n",count,count,(unsigned long long)resource_live,(unsigned long long)resource_peak);if(resource_live)abort();
}
extern "C" __attribute__((visibility("default"))) void cavetto_resource_prepare(int phase){
 if(phase!=resource_phase+1||phase>1){fprintf(stderr,"R6_FAIL revision\n");abort();}
 resource_phase=phase;cavetto_fixture_prepare(scene_owner,phase);std::lock_guard<std::mutex> guard(scene_buffer_mutex);active_scene_buffers.clear();
 for(uint32_t k=0;k<7;k++){
  auto bytes=cavetto_fixture_bytes(scene_owner,k);auto padded=(k==2||k==3)?((bytes+15)&~uint64_t(15)):bytes;if(bytes&&(k==2||k==3)&&getenv("PATH_MODE")&&!strcmp(getenv("PATH_MODE"),"ubo"))padded+=UBO_RANGE;current[k]=UploadResource(*gpu_host,cavetto_fixture_data(scene_owner,k),bytes,padded);resource_native_bytes[k]+=bytes;
  if(bytes&&(k==0||k==1||k==4||k==5))active_scene_buffers.push_back(current[k].buffer);
 }
 fprintf(stderr,"R6_RESOURCE_REVISION phase=%d scene_bytes=%llu curves=%llu paints=%llu atlas_staging=%llu\n",phase,(unsigned long long)(current[0].size+current[1].size+current[4].size+current[5].size),(unsigned long long)current[2].size,(unsigned long long)current[3].size,(unsigned long long)current[6].size);
}
extern "C" __attribute__((visibility("default"))) uint64_t cavetto_resource_handle(int k){if(k<0||k>=7)abort();return reinterpret_cast<uint64_t>(current[k].buffer);}
extern "C" __attribute__((visibility("default"))) uint64_t cavetto_resource_size(int k){if(k<0||k>=7)abort();return current[k].size;}
extern "C" __attribute__((visibility("default"))) uint64_t cavetto_resource_total(int k){if(k<0||k>=7)abort();return resource_native_bytes[k];}
extern "C" __attribute__((visibility("default"))) const uint8_t* cavetto_resource_metadata(){return cavetto_fixture_data(scene_owner,7);}
extern "C" __attribute__((visibility("default"))) uint64_t cavetto_resource_metadata_size(){return cavetto_fixture_bytes(scene_owner,7);}
extern "C" __attribute__((visibility("default"))) uint64_t cavetto_resource_count(int k){if(k==10)return resource_peak;if(k==11)return resources.size();return cavetto_fixture_count(scene_owner,k);}
extern "C" __attribute__((visibility("default"))) float cavetto_resource_gamma(int k){return cavetto_fixture_gamma(k);}

extern "C" __attribute__((visibility("default"))) uint64_t cavetto_resource_payload(int k){if(k<0||k>=7)abort();return current[k].payload;}
extern "C" __attribute__((visibility("default"))) const uint32_t* cavetto_path_batches(uint32_t alignment){
 if(!alignment||alignment%16)abort();VkPhysicalDeviceProperties pp{};vkGetPhysicalDeviceProperties(gpu_host->phys,&pp);
 if(UBO_RANGE>pp.limits.maxUniformBufferRange||alignment%pp.limits.minUniformBufferOffsetAlignment)abort();
 path_batches.clear();const auto* tiles=cavetto_fixture_data(scene_owner,1);size_t len=cavetto_fixture_bytes(scene_owner,1);if(len%56)abort();
 uint64_t pmin=0,pmax=0,cmin=0,cmax=0;uint32_t first=0,num=0;
 auto base=[&](uint64_t n){return n/alignment*alignment;};
 auto append=[&](){if(!num)return;uint64_t pb=base(pmin),cb=base(cmin);if(pmax-pb>UBO_RANGE||cmax-cb>UBO_RANGE||pb+UBO_RANGE>current[3].size||cb+UBO_RANGE>current[2].size)abort();path_batches.push_back({first,num,uint32_t(pb),uint32_t(cb)});};
 for(uint32_t i=0;i<len/56;i++){uint32_t header[4];memcpy(header,tiles+i*56,16);
  uint64_t p0=uint64_t(header[0])*112,p1=p0+112,c0=uint64_t(header[1])*40,c1=(uint64_t(header[1])+header[2])*40;
  // Round to the vector boundary so each last texel/vec4 load is fully in range.
  c0&=~uint64_t(15);c1=(c1+15)&~uint64_t(15);
  if(p1>current[3].payload||c1>current[2].size)abort();
  uint64_t np0=num?std::min(pmin,p0):p0,np1=num?std::max(pmax,p1):p1,nc0=num?std::min(cmin,c0):c0,nc1=num?std::max(cmax,c1):c1;
  if(num&&(np1-base(np0)>UBO_RANGE||nc1-base(nc0)>UBO_RANGE)){append();num=0;}
  if(!num){first=i;pmin=p0;pmax=p1;cmin=c0;cmax=c1;}else{pmin=np0;pmax=np1;cmin=nc0;cmax=nc1;}num++;
 }
 append();return reinterpret_cast<const uint32_t*>(path_batches.data());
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
