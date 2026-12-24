import streamlit as st
import pandas as pd, json, sqlite3, io, zipfile
from pathlib import Path
import db, ingest, analyze, export
st.set_page_config(page_title='SEO Data Studio',layout='wide',page_icon='📊')
st.markdown('''<style> .stApp {direction:rtl} [data-testid="stSidebar"] {direction:rtl} h1,h2,h3,p,label {text-align:right} [data-testid="stMetric"] {border:1px solid #8884;border-radius:12px;padding:12px} </style>''',unsafe_allow_html=True)
db.init()
st.sidebar.title('SEO Data Studio')
projects=db.query('SELECT * FROM projects ORDER BY id DESC')
with st.sidebar.expander('ساخت پروژه'):
 with st.form('project'):
  name=st.text_input('نام پروژه'); domain=st.text_input('دامنه'); client=st.text_input('کارفرما'); ok=st.form_submit_button('ایجاد')
  if ok and name.strip():
   db.execute('INSERT INTO projects(name,domain,client,created) VALUES(?,?,?,?)',(name,domain,client,db.now())); st.rerun()
if not projects:
 st.info('از منوی کناری یک پروژه بسازید.'); st.stop()
p=st.sidebar.selectbox('پروژه فعال',[r['id'] for r in projects],format_func=lambda x:next(r['name'] for r in projects if r['id']==x))
nav=st.sidebar.radio('بخش‌ها',['داشبورد','ورود داده','تحلیل داده','مقایسه Snapshot','موتور قوانین','پرونده URL','تسک‌ها','بریف محتوا','آزمایش‌ها','بانک دانش','شبیه‌ساز','گزارش و پشتیبان'])
snaps=db.query('SELECT id,name,kind,created,filename FROM snapshots WHERE project=? ORDER BY id DESC',(p,))
ids=[r['id'] for r in snaps]; labels={r['id']:f"{r['name']} | {r['kind']} | {r['created']} | #{r['id']}" for r in snaps}
def pick(label='داده',key=None): return st.selectbox(label,ids,format_func=lambda x:labels[x],key=key)
def downloads(tables):
 a,b,c=st.columns(3)
 with a: st.download_button('Excel',export.excel(tables),'report.xlsx')
 with b: st.download_button('Word',export.word(tables),'report.docx')
 with c: st.download_button('CSV (جدول اول)',next(iter(tables.values())).to_csv(index=False).encode('utf-8-sig'),'report.csv')
if nav=='داشبورد':
 st.title('داشبورد پروژه'); a,b,c=st.columns(3); a.metric('فایل‌های ثبت‌شده',len(snaps)); b.metric('تسک‌ها',len(db.records(p,'task'))); c.metric('آزمایش‌ها',len(db.records(p,'experiment')))
 if snaps: st.dataframe(pd.DataFrame(snaps),use_container_width=True)
 st.caption('داده‌ها و تنظیمات هر پروژه مستقل ذخیره می‌شوند.')
 if st.button('افزودن داده نمونه'):
  d=pd.DataFrame({'url':['https://example.com/a','https://example.com/b','https://example.com/c'],'query':['سنگ قبر','سنگ قبر','سنگ مرمر'],'clicks':[40,15,12],'impressions':[3000,900,450],'position':[6,9,12]}); db.save_snapshot(p,'نمونه','gsc',d,'demo'); st.rerun()
elif nav=='ورود داده':
 st.title('مرکز ورود داده')
 kinds=['gsc','ga4','crawl','broken','backlinks','links','other']
 kind=st.selectbox('نوع داده',kinds); files=st.file_uploader('فایل‌ها',type=['csv','xlsx','xls','txt','json'],accept_multiple_files=True)
 for i,f in enumerate(files):
  with st.expander(f.name,expanded=True):
   try:
    sheet=0
    if f.name.lower().endswith(('.xlsx','.xls')):
     sheets=pd.ExcelFile(io.BytesIO(f.getvalue())).sheet_names; sheet=st.selectbox('Sheet',sheets,key=f'sheet{i}')
    raw=ingest.read_file(f,sheet); raw.columns=[str(x) for x in raw.columns]; st.dataframe(raw.head(20)); guess=ingest.guess(raw.columns)
    opts=['']+list(raw.columns); mapping={}
    with st.expander('نگاشت ستون‌ها'):
     for k,v in guess.items(): mapping[k]=st.selectbox(k,opts,index=opts.index(v) if v in opts else 0,key=f'm{i}_{k}')
    if st.checkbox('پاک‌سازی فاصله و ی/ک',key=f'clean{i}'): raw=ingest.clean(raw)
    d=ingest.normalize(raw,mapping)
    if not len(d.columns): st.warning('حداقل یک ستون نگاشت کنید.'); continue
    st.caption(f'{len(d)} ردیف، {len(d.columns)} ستون نگاشت‌شده'); st.dataframe(d.head(10))
    if st.button('ذخیره Snapshot',key=f'save{i}'):
     db.save_snapshot(p,f.name,kind,d,f.name); st.success('ذخیره شد')
   except Exception as e: st.error(f'خطا در خواندن فایل: {e}')
