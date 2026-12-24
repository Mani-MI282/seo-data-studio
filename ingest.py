import pandas as pd, re, json
from io import BytesIO
from urllib.parse import urlsplit
ALIASES={
'url':['url','page','pages','address','landing page','landing page + query string','صفحه','آدرس'],
'query':['query','queries','keyword','keywords','top queries','کلمه کلیدی'],
'clicks':['clicks','click','کلیک'], 'impressions':['impressions','impression','ایمپرشن'],
'ctr':['ctr','click through rate'], 'position':['position','average position','avg position','رتبه'],
'country':['country','countries'], 'device':['device','devices'], 'date':['date','day'],
'status':['status code','status','http status','server response','status_code'],
'broken':['broken link','broken url','destination url','destination'],
'source':['page where found','source url','source','from'], 'anchor':['link text','anchor text','anchor'],
'domain':['referring domain','referring domains','domain'], 'target':['target url','target','target page'],
'sessions':['sessions','session'], 'engaged':['engaged sessions'], 'events':['key events','conversions'], 'revenue':['total revenue','revenue'],
 'title':['title','page title','title 1'], 'meta':['meta description','meta'], 'h1':['h1','h1-1'], 'canonical':['canonical','canonical link element'], 'indexability':['indexability','indexable'], 'depth':['crawl depth','depth'], 'inlinks':['inlinks','inbound links','unique inlinks'], 'outlinks':['outlinks'], 'redirect':['redirect url','redirect destination','location'], 'words':['word count','words'], 'alt':['alt text','alt'], 'anchor':['anchor','anchor text','link text'], 'rank':['rank','ranking'], 'competitor':['competitor','rival']}
def norm(s): return str(s).strip().lower().replace('_',' ').replace('ي','ی').replace('ك','ک')
def guess(cols):
 return {k:next((str(c) for c in cols if norm(c) in [norm(a) for a in v]),'') for k,v in ALIASES.items()}
def read_file(f,sheet=0):
 b=f.getvalue(); ext=f.name.rsplit('.',1)[-1].lower()
 if ext in ('xlsx','xls'): return pd.read_excel(BytesIO(b),sheet_name=sheet)
 if ext=='json': return pd.read_json(BytesIO(b))
 for enc in ['utf-8-sig','utf-16','cp1256','latin1']:
  try:
   from io import StringIO
   s=b.decode(enc)
   if ext=='txt' and '\n' in s and not any(x in s.splitlines()[0] for x in [',',';','\t']): return pd.DataFrame({'url':s.splitlines()})
   return pd.read_csv(StringIO(s),sep=None,engine='python')
  except (UnicodeError,ValueError,pd.errors.ParserError): pass
 raise ValueError('فرمت فایل قابل خواندن نیست')
def normalize(df,mapping):
 out=pd.DataFrame(index=df.index)
 for k,v in mapping.items():
  if v and v in df: out[k]=df[v]
 return out.fillna('')
def num(s):
 return pd.to_numeric(s.astype(str).str.translate(str.maketrans('۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩','01234567890123456789')).str.replace(',','',regex=False).str.replace('%','',regex=False),errors='coerce')
def clean(df):
 d=df.copy()
 for c in d.select_dtypes(include=['object','string']).columns:
  d[c]=d[c].astype(str).str.strip().str.replace('ي','ی',regex=False).str.replace('ك','ک',regex=False)
 return d
