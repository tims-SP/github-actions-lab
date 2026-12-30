#include "../ops.h"
extern "C" {
#include "Counter.h"
#include "Snapshot.h"
}
#include <cassert>
#include <map>
#include <memory>
#include <thread>
#include <mutex>
#include <condition_variable>
#include <atomic>
#include <functional>
struct Entry{virtual ~Entry()=default;};
struct Source:Entry{Counter* p=Counter_create(7);~Source(){Counter_destroy(p);}};
struct Sub:Entry{uint32_t source,count=0;std::function<void()> callback;explicit Sub(uint32_t s):source(s),callback([this]{count++;}){}};
struct Task:Entry{std::mutex m;std::condition_variable cv;uint32_t gate=0;std::atomic<uint32_t> status{0};std::thread worker;
 Task():worker([this]{std::unique_lock<std::mutex> l(m);cv.wait(l,[this]{return gate!=0;});status.store(gate);}){}
 void set(uint32_t n){std::lock_guard<std::mutex> l(m);if(!gate){gate=n;cv.notify_one();}}
 ~Task(){set(2);worker.join();}
};
static std::thread::id owner=std::this_thread::get_id();
static std::map<uint32_t,std::unique_ptr<Entry>> entries;
static uint32_t next=1;
template<class T,class... A>uint32_t add(A&&... a){uint32_t n=next++;entries.emplace(n,std::make_unique<T>(std::forward<A>(a)...));return n;}
template<class T>T& get(uint32_t n){return dynamic_cast<T&>(*entries.at(n));}
extern "C" uint64_t cav_dispatch(uint32_t op,uint32_t a){
 if(op==OWNER)return std::this_thread::get_id()==owner;
 assert(std::this_thread::get_id()==owner);
 switch(op){
 case OPEN:return add<Source>();
 case VALUE:return Counter_get(get<Source>(a).p);
 case STAMP:{auto s=Counter_snapshot(get<Source>(a).p);assert(s.valid);return s.count;}
 case SUB:(void)get<Source>(a);return add<Sub>(a);
 case EMIT:{auto& s=get<Source>(a);assert(Counter_get(s.p)==7);uint32_t n=0;for(auto& [k,v]:entries){auto* sub=dynamic_cast<Sub*>(v.get());if(sub&&sub->source==a){sub->callback();++n;}}return n;}
 case SUB_COUNT:return get<Sub>(a).count;
 case DROP:assert(entries.erase(a)==1);return 0;
 case START:return add<Task>();
 case POLL:return get<Task>(a).status.load();
 case TRIGGER:get<Task>(a).set(1);return 0;
 case CANCEL:get<Task>(a).set(2);return 0;
 case ACTIVE:return entries.size();
 default:std::abort();
 }}
