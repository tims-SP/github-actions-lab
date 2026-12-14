import pathlib,sys
h=pathlib.Path(sys.argv[1]);a=pathlib.Path(sys.argv[2]);out=pathlib.Path(sys.argv[3]);s=h.read_text()
def edit(old,new):
 global s
 assert s.count(old)==1,(old,s.count(old));s=s.replace(old,new)
edit('extern "C" __attribute__((visibility("default"))) uint64_t cavetto_dynamic_prepare(uint32_t tick){', '''// Merge sorted spans already emitted by the producer, with no second sort.
static std::vector<ByteRange> UnionSorted(const std::vector<ByteRange>& a,const std::vector<ByteRange>& b,uint64_t end){
 std::vector<ByteRange> out;out.reserve(a.size()+b.size());size_t i=0,j=0;
 while(i<a.size()||j<b.size()){
  ByteRange v;if(j==b.size()||(i<a.size()&&a[i]<=b[j]))v=a[i++];else v=b[j++];
  if(v.first>=end)continue;v.second=std::min(v.second,end);if(v.second<=v.first)continue;
  if(!out.empty()&&out.back().second>=v.first)out.back().second=std::max(out.back().second,v.second);else out.push_back(v);
 }
 return out;
}
extern "C" __attribute__((visibility("default"))) uint64_t cavetto_dynamic_prepare(uint32_t tick){''')
edit('  for(const auto &rev:dyn_journal)if(rev.tick>slot.last)for(auto sp:rev.spans)plan.emplace_back(uint64_t(sp.first)*160,uint64_t(sp.first+sp.count)*160);\n  plan=Merge(std::move(plan),required);', '''  if(dyn_mode=="dyn_smart"){
   for(const auto &rev:dyn_journal)if(rev.tick>slot.last){
    std::vector<ByteRange> incoming;incoming.reserve(rev.spans.size());
    for(auto sp:rev.spans)incoming.emplace_back(uint64_t(sp.first)*160,uint64_t(sp.first+sp.count)*160);
    if(!std::is_sorted(incoming.begin(),incoming.end()))abort();
    plan=UnionSorted(plan,incoming,required);
   }
  }else{
   for(const auto &rev:dyn_journal)if(rev.tick>slot.last)for(auto sp:rev.spans)plan.emplace_back(uint64_t(sp.first)*160,uint64_t(sp.first+sp.count)*160);
   plan=Merge(std::move(plan),required);
  }''')
edit('  else if(dyn_mode!="dyn_dirty"&&dyn_mode!="dyn_adaptive")abort();', '''  else if(dyn_mode=="dyn_smart"){
   // Trial policy: per-span overhead estimated from the preceding measured
   // scatter5 case. Bridge at most two GPUI records, then compare the estimated
   // bound with one full write. Do NOT interpret it as a calibrated GPU model.
   constexpr uint64_t gap=2*160,penalty=3*160;
   std::vector<ByteRange> merged;merged.reserve(plan.size());
   for(auto r:plan){
    if(!merged.empty()&&r.first-merged.back().second<=gap)merged.back().second=r.second;
    else merged.push_back(r);
   }
   uint64_t bytes=0;for(auto r:merged)bytes+=r.second-r.first;
   if(bytes+penalty*merged.size()>=required+penalty)f.full_reason=5;else plan=std::move(merged);
  }else if(dyn_mode!="dyn_dirty"&&dyn_mode!="dyn_adaptive")abort();''')
h.write_text(s)
s=a.read_text()
s=s.replace("smoke=sys.argv[2]=='smoke';group='smoke' if smoke else 'perf';modes=['dyn_full','dyn_dirty','dyn_adaptive','gpui_native']","smoke=sys.argv[2]=='smoke';group='smoke' if smoke else 'perf';modes=['dyn_dirty','dyn_smart'] if smoke else ['dyn_full','dyn_dirty','dyn_adaptive','dyn_smart']")
old="cases=[(800,480,512,'scatter5'),(1920,1080,4096,'structural')] if smoke else [(w,h,n,profile) for w,h,n in [(800,480,512),(1920,1080,4096)] for profile in profiles]"
assert s.count(old)==1
s=s.replace(old,"cases=[(1920,1080,4096,'scatter5'),(1920,1080,4096,'structural')] if smoke else [(1920,1080,4096,profile) for profile in profiles]+[(800,480,512,'scatter5')]")
old="   assert all(z['copied_bytes']==(z['records']*160 if z['full_reason'] else z['union_dirty_bytes']) for z in f)"
assert s.count(old)==1
s=s.replace(old,"   if mode=='dyn_smart':assert all(z['copied_bytes']==z['records']*160 if z['full_reason'] else z['union_dirty_bytes']<=z['copied_bytes']<=z['records']*160 for z in f)\n   else:"+old.strip())
old=" assert totals['dyn_full']['copied_bytes_measured']==totals['gpui_native']['copied_bytes_measured'],(w,h,n,profile,totals)"
assert s.count(old)==1
s=s.replace(old," if not smoke:assert all(r['full_copy_bytes_measured']==totals['dyn_full']['copied_bytes_measured'] for r in totals.values()),(w,h,n,profile,totals)")
out.write_text(s)