elif nav=='تحلیل داده':
 st.title('تحلیل داده')
 if not ids: st.info('ابتدا فایل وارد کنید.'); st.stop()
 sid=pick(); kind=next(r['kind'] for r in snaps if r['id']==sid); d=db.load_snapshot(sid)
 tables=analyze.analyze(d,kind)
 for name,t in tables.items():
  with st.expander(f'{name} — {len(t)}',expanded=True): st.dataframe(t,use_container_width=True)
 if kind=='gsc' and 'clicks' in d and 'url' in d:
  chart=d.assign(clicks=ingest.num(d.clicks)).groupby('url').clicks.sum().sort_values(ascending=False).head(20); st.bar_chart(chart)
 downloads(tables)
elif nav=='مقایسه Snapshot':
 st.title('مقایسه دو Snapshot')
 if len(ids)<2: st.info('دو فایل ذخیره کنید.'); st.stop()
 a=pick('قدیمی','old'); b=pick('جدید','new'); x=db.load_snapshot(a); y=db.load_snapshot(b)
 keys=sorted(set(x.columns)&set(y.columns))
 if not keys: st.warning('ستون مشترک وجود ندارد.'); st.stop()
 key=st.selectbox('کلید تطبیق',keys); st.caption('برای مقایسه معتبر، نوع و محدوده دو خروجی باید یکسان باشد. نبودن در فایل جدید به معنی رفع مشکل نیست.')
 t=analyze.compare(x,y,key); st.dataframe(t); downloads({'comparison':t})
elif nav=='موتور قوانین':
 st.title('قوانین اختصاصی')
 if not ids: st.info('ابتدا داده وارد کنید.'); st.stop()
 sid=pick(); d=db.load_snapshot(sid)
 with st.form('rule'):
  title=st.text_input('نام قانون'); col=st.selectbox('ستون',list(d.columns)); op=st.selectbox('عملگر',['بزرگتر','کوچکتر','برابر','شامل']); val=st.text_input('مقدار'); priority=st.selectbox('اولویت',['بالا','متوسط','پایین']); action=st.text_input('اقدام پیشنهادی'); save=st.form_submit_button('ذخیره قانون')
 if save and title: db.add_record(p,'rule',dict(title=title,col=col,op=op,val=val,priority=priority,action=action)); st.rerun()
 rules=db.records(p,'rule'); tables={}
 for r in rules:
  if r['col'] not in d: continue
  s=d[r['col']]; op=r['op']; v=r['val']; mask=None
  if op in ['بزرگتر','کوچکتر']:
   try: mask=ingest.num(s)>float(v) if op=='بزرگتر' else ingest.num(s)<float(v)
   except ValueError: st.warning('مقدار عددی نامعتبر: '+r['title']); continue
  elif op=='برابر': mask=s.astype(str)==v
  else: mask=s.astype(str).str.contains(v,regex=False,na=False)
  t=d[mask]; st.write(r['title'],len(t),r['action']); st.dataframe(t); tables[r['title']+' '+str(r['id'])]=t
 if tables: downloads(tables)
