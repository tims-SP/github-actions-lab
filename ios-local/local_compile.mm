// iOS in-process source compiler probe (public SDK; no executable-memory allocation).
#import <Foundation/Foundation.h>
#include <cstdio>
#include <cstdlib>
#include <string>
#include <vector>
#include <memory>
#include <chrono>
#include "wabt/binary-writer.h"
#include "wabt/binary-reader-ir.h"
#include "wabt/binary-reader.h"
#include "wabt/c-writer.h"
#include "wabt/common.h"
#include "wabt/error-formatter.h"
#include "wabt/feature.h"
#include "wabt/ir.h"
#include "wabt/stream.h"
#include "wabt/validator.h"
#include "wabt/wast-parser.h"
#include "wabt/wast-lexer.h"
#include "wabt/generate-names.h"
#include "wabt/apply-names.h"
#include "wasm_export.h"
using namespace wabt;
static double tick(){return std::chrono::duration<double,std::milli>(std::chrono::steady_clock::now().time_since_epoch()).count();}
static void check(bool ok,const char* msg){if(!ok){fprintf(stderr,"FAIL_LOCAL %s\n",msg);exit(2);}}
static bool wat(const std::string& source,std::vector<uint8_t>& bytes){
  Errors errors; Features f;
  auto lex=WastLexer::CreateBufferLexer("editor.wat",reinterpret_cast<const uint8_t*>(source.data()),source.size(),&errors);
  std::unique_ptr<Module> module; WastParseOptions opts(f);
  Result r=ParseWatModule(lex.get(),&module,&errors,&opts);
  if(Succeeded(r)) r=ValidateModule(module.get(),&errors,ValidateOptions(f));
  if(Failed(r)){auto finder=lex->MakeLineFinder();FormatErrorsToFile(errors,Location::Type::Text,finder.get());return false;}
  MemoryStream stream; WriteBinaryOptions write; write.features=f;
  if(Failed(WriteBinaryModule(&stream,module.get(),write)))return false;
  bytes=stream.output_buffer().data; return !bytes.empty();
}
static bool toC(const std::vector<uint8_t>& bytes,const std::string& base){
  Errors errors; Module m; WriteCOptions opt; opt.module_name="local";
  ReadBinaryOptions ro(opt.features,nullptr,true,true,true);
  if(Failed(ReadBinaryIr("local.wasm",bytes,ro,&errors,&m))||Failed(ValidateModule(&m,&errors,opt.features))||Failed(GenerateNames(&m)))return false;
  (void)ApplyNames(&m);
  FileStream c((base+".c").c_str()),h((base+".h").c_str());
  return Succeeded(WriteC({&c},&h,&c,"local.h","",&m,opt));
}
static void execute(std::vector<uint8_t> bytes,int want){
  char err[256]={0}; 
  auto m=wasm_runtime_load(bytes.data(),(uint32_t)bytes.size(),err,sizeof(err));
  if(!m)fprintf(stderr,"LOAD %s\n",err);check(m,"load");
  auto i=wasm_runtime_instantiate(m,64*1024,0,err,sizeof(err));check(i,"instantiate");
  auto e=wasm_runtime_create_exec_env(i,64*1024);check(e,"exec");
  auto f=wasm_runtime_lookup_function(i,"answer");check(f,"answer");
  uint32_t arg[1]={0};check(wasm_runtime_call_wasm(e,f,0,arg),"call");
  check((int)arg[0]==want,"answer mismatch"); printf("PASS_LOCAL_EXEC answer=%u\n",arg[0]);
  wasm_runtime_destroy_exec_env(e);wasm_runtime_deinstantiate(i);wasm_runtime_unload(m);
}
int main(){ @autoreleasepool{
  setvbuf(stdout,nullptr,_IOLBF,0);check(wasm_runtime_init(),"runtime init");
  NSString* dir=[NSTemporaryDirectory() stringByAppendingPathComponent:@"CavettoLocalCompiler"];
  check([[NSFileManager defaultManager] createDirectoryAtPath:dir withIntermediateDirectories:YES attributes:nil error:NULL],"sandbox mkdir");
  const std::string root=[dir UTF8String];
  for(int v:{42,43}){
    std::string src="(module (func (export \"answer\") (result i32) i32.const "+std::to_string(v)+"))";
    std::vector<uint8_t> w; double t=tick();check(wat(src,w),"wat");
    printf("PASS_LOCAL_WAT answer=%d bytes=%zu ms=%.3f\n",v,w.size(),tick()-t);
    NSData* data=[NSData dataWithBytes:w.data() length:w.size()];
    check([data writeToFile:[dir stringByAppendingPathComponent:[NSString stringWithFormat:@"edit%d.wasm",v]] atomically:YES],"write wasm");
    t=tick(); check(toC(w,root+"/edit"+std::to_string(v)),"wasm2c");
    printf("PASS_LOCAL_WASM2C_EDIT answer=%d ms=%.3f\n",v,tick()-t);execute(w,v);
  }
  std::vector<uint8_t> bad;check(!wat("(module (func (result i32) ))",bad),"invalid source rejected");puts("PASS_LOCAL_INVALID_SOURCE_REJECTED");
  NSString* path=[[NSBundle mainBundle] pathForResource:@"guest" ofType:@"wasm"];check(path!=nil,"guest path");
  NSData* data=[NSData dataWithContentsOfFile:path];check(data.length==548710,"same real app wasm");
  const auto* ptr=(const uint8_t*)data.bytes;std::vector<uint8_t> guest(ptr,ptr+data.length);
  double t=tick();check(toC(guest,root+"/full-app"),"real app wasm2c");
  NSDictionary* attrs=[[NSFileManager defaultManager] attributesOfItemAtPath:[dir stringByAppendingPathComponent:@"full-app.c"] error:NULL];
  printf("PASS_LOCAL_WASM2C_FULL_APP bytes=%llu ms=%.3f\n",[[attrs objectForKey:NSFileSize] unsignedLongLongValue],tick()-t);
  wasm_runtime_destroy();puts("PASS_LOCAL_COMPILER_ALL");
  return 0;
}}
