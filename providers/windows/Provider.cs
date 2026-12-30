using Windows.Win32;
using Microsoft.Win32.SafeHandles;
using System.Runtime.InteropServices;
using System.Collections.Generic;
static unsafe class Provider {
  sealed class Source : IDisposable {
    public SafeFileHandle Event = PInvoke.CreateEvent(null,false,false,(string?)null);
    public void Dispose()=>Event.Dispose();
  }
  sealed class Sub {public uint SourceId; public uint Count;}
  sealed class Pending : IDisposable {
    public SafeFileHandle Event = PInvoke.CreateEvent(null,false,false,(string?)null);
    public int Cancelled;
    public Task<uint> Work;
    public Pending(){Work=Task.Run(()=>{var status=(uint)PInvoke.WaitForSingleObject(Event,5000);return status==0?(Volatile.Read(ref Cancelled)!=0?2u:1u):3u;});}
    public void Cancel(){Volatile.Write(ref Cancelled,1);PInvoke.SetEvent(Event);}
    public void Dispose(){if(!Work.IsCompleted)Cancel();Work.GetAwaiter().GetResult();Event.Dispose();}
  }
  static uint owner=PInvoke.GetCurrentThreadId(),next=1;
  static Dictionary<uint,object> slots=new();
  static uint Add(object obj){uint h=next++;slots.Add(h,obj);return h;}
  [UnmanagedCallersOnly(EntryPoint="cav_dispatch")]
  public static ulong Dispatch(uint op,uint a){
    if(op==0)return PInvoke.GetCurrentThreadId()==owner?1ul:0ul;
    if(PInvoke.GetCurrentThreadId()!=owner)Environment.FailFast("wrong thread");
    switch(op){
      case 1:return Add(new Source());
      case 2: _=(Source)slots[a];return PInvoke.GetCurrentProcessId();
      case 3: _=(Source)slots[a];PInvoke.GetSystemTimeAsFileTime(out var f);return ((ulong)(uint)f.dwHighDateTime<<32)|(uint)f.dwLowDateTime;
      case 4: _=(Source)slots[a];return Add(new Sub{SourceId=a});
      case 5:{var src=(Source)slots[a];PInvoke.SetEvent(src.Event);uint n=0;
          PInvoke.EnumSystemLocalesEx((locale,flags,param)=>{foreach(var v in slots.Values)if(v is Sub s&&s.SourceId==a){s.Count++;n++;}return false;},0,default);
          return n;}
      case 6:return ((Sub)slots[a]).Count;
      case 7:{var obj=slots[a];slots.Remove(a);if(obj is IDisposable d)d.Dispose();return 0;}
      case 8:return Add(new Pending());
      case 9:{var t=(Pending)slots[a];return t.Work.IsCompleted?t.Work.Result:0u;}
      case 10:PInvoke.SetEvent(((Pending)slots[a]).Event);return 0;
      case 11:((Pending)slots[a]).Cancel();return 0;
      case 12:return (uint)slots.Count;
      default:Environment.FailFast("unknown operation");return 0;
    }
  }
}