elif nav=='پرونده URL':
 st.title('SEO Workbench')
 url=st.text_input('URL دقیق صفحه'); found=False
 if url:
  for s in snaps:
   d=db.load_snapshot(s['id']); cols=[c for c in ['url','source','target','broken'] if c in d]
   if not cols: continue
   mask=pd.Series(False,index=d.index)
   for c in cols: mask|=d[c].astype(str).eq(url)
   if mask.any():
    found=True; st.subheader(labels[s['id']]); st.dataframe(d[mask])
  if not found: st.info('رکورد منطبق یافت نشد.')
  for kind in ['task','note']:
   for r in db.records(p,kind):
    if r.get('url')==url: st.write(r)
  with st.form('note'):
   note=st.text_area('یادداشت صفحه'); ok=st.form_submit_button('ذخیره')
   if ok and note: db.add_record(p,'note',dict(url=url,text=note)); st.rerun()
elif nav in ['تسک‌ها','بریف محتوا','آزمایش‌ها','بانک دانش']:
 kind={'تسک‌ها':'task','بریف محتوا':'brief','آزمایش‌ها':'experiment','بانک دانش':'knowledge'}[nav]; st.title(nav)
 with st.form('record'):
  title=st.text_input('عنوان'); url=st.text_input('URL'); text=st.text_area('شرح / فرضیه / ساختار / راه‌حل'); owner=st.text_input('مسئول'); priority=st.selectbox('اولویت',['بالا','متوسط','پایین']); status=st.selectbox('وضعیت',['جدید','در انتظار','در حال انجام','انجام‌شده','نیازمند بررسی','تأییدشده']); due=st.date_input('موعد'); ok=st.form_submit_button('ثبت')
  if ok and title: db.add_record(p,kind,dict(title=title,url=url,text=text,owner=owner,priority=priority,status=status,due=str(due))); st.rerun()
 rec=db.records(p,kind)
 if rec:
  t=pd.DataFrame(rec); st.dataframe(t); downloads({nav:t})
  rid=st.selectbox('رکورد برای تغییر',list(t.id),format_func=lambda i: str(i)+' - '+str(t[t.id==i].iloc[0]['title']))
  row=next(r for r in rec if r['id']==rid); new=st.selectbox('وضعیت جدید',['جدید','در انتظار','در حال انجام','انجام‌شده','نیازمند بررسی','تأییدشده'],index=['جدید','در انتظار','در حال انجام','انجام‌شده','نیازمند بررسی','تأییدشده'].index(row['status']))
  if st.button('به‌روزرسانی وضعیت'):
   row['status']=new; payload={k:v for k,v in row.items() if k not in ['id','created']}; db.execute('UPDATE records SET payload=? WHERE id=? AND project=?',(json.dumps(payload,ensure_ascii=False),rid,p)); st.rerun()
elif nav=='شبیه‌ساز':
 st.title('شبیه‌ساز رشد')
 imp=st.number_input('ایمپرشن دوره',min_value=0,value=10000); current=st.number_input('CTR فعلی درصد',0.,100.,2.); conv=st.number_input('نرخ تبدیل درصد',0.,100.,2.); order=st.number_input('ارزش متوسط سفارش',min_value=0,value=1000000)
 rows=[]
 for name,default in [('محافظه‌کارانه',2.5),('متوسط',3.),('خوش‌بینانه',4.)]:
  ctr=st.number_input('CTR '+name,0.,100.,default,key=name); clicks=imp*(ctr-current)/100; rows.append({'سناریو':name,'کلیک اضافه':round(clicks,1),'تبدیل اضافه':round(clicks*conv/100,2),'ارزش تخمینی':round(clicks*conv/100*order)})
 t=pd.DataFrame(rows); st.dataframe(t); st.caption('با فرض ثابت بودن ایمپرشن، نرخ تبدیل و ارزش سفارش؛ پیش‌بینی قطعی نیست.'); downloads({'سناریو':t})
elif nav=='گزارش و پشتیبان':
 st.title('پشتیبان و گزارش')
 if ids:
  sid=pick(); d=db.load_snapshot(sid); kind=next(r['kind'] for r in snaps if r['id']==sid); downloads(analyze.analyze(d,kind))
 st.caption('پشتیبان کامل پایگاه داده همه پروژه‌ها؛ شامل داده‌های حساس است.')
 with db.conn() as c:
  c.execute('PRAGMA wal_checkpoint(FULL)')
 st.download_button('دانلود پشتیبان SQLite',(db.DATA/'studio.sqlite3').read_bytes(),'studio.sqlite3')
