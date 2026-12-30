import json,re,pathlib
logs=pathlib.Path(__file__).parent/'evidence'
result={}
for p in sorted(logs.glob('job-*.log')):
 rows={}
 for line in p.read_text(errors='replace').splitlines():
  match=re.search(r'(PASS_(?:BENCH_PY|BROWSER_COMPONENT|WEBIDL_PROJECTED_RUNTIME)) (\{.*\})',line)
  if match:
   try: rows[match[1]]=json.loads(match[2])
   except json.JSONDecodeError: pass
  m=re.search(r'PASS_RUST_BENCH record=(false|true) native_ns=([0-9.]+) component_ns=([0-9.]+) native_samples=(\[[^\]]*\]) wasm_samples=(\[[^\]]*\])',line)
  if m:
   rows['rust_record' if m[1]=='true' else 'rust_value']={'direct_ns':float(m[2]),'component_ns':float(m[3]),'samples_direct':json.loads(m[4]),'samples_component':json.loads(m[5])}
  if 'PASS_RUST_COMPONENT' in line:rows['rust_semantics']=line.split('PASS_RUST_COMPONENT ')[-1]
  if 'PASS_GIR_PROJECTED_RUNTIME' in line:rows['gir_runtime']=line.split('PASS_GIR_PROJECTED_RUNTIME ')[-1]
  if 'PASS_DIPLOMAT_GENERATED_CPP_CALLBACK' in line:rows['diplomat_callback']=line.split('PASS_DIPLOMAT_GENERATED_CPP_CALLBACK ')[-1]
 if rows:result[p.stem]=rows
(logs/'results.json').write_text(json.dumps(result,indent=2))
print('result jobs:',len(result))
