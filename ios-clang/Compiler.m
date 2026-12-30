#import <UIKit/UIKit.h>
#import <WebKit/WebKit.h>
@interface Compiler : UIResponder <UIApplicationDelegate,WKURLSchemeHandler,WKScriptMessageHandler,WKNavigationDelegate>
@property (strong,nonatomic) UIWindow *window;
@property (strong,nonatomic) WKWebView *web;
@end
@implementation Compiler
- (BOOL)application:(UIApplication*)application didFinishLaunchingWithOptions:(NSDictionary*)options{
 setvbuf(stdout,NULL,_IOLBF,0);
 WKWebViewConfiguration *c=[WKWebViewConfiguration new];
 [c setURLSchemeHandler:self forURLScheme:@"cavettolab"];
 [c.userContentController addScriptMessageHandler:self name:@"lab"];
 self.window=[[UIWindow alloc]initWithFrame:UIScreen.mainScreen.bounds];
 UIViewController *vc=[UIViewController new];
 self.web=[[WKWebView alloc]initWithFrame:vc.view.bounds configuration:c];
 self.web.navigationDelegate=self;
 self.web.autoresizingMask=UIViewAutoresizingFlexibleWidth|UIViewAutoresizingFlexibleHeight;
 [vc.view addSubview:self.web];self.window.rootViewController=vc;[self.window makeKeyAndVisible];
 [self.web loadRequest:[NSURLRequest requestWithURL:[NSURL URLWithString:@"cavettolab://bundle/index.html"]]];
 return YES;
}
- (void)webView:(WKWebView*)webView didFailNavigation:(WKNavigation*)nav withError:(NSError*)err{fprintf(stderr,"FAIL_WEBKIT_NAV %s\n",err.localizedDescription.UTF8String);exit(2);}
- (void)webView:(WKWebView*)webView startURLSchemeTask:(id<WKURLSchemeTask>)task{
 NSURL *url=task.request.URL; NSString *name=url.lastPathComponent;
 NSSet *allowed=[NSSet setWithArray:@[@"index.html",@"shared.js",@"clang",@"lld",@"memfs",@"sysroot.tar"]];
 if(![url.host isEqualToString:@"bundle"]||![allowed containsObject:name]){
   [task didFailWithError:[NSError errorWithDomain:@"CavettoLab" code:404 userInfo:nil]];return;
 }
 NSString *p=[[[NSBundle mainBundle] resourcePath] stringByAppendingPathComponent:name];
 NSData *d=[NSData dataWithContentsOfFile:p];
 if(!d){[task didFailWithError:[NSError errorWithDomain:@"CavettoLab" code:404 userInfo:nil]];return;}
 NSString *mime=[name hasSuffix:@".html"]?@"text/html":[name hasSuffix:@".js"]?@"application/javascript":@"application/octet-stream";
 NSHTTPURLResponse *r=[[NSHTTPURLResponse alloc]initWithURL:url statusCode:200 HTTPVersion:@"HTTP/1.1" headerFields:@{@"Content-Type":mime,@"Access-Control-Allow-Origin":@"*",@"Content-Length":[NSString stringWithFormat:@"%lu",(unsigned long)d.length]}];
 [task didReceiveResponse:r];[task didReceiveData:d];[task didFinish];
}
- (void)webView:(WKWebView*)webView stopURLSchemeTask:(id<WKURLSchemeTask>)task{}
- (void)userContentController:(WKUserContentController*)c didReceiveScriptMessage:(WKScriptMessage*)m{
 if(![m.body isKindOfClass:NSDictionary.class])return;NSDictionary *body=m.body;
 NSString *kind=body[@"kind"];
 if([kind isEqualToString:@"log"]){printf("%s\n",[body[@"text"] UTF8String]);}
 else if([kind isEqualToString:@"object"]){
  NSString *n=body[@"name"];if(![@[@"arm64.o",@"x86_64.o"] containsObject:n])return;
  NSData *d=[[NSData alloc]initWithBase64EncodedString:body[@"base64"] options:0];
  NSString *p=[NSTemporaryDirectory() stringByAppendingPathComponent:n];
  if(!d||![d writeToFile:p atomically:YES]){puts("FAIL_NATIVE_OBJECT_SAVE");exit(2);}
  printf("PASS_SAVED_OBJECT %s %lu\n",n.UTF8String,(unsigned long)d.length);
 }
 else if([kind isEqualToString:@"failed"]){fprintf(stderr,"FAIL_CLANG_WEBKIT %s\n",[body[@"error"] UTF8String]);exit(2);}
 else if([kind isEqualToString:@"done"]){printf("PASS_CLANG_WEBKIT_COMPLETE nativeCount=%d\n",[body[@"nativeCount"] intValue]);exit(0);}
}
@end
int main(int argc,char **argv){@autoreleasepool{return UIApplicationMain(argc,argv,nil,NSStringFromClass(Compiler.class));}}
