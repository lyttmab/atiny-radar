"""Discover public ATEEZ announcements; preserve unknown dates and source failures."""
import hashlib, json, os, re, time
from datetime import date, datetime, timezone
from pathlib import Path
from urllib.parse import urljoin, urlparse
import requests
from bs4 import BeautifulSoup
ROOT=Path(__file__).resolve().parent
BIAS='https://getbiaslog.com/fancall/ateez/'
CUT='https://fancutcut.com/en/fansigns/ateez'
JP='https://ateez-official.jp/contents/news/live'
MEMBERS=['Hongjoong','Seonghwa','Yunho','Yeosang','San','Mingi','Wooyoung','Jongho']
SESSION=requests.Session()
SESSION.headers['User-Agent']='ATINY-Radar/1.0 (public event calendar)'
def load(name):
    return json.loads((ROOT/name).read_text(encoding='utf-8'))
def fetch(url):
    r=SESSION.get(url,timeout=25);r.raise_for_status()
    return BeautifulSoup(r.text,'html.parser')
def kind(t):
    t=t.lower()
    if re.search(r'ticket|presale|예매|先行|チケット|抽選',t): return 'ticket'
    if re.search(r'concert|tour|콘서트|투어|公演|ライブ',t): return 'concert'
    if re.search(r'one.day|photo',t): return 'special'
    if 'unit' in t: return 'unit'
    if re.search(r'video|fancall|call|영상통화',t): return 'call'
    if re.search(r'fansign|fan sign|offline|in-person|팬사인|팬싸',t): return 'meet'
    return 'official'
def make(source,url,title,day=None,store='',members='unknown',typ=None):
    return {'id':source+'-'+hashlib.sha256((url+'|'+title+'|'+str(day)).encode()).hexdigest()[:18],'title':title,'store':store,'type':typ or kind(title),'date':day,'deadline':None,'members':members,'url':url,'notes':'自动发现；请打开原文核对活动日期和报名时间。公告发布日期不代表活动日期。','verified':False,'origin':source}
def links(base,pattern):
    found={}
    for a in fetch(base).select('a[href]'):
        p=urlparse(urljoin(base,a['href']))
        if p.netloc!=urlparse(base).netloc or not re.fullmatch(pattern,p.path): continue
        url=p._replace(query='',fragment='').geturl()
        title=' '.join(a.stripped_strings)
        if title or url not in found: found[url]=title
    return found
def biaslog():
    rows=[]
    for url in list(links(BIAS,r'/fancall/ateez/[^/]+/?'))[:12]:
        try:
            txt=fetch(url).get_text('\n',strip=True)
            for m in re.finditer(r'([^\n·]{2,100}?)\s*·\s*(20\d\d-\d\d-\d\d)\s*·\s*([^\n]{3,100})',txt):
                who,day,title=(x.strip() for x in m.groups())
                if not re.search(r'call|fansign|fan sign|one.day|photo',title,re.I): continue
                try: date.fromisoformat(day)
                except ValueError: continue
                members='all' if 'whole group' in who.lower() else [x for x in MEMBERS if re.search(r'\b'+x+r'\b',who,re.I)] or 'unknown'
                rows.append(make('biaslog',url,who+' · '+title,day,members=members))
            time.sleep(.6)
        except requests.RequestException: continue
    if not rows: raise ValueError('No recognizable events')
    return rows
def fancutcut():
    found=links(CUT,r'/en/fansigns/ateez/[^/]+/?')
    if not found: raise ValueError('No recognizable event links')
    rows=[]
    for url,title in list(found.items())[:30]:
        if not title or 'ended' in title.lower(): continue
        day=None
        try:
            m=re.search(r'(?:event date|fansign date)\s*[:\n]?\s*(20\d\d-\d\d-\d\d)',fetch(url).get_text('\n',strip=True),re.I)
            if m: day=date.fromisoformat(m.group(1)).isoformat()
        except (requests.RequestException,ValueError): pass
        rows.append(make('fancutcut',url,title,day));time.sleep(.6)
    return rows
def japan_news():
    rows=[]
    for url,title in links(JP,r'/contents/\d+/?').items():
        if re.search(r'ATEEZ',title,re.I) and re.search(r'TOUR|LIVE|公演|先行|チケット|観覧|抽選',title,re.I):
            rows.append(make('jp-news',url,title,None,'ATEEZ JAPAN'))
    if not rows: raise ValueError('No recognizable announcements')
    return rows[:30]
