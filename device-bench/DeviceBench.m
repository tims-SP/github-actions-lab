#import <UIKit/UIKit.h>
#import <TargetConditionals.h>
#import <mach/mach.h>
#import <sys/sysctl.h>
extern int cv_xip(const char*,const char*);
extern int cv_wasm2c(const char*,const char*);
static id ReadJSON(NSString *path) {
 NSData *d=[NSData dataWithContentsOfFile:path];
 return d?[NSJSONSerialization JSONObjectWithData:d options:NSJSONReadingFragmentsAllowed error:nil]:nil;
}
static NSString *Resource(NSString *name,NSString *ext) { return [NSBundle.mainBundle pathForResource:name ofType:ext]; }
static NSNumber *Footprint(void) {
 task_vm_info_data_t vm={0}; mach_msg_type_number_t n=TASK_VM_INFO_COUNT;
 return task_info(mach_task_self(),TASK_VM_INFO,(task_info_t)&vm,&n)==KERN_SUCCESS?@(vm.phys_footprint/1024.0):@0;
}
static NSDictionary *Fields(NSArray *tokens,NSUInteger from) {
 NSMutableDictionary *out=[NSMutableDictionary dictionary];
 for(NSUInteger i=from;i<tokens.count;i++){
  NSArray *kv=[tokens[i] componentsSeparatedByString:@"="];
  if(kv.count==2)out[kv[0]]=@([kv[1] doubleValue]);
 }
 return out;
}
static NSDictionary *Analyze(NSString *logPath,int rc) {
 NSArray *names=@[@"feed-reader",@"staging-board",@"file-manager"];
 NSArray *trace=ReadJSON(Resource(@"trace",@"json")); NSDictionary *expected=ReadJSON(Resource(@"expected",@"json"));
 NSMutableArray *checks=[NSMutableArray array],*rounds=[NSMutableArray array],*ops=[@[@0,@0,@0] mutableCopy],*motion=[@[@0,@0,@0] mutableCopy];
 for(int i=0;i<3;i++){[checks addObject:[NSMutableArray array]];[rounds addObject:[NSMutableArray array]];}
 NSMutableDictionary *start=[NSMutableDictionary dictionary]; NSMutableArray *errors=[NSMutableArray array]; NSMutableSet *seen=[NSMutableSet set];
 NSString *log=[NSString stringWithContentsOfFile:logPath encoding:NSUTF8StringEncoding error:nil]?:@"";
 BOOL marker=NO;
 for(NSString *line in [log componentsSeparatedByCharactersInSet:NSCharacterSet.newlineCharacterSet]){
  if([line hasPrefix:@"APP_RESULT "]){
   NSRange pos=[line rangeOfString:@" {"];
   if(pos.location==NSNotFound){[errors addObject:@"malformed result"];continue;}
   NSArray *tok=[[line substringToIndex:pos.location] componentsSeparatedByString:@" "];
   if(tok.count!=3){[errors addObject:@"malformed record"];continue;}
   NSInteger a=[tok[1] integerValue], seq=[tok[2] integerValue];
   if(a<0||a>=3||seq<-1||seq>=(NSInteger)trace.count){[errors addObject:@"record range"];continue;}
   NSString *key=[NSString stringWithFormat:@"%ld:%ld",(long)a,(long)seq];if([seen containsObject:key])[errors addObject:@"duplicate record"];[seen addObject:key];
   id value=[NSJSONSerialization JSONObjectWithData:[[line substringFromIndex:pos.location+1] dataUsingEncoding:NSUTF8StringEncoding] options:0 error:nil];
   if(![value isKindOfClass:NSDictionary.class]){[errors addObject:@"invalid result JSON"];continue;}
   if(value[@"error"])[errors addObject:value[@"error"]];
   for(NSArray *batch in value[@"batches"]?:@[]){
    ops[a]=@([ops[a] integerValue]+batch.count);
    for(NSArray *op in batch)if(op.count&&[op[0] isEqual:@"motion"])motion[a]=@([motion[a] integerValue]+1);
   }
   if(seq>=0){
    NSArray *row=trace[seq];
    if([row[0] integerValue]!=a)[errors addObject:@"app id mismatch"];
    id msg=row[1];
    if([msg isKindOfClass:NSDictionary.class]&&[msg[@"message"][@"type"] isEqual:@"drain"]){
     NSString *reply=[value[@"reply"] isKindOfClass:NSString.class]?value[@"reply"]:@"null";
     if(!reply.length)reply=@"null";
     id parsed=[NSJSONSerialization JSONObjectWithData:[reply dataUsingEncoding:NSUTF8StringEncoding] options:NSJSONReadingFragmentsAllowed error:nil];
     [checks[a] addObject:parsed?:NSNull.null];
    }
   }
  } else if([line hasPrefix:@"APP_START "]) [start addEntriesFromDictionary:Fields([line componentsSeparatedByString:@" "],1)];
  else if([line hasPrefix:@"APP_ROUND "]){
   NSArray *tok=[line componentsSeparatedByString:@" "]; if(tok.count<4)continue;
   NSInteger a=[tok[2] integerValue];if(a<0||a>2)continue;
   NSMutableDictionary *r=[Fields(tok,3) mutableCopy];r[@"round"]=@([tok[1] integerValue]);[rounds[a] addObject:r];
  } else if([line isEqual:@"PASS_APP_REPLAY"])marker=YES;
  else if([line hasPrefix:@"FAIL "]||[line hasPrefix:@"TRAP "]||[line hasPrefix:@"XIP LOAD"]||[line hasPrefix:@"INSTANTIATE "])[errors addObject:line];
 }
 NSMutableDictionary *apps=[NSMutableDictionary dictionary];BOOL ok=marker&&rc==0&&seen.count==131&&errors.count==0&&[ops isEqual:@[@728,@490,@941]]&&[motion isEqual:@[@14,@0,@0]];
 for(int a=0;a<3;a++){
  BOOL match=[checks[a] isEqual:expected[names[a]][@"replies"]];
  NSArray *rs=rounds[a];if(rs.count!=8||!match)ok=NO;
  NSMutableDictionary *median=[NSMutableDictionary dictionary];
  if(rs.count==8)for(NSString *k in [rs[0] allKeys])if(![k isEqual:@"round"]){
   NSMutableArray *values=[NSMutableArray array];
   for(int r=1;r<8;r++)if(rs[r][k])[values addObject:rs[r][k]];
   [values sortUsingSelector:@selector(compare:)];if(values.count==7)median[k]=values[3];else ok=NO;
  }
  apps[names[a]]=@{@"replies_match":@(match),@"scene_ops":ops[a],@"motion":motion[a],@"rounds":rs,@"median":median};
 }
 return @{@"pass":@(ok),@"return_code":@(rc),@"records":@(seen.count),@"start":start,@"apps":apps,@"errors":errors};
}
@interface BenchController:UIViewController
@property (nonatomic, strong) UIButton *startButton;
@property (nonatomic, strong) UIButton *exportButton;
@property (nonatomic, strong) UILabel *status;
@property (nonatomic, strong) UITextView *output;
@property (nonatomic, strong) NSString *resultJSON;
@property NSUInteger runs;
@end
@implementation BenchController
- (UIButton *)button:(NSString *)title action:(SEL)sel primary:(BOOL)primary {
 UIButtonConfiguration *c=primary?[UIButtonConfiguration filledButtonConfiguration]:[UIButtonConfiguration tintedButtonConfiguration];
 c.title=title;c.cornerStyle=UIButtonConfigurationCornerStyleMedium;
 c.baseBackgroundColor=primary?[UIColor colorWithRed:0.12 green:0.38 blue:0.80 alpha:1]:UIColor.systemBlueColor;
 UIButton *b=[UIButton buttonWithConfiguration:c primaryAction:nil];
 [b addTarget:self action:sel forControlEvents:UIControlEventTouchUpInside];
 [b.heightAnchor constraintGreaterThanOrEqualToConstant:50].active=YES;
 return b;
}
- (void)viewDidLoad {
 [super viewDidLoad];self.view.backgroundColor=UIColor.systemBackgroundColor;
 UILabel *title=[UILabel new];title.text=@"Cavetto WASM 真机测试";title.font=[UIFont preferredFontForTextStyle:UIFontTextStyleTitle1];title.numberOfLines=0;
 UILabel *sub=[UILabel new];sub.text=@"WAMR AOT XIP / wasm2c · ARM64 · 三个应用负载";sub.font=[UIFont preferredFontForTextStyle:UIFontTextStyleSubheadline];sub.numberOfLines=0;sub.textColor=UIColor.secondaryLabelColor;
 self.status=[UILabel new];self.status.text=@"准备就绪";self.status.numberOfLines=0;self.status.font=[UIFont preferredFontForTextStyle:UIFontTextStyleHeadline];
 self.startButton=[self button:@"开始测试" action:@selector(start) primary:YES];
 self.exportButton=[self button:@"复制测试数据" action:@selector(copyResult) primary:NO];self.exportButton.enabled=NO;
 self.output=[UITextView new];self.output.editable=NO;self.output.selectable=YES;self.output.font=[UIFont monospacedSystemFontOfSize:13 weight:UIFontWeightRegular];self.output.backgroundColor=UIColor.secondarySystemBackgroundColor;self.output.layer.cornerRadius=12;self.output.textContainerInset=UIEdgeInsetsMake(12,12,12,12);self.output.text=@"测试将在后台串行执行。每种方案 8 轮，首轮预热，取后 7 轮中位数。";
 UIStackView *buttons=[[UIStackView alloc]initWithArrangedSubviews:@[self.startButton,self.exportButton]];buttons.axis=UILayoutConstraintAxisHorizontal;buttons.distribution=UIStackViewDistributionFillEqually;buttons.spacing=10;
 UIStackView *stack=[[UIStackView alloc]initWithArrangedSubviews:@[title,sub,buttons,self.status,self.output]];
 stack.axis=UILayoutConstraintAxisVertical;stack.spacing=14;stack.translatesAutoresizingMaskIntoConstraints=NO;
 [self.view addSubview:stack];UILayoutGuide *g=self.view.safeAreaLayoutGuide;
 [NSLayoutConstraint activateConstraints:@[[stack.topAnchor constraintEqualToAnchor:g.topAnchor constant:24],[stack.leadingAnchor constraintEqualToAnchor:g.leadingAnchor constant:18],[stack.trailingAnchor constraintEqualToAnchor:g.trailingAnchor constant:-18],[stack.bottomAnchor constraintEqualToAnchor:g.bottomAnchor constant:-16]]];
 [self.output setContentHuggingPriority:UILayoutPriorityDefaultLow forAxis:UILayoutConstraintAxisVertical];
 if([NSProcessInfo.processInfo.arguments containsObject:@"--autorun"])dispatch_async(dispatch_get_main_queue(),^{[self start];});
}
- (void)copyResult {
 if(self.resultJSON.length){UIPasteboard.generalPasteboard.string=self.resultJSON;self.status.text=@"已复制 JSON 测试数据";}
}
- (void)start {
 self.startButton.enabled=NO;self.exportButton.enabled=NO;self.status.text=@"正在测试，请保持 App 在前台…";self.output.text=@"";
 NSString *os=UIDevice.currentDevice.systemVersion;NSUInteger run=++self.runs;
 dispatch_async(dispatch_get_global_queue(QOS_CLASS_USER_INITIATED,0),^{
 @autoreleasepool {
  char model[128]={0};size_t size=sizeof(model);sysctlbyname("hw.machine",model,&size,NULL,0);
  NSString *dir=[NSSearchPathForDirectoriesInDomains(NSDocumentDirectory,NSUserDomainMask,YES) firstObject];
  NSString *trace=Resource(@"trace",@"bin");NSMutableDictionary *modes=[NSMutableDictionary dictionary];BOOL success=YES;
  NSArray *order=(run%2)?@[@"wasm2c",@"wamr_aot_xip"]:@[@"wamr_aot_xip",@"wasm2c"];
  for(NSString *mode in order){
   dispatch_async(dispatch_get_main_queue(),^{self.status.text=[NSString stringWithFormat:@"正在运行 %@",mode];});
   NSString *path=[dir stringByAppendingPathComponent:[mode stringByAppendingString:@".log"]];
   NSNumber *before=Footprint();int rc=[mode isEqual:@"wasm2c"]?cv_wasm2c(trace.fileSystemRepresentation,path.fileSystemRepresentation):cv_xip(trace.fileSystemRepresentation,path.fileSystemRepresentation);
   NSMutableDictionary *r=[Analyze(path,rc) mutableCopy];r[@"physical_footprint_before_kib"]=before;r[@"physical_footprint_after_cleanup_kib"]=Footprint();modes[mode]=r;if(![r[@"pass"] boolValue])success=NO;
  }
  NSDictionary *report=@{@"schema":@"cavetto-ios-wasm-bench-1",@"pass":@(success),@"hardware":([NSString stringWithUTF8String:model]?:@"unknown"),@"ios":os,@"simulator":@(TARGET_OS_SIMULATOR),@"processors":@(NSProcessInfo.processInfo.processorCount),@"physical_memory_bytes":@(NSProcessInfo.processInfo.physicalMemory),@"thermal_state":@(NSProcessInfo.processInfo.thermalState),@"low_power_mode":@(NSProcessInfo.processInfo.lowPowerModeEnabled),@"timestamp":[[NSDate date] description],@"run":@(run),@"order":order,@"guest_sha256":@"ef95f25cde20a9f7b46bd85ad5526e4edeb4785d2c45e24dd2591cc9cd7f9a3a",@"modes":modes,@"memory_note":@"Peak RSS is process-wide high-water mark, not isolated per engine. Footprint samples are before and after cleanup.",@"benchmark_note":@"Guest Scene/Rune application replay, not GPU frame rendering. 8 rounds; medians exclude first."};
  NSData *data=[NSJSONSerialization dataWithJSONObject:report options:NSJSONWritingPrettyPrinted|NSJSONWritingSortedKeys error:nil];
  [data writeToFile:[dir stringByAppendingPathComponent:@"benchmark-result.json"] atomically:YES];
  NSString *json=[[NSString alloc]initWithData:data encoding:NSUTF8StringEncoding];
  NSMutableString *summary=[NSMutableString stringWithFormat:@"设备：%s · iOS %@\n验证：%@\n\n",model,os,success?@"全部通过":@"存在失败"];
  for(NSString *mode in order){
   NSDictionary *r=modes[mode];[summary appendFormat:@"%@ · %@\n",mode,[r[@"pass"] boolValue]?@"PASS":@"FAIL"];
   for(NSString *app in @[@"feed-reader",@"staging-board",@"file-manager"]){
    NSDictionary *median=r[@"apps"][app][@"median"];
    [summary appendFormat:@"%@  %.3f ms\n",app,[median[@"core_ms"] doubleValue]];
   }
   [summary appendFormat:@"回放：%@ / 131\n\n",r[@"records"]];
  }
  [summary appendString:json?:@"JSON generation failed"];
  dispatch_async(dispatch_get_main_queue(),^{self.resultJSON=json;self.output.text=summary;self.status.text=success?@"测试完成，点击复制测试数据":@"测试结束，有失败项，请复制数据";self.exportButton.enabled=json.length>0;self.startButton.enabled=success;});
 }
 });
}
@end
@interface AppDelegate:UIResponder<UIApplicationDelegate>
@property (nonatomic, strong) UIWindow *window;
@end
@implementation AppDelegate
- (BOOL)application:(UIApplication *)app didFinishLaunchingWithOptions:(NSDictionary *)opts {
 self.window=[[UIWindow alloc]initWithFrame:UIScreen.mainScreen.bounds];self.window.rootViewController=[BenchController new];[self.window makeKeyAndVisible];return YES;
}
@end
int main(int argc,char **argv){@autoreleasepool{return UIApplicationMain(argc,argv,nil,NSStringFromClass(AppDelegate.class));}}
