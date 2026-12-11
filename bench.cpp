#include <chrono>
#include <cstdlib>
#include <fstream>
#include <iostream>
#include <iterator>
#include <memory>
#include <stdexcept>
#include <string>
#include <sys/resource.h>
#ifdef __APPLE__
#include <mach/mach.h>
#include <TargetConditionals.h>
#endif
#ifdef HERMES
#include <hermes/hermes.h>
#include <jsi/jsi.h>
#else
extern "C" {
#include "quickjs.h"
}
#endif
using Clock = std::chrono::steady_clock;
long ns(Clock::time_point t) {
  return std::chrono::duration_cast<std::chrono::nanoseconds>(Clock::now()-t).count();
}
long rss() {
#ifdef __APPLE__
  mach_task_basic_info_data_t info{};
  mach_msg_type_number_t count=MACH_TASK_BASIC_INFO_COUNT;
  if(task_info(mach_task_self(), MACH_TASK_BASIC_INFO,
      reinterpret_cast<task_info_t>(&info), &count)==KERN_SUCCESS) return info.resident_size;
#endif
  return -1;
}
int main(int argc,char**argv) try {
  if(argc<3 || argc>4) throw std::runtime_error("usage: bench source|bytecode IN [compile-output]");
  bool bytecode=std::string(argv[1])=="bytecode";
  if(!bytecode && std::string(argv[1])!="source") throw std::runtime_error("invalid mode");
  auto t=Clock::now();
  std::ifstream f(argv[2],std::ios::binary);
  if(!f) throw std::runtime_error("input open failed");
  std::string input((std::istreambuf_iterator<char>(f)),{});
  auto read=ns(t);
  auto base=rss(); t=Clock::now();
#ifdef HERMES
  auto rt=facebook::hermes::makeHermesRuntime(
      hermes::vm::RuntimeConfig::Builder().withEnableJIT(false).build());
  auto init=ns(t); auto idle=rss(); t=Clock::now();
  auto out=rt->evaluateJavaScript(std::make_shared<facebook::jsi::StringBuffer>(input),"workload.js");
  if(!out.isNumber()) throw std::runtime_error("non-numeric result");
  auto result=out.getNumber();
#else
  auto rt=JS_NewRuntime(); if(!rt) throw std::runtime_error("runtime init failed");
  auto ctx=JS_NewContext(rt); if(!ctx) throw std::runtime_error("context init failed");
  auto init=ns(t); auto idle=rss(); t=Clock::now();
  JSValue obj;
  if(bytecode)
    obj=JS_ReadObject(ctx,reinterpret_cast<const uint8_t*>(input.data()),input.size(),JS_READ_OBJ_BYTECODE);
  else
    obj=JS_Eval(ctx,input.data(),input.size(),"workload.js",JS_EVAL_TYPE_GLOBAL | (argc==4?JS_EVAL_FLAG_COMPILE_ONLY:0));
  if(JS_IsException(obj)) throw std::runtime_error("QuickJS compilation/load failed");
  if(argc==4) {
    size_t len=0; auto buf=JS_WriteObject(ctx,&len,obj,JS_WRITE_OBJ_BYTECODE);
    if(!buf) throw std::runtime_error("bytecode serialization failed");
    std::ofstream o(argv[3],std::ios::binary); o.write(reinterpret_cast<char*>(buf),len);
    js_free(ctx,buf); JS_FreeValue(ctx,obj); JS_FreeContext(ctx); JS_FreeRuntime(rt);
    return o.good()?0:1;
  }
  if(bytecode) obj=JS_EvalFunction(ctx,obj);
  double result;
  if(JS_IsException(obj) || JS_ToFloat64(ctx,&result,obj)) throw std::runtime_error("QuickJS evaluation failed");
#endif
  auto eval=ns(t); auto after=rss();
  if(result!=63968000) throw std::runtime_error("bad checksum");
  struct rusage ru{}; if(getrusage(RUSAGE_SELF,&ru)) throw std::runtime_error("getrusage failed");
#if defined(__APPLE__) && TARGET_OS_SIMULATOR
  const char* target="ios-simulator";
#elif defined(__APPLE__) && TARGET_OS_IOS
  const char* target="ios-device";
#else
  const char* target="non-ios";
#endif
#ifdef HERMES
  const char* engine="hermes-jit-disabled";
#else
  const char* engine="quickjs-ng-interpreter";
#endif
  auto peak=ru.ru_maxrss;
#ifndef __APPLE__
  peak*=1024;
#endif
  std::cout<<"{\"target\":\""<<target<<"\",\"engine\":\""<<engine<<"\",\"format\":\""<<argv[1]
    <<"\",\"input_bytes\":"<<input.size()<<",\"checksum\":"<<static_cast<long>(result)
    <<",\"file_read_ns\":"<<read<<",\"vm_init_ns\":"<<init<<",\"eval_ns\":"<<eval
    <<",\"rss_before_vm_bytes\":"<<base<<",\"rss_empty_vm_bytes\":"<<idle<<",\"rss_after_eval_bytes\":"<<after
    <<",\"peak_rss_bytes\":"<<peak<<"}\n";
#ifndef HERMES
  JS_FreeValue(ctx,obj); JS_FreeContext(ctx); JS_FreeRuntime(rt);
#endif
  return 0;
} catch(const std::exception& e) { std::cerr<<e.what()<<"\n"; return 1; }
