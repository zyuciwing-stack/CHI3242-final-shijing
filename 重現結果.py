"""不需模型或第三方套件，由封存判定和原始檢索輸出重算正式結果。"""
from pathlib import Path
from collections import defaultdict
import csv, json, math, gzip, shutil, argparse

R=Path(__file__).resolve().parent
C=R/'交件資料_20261206/CSV'
O=R/'重現輸出'
def read(p):
 with p.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def write(name,rows):
 with (O/name).open('w',encoding='utf-8-sig',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def close(a,b):assert math.isclose(float(a),float(b),rel_tol=1e-10,abs_tol=1e-10),(a,b)
def match(ws,gs):
 edges=[]
 for w in ws:
  ids=set(json.loads(w['前五經句序']))
  edges.append([i for i,g in enumerate(gs) if w['篇號']==g['篇號'] and int(w['行'])==g['行'] and int(w['起字'])<=g['起字']<=g['訖字']<=int(w['訖字']) and all(ids & set(a) for a in g['答案組'])])
 owner={}
 def visit(j,seen):
  for i in edges[j]:
   if i in seen:continue
   seen.add(i)
   if i not in owner or visit(owner[i],seen):owner[i]=j;return True
  return False
 for j in range(len(ws)):visit(j,set())
 return len(owner)
def main():
 p=argparse.ArgumentParser();p.add_argument('--解壓資料庫',action='store_true');a=p.parse_args();O.mkdir(exist_ok=True)
 docs=read(C/'篇題與判定.csv');events=[x for x in read(C/'明引與候選.csv') if x['final_included']=='1']
 dm={d['id']:d for d in docs};em={e['id']:e for e in events}
 assert len(em)==len(events)==337 and len({e['doc'] for e in events})==260
 assert sum(int(d['chars']) for d in docs)==3308200
 assert sum(int(d['chars'])>0 for d in docs)==16640
 periods=['西漢及新','東漢','三國','兩晉輯文','南朝','北朝'];out=[];cells=[]
 for pe in periods:
  ds=[d for d in docs if d['period']==pe];es=[e for e in events if e['period']==pe];chars=sum(int(d['chars']) for d in ds)
  out.append(dict(時期=pe,事件=len(es),命中單元=len({e['doc'] for e in es}),正文單元=sum(int(d['chars'])>0 for d in ds),正文漢字=chars,每萬字密度=len(es)/chars*10000))
 for row in read(C/'用詩統計.csv'):
  if row['scope']!='A＋B 擴充明示' or row['dimension']!='分期×文體':continue
  pe,g=row['period_or_book'],row['genre'];ds=[d for d in docs if d['period']==pe and d['genre']==g];es=[e for e in events if e['period']==pe and e['genre']==g];chars=sum(int(d['chars']) for d in ds)
  assert chars==int(row['chars']) and len(es)==int(row['events'])
  assert len({e['doc'] for e in es})==int(row['hit_units'])
  if chars:close(len(es)/chars*10000,row['density'])
  cells.append(dict(時期=pe,文體=g,事件=len(es),命中單元=len({e['doc'] for e in es}),正文漢字=chars,每萬字密度=len(es)/chars*10000 if chars else '無分母'))
 write('分期重算.csv',out);write('文體分期重算.csv',cells)
 weights=read(C/'標準化權重.csv');std=[]
 for minimum in [1,5000]:
  ws=[x for x in weights if x['scenario']=='主分類' and x['scope']=='A＋B 擴充明示' and int(x['minimum_each'])==minimum and x['included']=='1']
  den=sum(int(x['han_chars'])+int(x['later_chars']) for x in ws);h=l=total=0
  for x in ws:
   g=x['genre'];hd=sum(int(d['chars']) for d in docs if d['genre']==g and d['period'] in periods[:2]);ld=sum(int(d['chars']) for d in docs if d['genre']==g and d['period'] in periods[2:]);he=sum(e['genre']==g and e['period'] in periods[:2] for e in events);le=sum(e['genre']==g and e['period'] in periods[2:] for e in events)
   assert (hd,ld,he,le)==tuple(int(x[k]) for k in ['han_chars','later_chars','han_events','later_events'])
   assert hd>=minimum and ld>=minimum
   w=(hd+ld)/den;close(w,x['weight']);total+=w;h+=w*he/hd*10000;l+=w*le/ld*10000
  close(total,1)
  expected=next(x for x in read(C/'標準化摘要.csv') if x['scenario']=='主分類' and x['scope']=='A＋B 擴充明示' and int(x['minimum_each'])==minimum)
  close(h,expected['han_rate']);close(l,expected['later_rate']);assert len(ws)==int(expected['genres'])
  std.append(dict(各組最低字數=minimum,共同文體數=len(ws),兩漢標準化密度=h,漢以後標準化密度=l,權重總和=total))
 write('標準化重算.csv',std)
 groups=defaultdict(set)
 for x in read(C/'來源逐條.csv'):
  if x['level']=='同一經句' and x['event'] in em:
   e=em[x['event']]
   if e['genre']=='詔':groups[(e['period'],x['canonical'])].add(e['id'])
 lines=[]
 for pe in periods:
  chars=sum(int(d['chars']) for d in docs if d['period']==pe and d['genre']=='詔');n=len(groups[pe,'無德不報'])
  lines.append(dict(時期=pe,完整分句='無德不報',事件=n,每萬詔字密度=n/chars*10000,事件ID='|'.join(sorted(groups[pe,'無德不報']))))
 assert [x['事件'] for x in lines]==[1,3,1,0,0,0];write('同句跨期重算.csv',lines)
 model=[];M=R/'方法'
 jobs=[('四篇開發連引',35,M/'輸出/整篇定位第36號/每篇前五位置.csv'),('三篇既有留出',37,M/'輸出/整篇定位第37號/評估/新規則每篇前五位置.csv'),('四篇開發後處理',35,M/'輸出/一小時檢索改善_20261207/候選/每篇前五位置.csv'),('既有留出後處理',37,M/'輸出/一小時檢索改善_20261207/既有留出/每篇前五位置.csv')]
 for label,no,pred in jobs:
  gold=json.loads((M/f'書證/整篇定位_第{no}號書證.json').read_text(encoding='utf-8'));gs=[x for x in gold['書證'] if x['標記']=='計分'];ws=read(pred)
  for method in dict.fromkeys(x['方法'] for x in ws):
   selected=[x for x in ws if x['方法']==method];t=match(selected,gs);c=len(selected);g=len(gs)
   model.append(dict(集合=label,方法=method,匹配T=t,輸出C=c,書證G=g,P_ref=t/c,R_ref=t/g,F1_ref=2*t/(c+g)))
 write('模型匹配重算.csv',model)
 assert next(x for x in model if x['集合']=='四篇開發連引' and x['方法']=='微調4B')['匹配T']==7
 assert any(x['集合']=='四篇開發後處理' and x['匹配T']==9 for x in model)
 assert any(x['集合']=='既有留出後處理' and x['匹配T']==1 for x in model)
 if a.解壓資料庫:
  src=R/'交件資料_20261206/CHI3242_主資料.sqlite.gz';dest=O/'CHI3242_主資料.sqlite'
  with gzip.open(src,'rb') as f,dest.open('wb') as o:shutil.copyfileobj(f,o)
 audit={'事件':len(events),'命中單元':len({e['doc'] for e in events}),'正文漢字':sum(int(d['chars']) for d in docs),'交叉格數':len(cells),'標準化':std,'結果':'全部比對通過；未啟動模型、網絡或訓練'}
 (O/'重現驗收.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(audit,ensure_ascii=False,indent=2))
if __name__=='__main__':main()