def scan_x():
    token=os.environ.get('X_BEARER_TOKEN','').strip()
    if not token: raise ValueError('X API not configured')
    handles=[x['handle'] for x in load('sources.json') if x.get('handle')]
    rows=[]
    for offset in range(0,len(handles),5):
        query='('+' OR '.join('from:'+x for x in handles[offset:offset+5])+') (ATEEZ OR 에이티즈 OR エイティーズ) -is:reply'
        params={'query':query,'max_results':25,'tweet.fields':'created_at,author_id,referenced_tweets','expansions':'author_id','user.fields':'username'}
        for _ in range(2):
            r=SESSION.get('https://api.x.com/2/tweets/search/recent',params=params,headers={'Authorization':'Bearer '+token},timeout=25)
            r.raise_for_status();p=r.json()
            users={u['id']:u['username'] for u in p.get('includes',{}).get('users',[])}
            for post in p.get('data',[]):
                t=post['text'];handle=users.get(post.get('author_id'),'i/web')
                if not re.search(r'concert|tour|ticket|presale|fan.?sign|fan.?call|video.?call|fan.?meeting|event|공연|콘서트|투어|예매|팬사인|팬싸|영상통화|응모|선예매|ライブ|公演|抽選|先行|特典|ファンミ',t,re.I): continue
                url='https://x.com/'+handle+'/status/'+post['id']
                e=make('x',url,'X 公告候选 · @'+handle,None,'@'+handle,typ=kind(t))
                original=next((ref['id'] for ref in post.get('referenced_tweets',[]) if ref['type']=='retweeted'),post['id'])
                e['id']='x-'+post['id'];e['canonical_post_id']=original
                e['source_urls']=[url,'https://x.com/i/web/status/'+original]
                rows.append(e)
            next_token=p.get('meta',{}).get('next_token')
            if not next_token: break
            params['next_token']=next_token
    return rows
def announcement_key(e):
    # Group only source-identical announcements; don't assume two stores on one date are the same.
    if e.get('origin')=='biaslog':
        title=e.get('group_label') or e['title'].split(' · ',1)[-1].strip().casefold()
        return ('biaslog',e.get('url'),e.get('date'),e.get('type'),title)
    if e.get('origin')=='x':
        return ('x',e.get('canonical_post_id') or e['id'])
    if e.get('origin')=='jp-news':
        return ('jp-news',e.get('url'))
    return ('id',e['id'])

def deduplicate(rows):
    groups={}
    for item in rows:
        e=dict(item)
        k=announcement_key(e)
        if k not in groups:
            groups[k]=e
            continue
        a=groups[k]
        if e.get('verified') and not a.get('verified'):
            a,e=e,a
            groups[k]=a
        if a.get('members')=='all' or e.get('members')=='all':
            a['members']='all'
        else:
            members=set()
            for m in (a.get('members'),e.get('members')):
                if isinstance(m,list): members.update(m)
            if members: a['members']=[m for m in MEMBERS if m in members]
        refs=set(a.get('source_urls',[])+e.get('source_urls',[]))
        refs.update(x for x in (a.get('url'),e.get('url')) if x)
        a['source_urls']=sorted(refs)
        a['aliases']=sorted(set(a.get('aliases',[])+e.get('aliases',[])+[e['id']])- {a['id']})
    for key,e in groups.items():
        if key[0]=='biaslog':
            if isinstance(e.get('members'),list) and len(e['members'])>1:
                e['title']='1:1 视频签售 · '+str(len(e['members']))+' 位成员' if e.get('type')=='call' else key[-1]+' · '+str(len(e['members']))+' 位成员'
                e['notes']='同一来源、日期及活动形式的成员记录已合并展示；具体主办方、轮次及是否与官方活动重复仍需核实。'
                # Preserve the original event label for stable grouping on later runs.
            e['group_label']=key[-1]
    return list(groups.values())

def main():
    seed=load('seed.json')
    old=load('events.json') if (ROOT/'events.json').exists() else seed
    events={e['id']:e for e in old['events']}
    events.update({e['id']:e for e in seed['events']})
    statuses=[]
    for name,url,fn in [('Biaslog',BIAS,biaslog),('FanCutCut',CUT,fancutcut),('日本官网 LIVE',JP,japan_news),('X 官方账号扫描','https://x.com/ATEEZofficial',scan_x)]:
        try:
            if fn is scan_x and not os.environ.get('X_BEARER_TOKEN','').strip():
                statuses.append({'name':name,'url':url,'status':'未配置 X API · 跳过'})
                continue
            rows=fn();n=0
            for e in rows:
                if e['id'] not in events: n+=1
                events[e['id']]=e
            statuses.append({'name':name,'url':url,'status':f'扫描成功 · {n} 条新增候选'})
        except Exception as e:
            print(name,type(e).__name__,str(e)[:120])
            statuses.append({'name':name,'url':url,'status':'扫描失败 · 保留历史数据'})
    statuses.extend({'name':x['name'],'url':x['url'],'status':('X 扫描见上方状态' if os.environ.get('X_BEARER_TOKEN') else '待配置 X API') if x.get('handle') else '官方入口 · 人工复核'} for x in load('sources.json'))
    out={'updated':datetime.now(timezone.utc).isoformat(),'sources':statuses,'events':deduplicate(events.values())}
    (ROOT/'events.json').write_text(json.dumps(out,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    (ROOT/'events.js').write_text('window.RADAR_DATA='+json.dumps(out,ensure_ascii=False).replace('</','<\\/')+';\n',encoding='utf-8')
    print(statuses)
if __name__=='__main__': main()
