from pathlib import Path
import hashlib,json,zipfile,subprocess,sys
r=Path(__file__).resolve().parent
m=json.loads((r/'分段清單.json').read_text(encoding='utf-8'))
archive=r/'CHI3242_完整資料.zip'
with archive.open('wb') as out:
 for item in m['parts']:
  p=r/item['file'];b=p.read_bytes()
  if len(b)!=item['bytes'] or hashlib.sha256(b).hexdigest()!=item['sha256']:raise ValueError('分段校驗失敗：'+p.name)
  out.write(b)
if hashlib.sha256(archive.read_bytes()).hexdigest()!=m['archive_sha256']:raise ValueError('完整ZIP校驗失敗')
with zipfile.ZipFile(archive) as z:
 for item in z.infolist():
  target=(r/item.filename).resolve()
  if not target.is_relative_to(r.resolve()):raise ValueError('不安全路徑')
 z.extractall(r)
project=r/'CHI3242_研究資料與程式'
manifest=json.loads((project/'檔案雜湊.json').read_text(encoding='utf-8'))
for name,meta in manifest.items():
 p=project/name
 if p.stat().st_size!=meta['bytes'] or hashlib.sha256(p.read_bytes()).hexdigest()!=meta['sha256']:raise ValueError('內容校驗失敗：'+name)
print('全部分段與檔案校驗通過。開始重算統計。',flush=True)
subprocess.run([sys.executable,str(project/'重現結果.py')],cwd=project,check=True)
print('完成。互動成果：'+str(project/'期末研究成果.html'))
