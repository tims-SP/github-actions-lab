using System.Collections.Immutable;
using System.Reflection.Metadata;
using System.Reflection.PortableExecutable;
using System.Text.Json;
using System.Reflection;
using EcmaType = System.Reflection.Metadata.PrimitiveTypeCode;
class Types : ISignatureTypeProvider<string,object?> {
 public string GetPrimitiveType(EcmaType t)=> t.ToString();
 public string GetTypeFromDefinition(MetadataReader r,TypeDefinitionHandle h,byte k)=>r.GetString(r.GetTypeDefinition(h).Name);
 public string GetTypeFromReference(MetadataReader r,TypeReferenceHandle h,byte k)=>r.GetString(r.GetTypeReference(h).Name);
 public string GetTypeFromSpecification(MetadataReader r,object? c,TypeSpecificationHandle h,byte k)=>r.GetTypeSpecification(h).DecodeSignature(this,c);
 public string GetArrayType(string e,ArrayShape s)=>e+"[]";
 public string GetByReferenceType(string e)=>e+"&";
 public string GetFunctionPointerType(MethodSignature<string> s)=>"fnptr("+string.Join(",",s.ParameterTypes)+")->"+s.ReturnType;
 public string GetGenericInstantiation(string t,ImmutableArray<string> a)=>t+"<"+string.Join(",",a)+">";
 public string GetGenericMethodParameter(object? c,int n)=>"!!"+n;
 public string GetGenericTypeParameter(object? c,int n)=>"!"+n;
 public string GetModifiedType(string m,string t,bool r)=>t;
 public string GetPinnedType(string e)=>e;
 public string GetPointerType(string e)=>e+"*";
 public string GetSZArrayType(string e)=>e+"[]";
}
class Program {
 static string Attr(MetadataReader r,CustomAttributeHandle h) {
  var a=r.GetCustomAttribute(h);if(a.Constructor.Kind==HandleKind.MemberReference){
   var p=r.GetMemberReference((MemberReferenceHandle)a.Constructor).Parent;
   if(p.Kind==HandleKind.TypeReference)return r.GetString(r.GetTypeReference((TypeReferenceHandle)p).Name);
   if(p.Kind==HandleKind.TypeDefinition)return r.GetString(r.GetTypeDefinition((TypeDefinitionHandle)p).Name);
  }
  if(a.Constructor.Kind==HandleKind.MethodDefinition){var d=r.GetMethodDefinition((MethodDefinitionHandle)a.Constructor);return r.GetString(r.GetTypeDefinition(d.GetDeclaringType()).Name);}
  return a.Constructor.Kind.ToString();
 }
 static void Main(string[] args){
  using var pe=new PEReader(File.OpenRead(args[0]));var r=pe.GetMetadataReader();var t=new Types();
  var chosen=JsonSerializer.Deserialize<Dictionary<string,string[]>>(File.ReadAllText(args[1]))!["win"].ToHashSet();
  var methods=new Dictionary<string,object>();var types=new Dictionary<string,object>();
  foreach(var h in r.TypeDefinitions){
   var d=r.GetTypeDefinition(h);var name=r.GetString(d.Name);var ns=r.GetString(d.Namespace);
   if(name is "FILETIME" or "HANDLE" or "BOOL" or "LOCALE_ENUMPROCEX"){
    var fs=d.GetFields().Select(m=>{var f=r.GetFieldDefinition(m);return new {name=r.GetString(f.Name),type=f.DecodeSignature(t,null)};}).ToArray();
    types[name]=new {name,ns,attributes=d.GetCustomAttributes().Select(a=>Attr(r,a)).ToArray(),fields=fs};
   }
   foreach(var mh in d.GetMethods()){
    var m=r.GetMethodDefinition(mh);var mn=r.GetString(m.Name);if(!chosen.Contains(mn))continue;
    if((m.Attributes & MethodAttributes.PinvokeImpl)==0)continue;
    var sig=m.DecodeSignature(t,null);var imp=m.GetImport();
    var pars=m.GetParameters().Select(p=>r.GetParameter(p)).Where(p=>p.SequenceNumber>0).OrderBy(p=>p.SequenceNumber).ToArray();
    methods[mn]=new {name=mn,ns,kind="function",ret=sig.ReturnType,args=sig.ParameterTypes.Select((type,i)=>new {name=i<pars.Length?r.GetString(pars[i].Name):"arg"+i,type,attributes=i<pars.Length?pars[i].GetCustomAttributes().Select(a=>Attr(r,a)).Append(pars[i].Attributes.ToString()).ToArray():Array.Empty<string>()}).ToArray(),attributes=m.GetCustomAttributes().Select(a=>Attr(r,a)).ToArray(),dll=imp.Module.IsNil?"":r.GetString(r.GetModuleReference(imp.Module).Name),entry=imp.Name.IsNil?mn:r.GetString(imp.Name)};
   }
  }
  File.WriteAllText(args[2],JsonSerializer.Serialize(new{source="winmd",input=Path.GetFileName(args[0]),methods,types},new JsonSerializerOptions{WriteIndented=true}));
  Console.WriteLine("WINMD_MATCHED "+methods.Count+"/"+chosen.Count);
 }
}
