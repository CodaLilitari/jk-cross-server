from pathlib import Path
import shutil, sys, hashlib
if not __debug__: raise RuntimeError("Enable Python assertions")
lab,d=[Path(name).resolve() for name in sys.argv[1:]]
if any((p/'.git').exists() for p in [d,*d.parents]):
 raise ValueError('Use a fresh output directory outside Git')
d.mkdir()
shutil.copyfile(Path(__file__).with_name("branch.inc"),d/"branch.inc")
for name in ['build.py','blade_trace.py','duel.inc','duel_floor.inc','pace.h','transport.inc']:
 shutil.copyfile(lab/name,d/name)
s=(lab/'pace.c').read_text()
s=s.replace('int lab_begin(void) {','#include "branch.inc"\nint lab_begin(void) {')
s=s.replace('    wait_for_peer(frame+1);','''    if(!frame) twin();
    if(frame>=pair->frames) return -1;
    wait_for_peer(continuation*pair->frames+frame+1);''')
s=s.replace('        __atomic_store_n(&pair->done[seat],1,__ATOMIC_RELEASE);','        _exit(0);')
assert '_exit(0)' in s
(d/'pace.c').write_text(s)
p=d/'build.py';p.write_text(p.read_text().replace('if (!epoch) epoch=NowMs();','if (!epoch) epoch=lab_epoch();'))
with (d/'pace.h').open('a') as f:f.write('\nunsigned long long lab_epoch(void);\n')
p=d/'pace.c'
p.write_text(p.read_text().replace('continuation*pair->frames','continuation*(pair->frames+1)').replace('        lab_network_report();','        wait_for_peer((continuation+1)*(pair->frames+1));\n        lab_network_report();'))

# Always check against the sources used in the recorded runs.
expected = {'pace.c': 'a1906e48699f31d484b602ac7d4bff1ee0207d015cc368664492eb08e7c787b8', 'pace.h': 'e1d4600ef4b70524e290cf0b4c781364d30b899cfa4351a3c12353078ff50569', 'build.py': '2ad2f5f6350d42e607dca298891b64351f6ddd1db92365782bd7b25f117e9710'}
for name,digest in expected.items():
 if hashlib.sha256((d/name).read_bytes()).hexdigest()!=digest:
  raise RuntimeError("Training source drift in "+name)
