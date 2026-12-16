"""Discover public ATEEZ announcements; preserve unknown dates and source failures."""
import hashlib, json, os, re, time
from datetime import date, datetime, timezone
from pathlib import Path
from urllib.parse import urljoin, urlparse
import requests
from ai_parser import parse_notice, normalize
from rule_parser import parse_rules
from bs4 import BeautifulSoup
ROOT=Path(__file__).resolve().parent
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
    official={'ateezofficial','ateezofficialjp'}
    priority=[h for h in handles if h.lower() in official|{'fromm_store'}]
    rest=[h for h in handles if h not in priority]
    groups=[([h],True) for h in priority]+[(rest[i:i+5],False) for i in range(0,len(rest),5)]
    rows=[]; warnings=[]
    activity=r'concert|tour|ticket|presale|fan.?sign|fan.?call|video.?call|fan.?meeting|event\s*(?:open|closing)|공연|콘서트|투어|예매|팬사인|팬싸|영상\s*통화|응모|선예매|ライブ|公演|抽選|先行|ファンミ|ヨントン|签售|簽售|报名|報名'
    artist=r'ATEEZ|에이티즈|エイティーズ|艾蒂兹'
    for group,wide in groups:
        query='('+' OR '.join('from:'+h for h in group)+')'
        if not wide: query+=' (ATEEZ OR 에이티즈 OR エイティーズ)'
        query+=' -is:reply'
        params={'query':query,'max_results':25,'tweet.fields':'created_at,author_id,referenced_tweets,attachments,note_tweet,entities','expansions':'author_id,referenced_tweets.id,referenced_tweets.id.author_id','user.fields':'username'}
        try:
            for page in range(2):
                r=SESSION.get('https://api.x.com/2/tweets/search/recent',params=params,headers={'Authorization':'Bearer '+token},timeout=25)
                r.raise_for_status();p=r.json()
                users={u['id']:u['username'] for u in p.get('includes',{}).get('users',[])}
                included={u['id']:u for u in p.get('includes',{}).get('tweets',[])}
                for post in p.get('data',[]):
                    actor=users.get(post.get('author_id'),'')
                    repost=next((ref['id'] for ref in post.get('referenced_tweets',[]) if ref['type']=='retweeted'),None)
                    quote=next((ref['id'] for ref in post.get('referenced_tweets',[]) if ref['type']=='quoted'),None)
                    original=repost or post['id']
                    source=included.get(original,post)
                    t=source.get('note_tweet',{}).get('text') or source['text']
                    if quote and quote in included:
                        q=included[quote]
                        t+='\n'+(q.get('note_tweet',{}).get('text') or q['text'])
                    is_official=actor.lower() in official or (wide and group[0].lower() in official)
                    # First retrieve without keywords, then filter locally. Keep every official repost.
                    if wide and not is_official and not re.search(artist,t,re.I): continue
                    if not (is_official and repost) and not re.search(activity,t,re.I): continue
                    handle=users.get(source.get('author_id')) if original==source['id'] else None
                    handle=handle or 'i/web'
                    url='https://x.com/'+handle+'/status/'+original
                    e=make('x',url,'X 公告候选 · @'+handle,None,'@'+handle,typ=kind(t))
                    e['id']='x-'+original;e['canonical_post_id']=original
                    e['_raw']={'text':t,'published':source.get('created_at') if original==source['id'] else None}
                    e['source_urls']=list(dict.fromkeys([url,'https://x.com/'+(actor or 'i/web')+'/status/'+post['id']]))
                    e['published']=source.get('created_at') if original==source['id'] else post.get('created_at')
                    entities=(source.get('entities') or {}).get('urls',[])+(source.get('note_tweet',{}).get('entities') or {}).get('urls',[])
                    e['application_urls']=sorted(set([u['expanded_url'] for u in entities if u.get('expanded_url')]+re.findall(r'https?://(?:bit\.ly|abit\.ly|url\.kr)/[A-Za-z0-9]+',t)))
                    if repost and original not in included:
                        e['notes']='官方转发已捕获；X 未返回原始正文，需人工核对。'
                    rows.append(e)
                next_token=p.get('meta',{}).get('next_token')
                if not next_token: break
                params['next_token']=next_token
            else:
                warnings.append('/'.join(group)+' 达到分页上限')
        except requests.RequestException:
            warnings.append('/'.join(group)+' 查询失败')
    if len(warnings)==len(groups) and not rows and all('查询失败' in w for w in warnings):
        raise RuntimeError('All X queries failed')
    scan_x.warnings=warnings
    # Prefer full original text if both direct post and repost are returned.
    unique={}
    for e in rows:
        key=e['canonical_post_id']
        if key not in unique:
            unique[key]=e;continue
        prev=unique[key]
        if (bool(e['_raw'].get('published')),len(e['_raw']['text']))>(bool(prev['_raw'].get('published')),len(prev['_raw']['text'])):
            e,prev=prev,e
        prev['source_urls']=sorted(set(prev['source_urls']+e['source_urls']))
        prev['application_urls']=sorted(set(prev['application_urls']+e['application_urls']))
        unique[key]=prev
    return list(unique.values())
def announcement_key(e):
    # Group only source-identical announcements; don't assume two stores on one date are the same.
    if e.get('origin')=='x':
        return ('x',e.get('canonical_post_id') or e['id'],e.get('ai_slot'))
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
    return list(groups.values())

def merge_known_notices(rows):
    """Explicit alias mapping only; shared dates alone never identify an event."""
    rows={e['id']:dict(e) for e in rows}
    # This exact KMS notice was identified as the same manually entered video call.
    for target,duplicate in [('kms-20261223-call','x-2130849614475706606')]:
        if target not in rows or duplicate not in rows: continue
        a,b=rows[target],rows.pop(duplicate)
        a['source_urls']=sorted(set(a.get('source_urls',[])+b.get('source_urls',[])+[b['url']]))
        a['aliases']=sorted(set(a.get('aliases',[])+b.get('aliases',[])+[duplicate]))
        a['url']=b['url']
    # Match a manually checked application link to the identical Fromm notice.
    # Do not merge by day or shop alone: distinct rounds may share those fields.
    for a in list(rows.values()):
        if a.get('origin') in ('x','jp-news') or a.get('store','').lower()!='fromm store': continue
        link=a.get('url','').rstrip('/')
        if not link.startswith('https://bit.ly/'): continue
        for eid,b in list(rows.items()):
            if b.get('origin')!='x' or b.get('store','').lower()!='@fromm_store' or b.get('type')!='call': continue
            if link not in [u.rstrip('/') for u in b.get('application_urls',[])]: continue
            if any(a.get(k) and b.get(k) and a[k]!=b[k] for k in ('date','start','deadline')): continue
            for k in ('date','start','deadline','result'):
                if not a.get(k) and b.get(k): a[k]=b[k]
            a['source_urls']=sorted(set(a.get('source_urls',[])+b.get('source_urls',[])+[b['url']]))
            a['aliases']=sorted(set(a.get('aliases',[])+b.get('aliases',[])+[eid]))
            del rows[eid]
    # A Japanese listing that points to an existing event is a source, not another event.
    def canonical_url(url):
        p=urlparse(url or '')
        return (p.netloc.lower(),p.path.rstrip('/'))
    known={}
    for e in rows.values():
        if e.get('origin') not in ('x','jp-news') and e.get('url'):
            known.setdefault(canonical_url(e['url']),[]).append(e)
    for eid,e in list(rows.items()):
        if e.get('origin')!='jp-news': continue
        targets=known.get(canonical_url(e.get('url')),[])
        if not targets: continue
        for a in targets:
            a['source_urls']=sorted(set(a.get('source_urls',[])+[e['url']]))
        if len(targets)==1:
            targets[0]['aliases']=sorted(set(targets[0].get('aliases',[])+[eid]))
        del rows[eid]
    return list(rows.values())

def main():
    seed=load('seed.json')
    old=load('events.json') if (ROOT/'events.json').exists() else seed
    events={e['id']:e for e in old['events'] if e.get('origin') not in ('biaslog','fancutcut') and not any(x in e.get('url','').lower() for x in ('getbiaslog.com','fancutcut.com'))}
    events.update({e['id']:e for e in seed['events']})
    statuses=[]
    ai_cache=set(old.get('ai_cache',[]))
    ai_enabled=os.environ.get('ENABLE_PAID_AI')=='1' and bool(os.environ.get('OPENAI_API_KEY','').strip())
    ai_limit=min(30,max(0,int(os.environ.get('AI_MAX_PER_RUN','12'))))
    attempts=parsed=failed=rule_count=0
    for name,url,fn in [('日本官网 LIVE',JP,japan_news),('X 官方账号扫描','https://x.com/ATEEZofficial',scan_x)]:
        try:
            if fn is scan_x and not os.environ.get('X_BEARER_TOKEN','').strip():
                statuses.append({'name':name,'url':url,'status':'未配置 X API · 跳过'})
                continue
            rows=fn();n=0
            for e in rows:
                if e['id'] not in events: n+=1
                raw=e.pop('_raw',None)
                canonical=e.get('canonical_post_id')
                if raw and canonical in ai_cache:
                    continue
                if raw and ai_enabled and attempts<ai_limit:
                    attempts+=1
                    try:
                        result=normalize(e,parse_notice(raw))
                        # Replace unparsed copies only after successful structured parsing.
                        for eid in list(events):
                            prior=events[eid]
                            if prior.get('origin')=='x' and prior.get('canonical_post_id')==canonical and not prior.get('ai_parsed'):
                                del events[eid]
                        for row in result:
                            events[row['id']]=row
                        ai_cache.add(canonical)
                        parsed+=len(result)
                        continue
                    except Exception as exc:
                        failed+=1
                        print('AI parse failed:',type(exc).__name__)
                if raw:
                    e=parse_rules(e,raw)
                    rule_count+=1
                    for eid in list(events):
                        prior=events[eid]
                        if eid!=e['id'] and prior.get('origin')=='x' and prior.get('canonical_post_id')==canonical and not prior.get('ai_parsed'):
                            e['aliases']=sorted(set(e.get('aliases',[])+prior.get('aliases',[])+[eid]))
                            del events[eid]
                events[e['id']]=e
            warnings=getattr(scan_x,'warnings',[]) if fn is scan_x else []
            statuses.append({'name':name,'url':url,'status':f'扫描成功 · {n} 条新增候选'+(' · '+ '；'.join(warnings) if warnings else '')})
        except Exception as e:
            print(name,type(e).__name__,str(e)[:120])
            statuses.append({'name':name,'url':url,'status':'扫描失败 · 保留历史数据'})
    statuses.append({'name':'免费文字规则解析','url':'https://github.com/lyttmab/atiny-radar/blob/main/rule_parser.py','status':f'已处理 {rule_count} 条公告'})
    statuses.append({'name':'AI 公告解析','url':'https://platform.openai.com/','status':f'尝试 {attempts} 条 · 生成 {parsed} 条活动 · 失败 {failed} 条' if ai_enabled else '默认关闭 · 无 OpenAI API 调用'})
    statuses.extend({'name':x['name'],'url':x['url'],'status':('X 扫描见上方状态' if os.environ.get('X_BEARER_TOKEN') else '待配置 X API') if x.get('handle') else '官方入口 · 人工复核'} for x in load('sources.json'))
    out={'updated':datetime.now(timezone.utc).isoformat(),'sources':statuses,'events':merge_known_notices(deduplicate(events.values())),'ai_cache':sorted(ai_cache)}
    (ROOT/'events.json').write_text(json.dumps(out,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    (ROOT/'events.js').write_text('window.RADAR_DATA='+json.dumps(out,ensure_ascii=False).replace('</','<\\/')+';\n',encoding='utf-8')
    print(statuses)
if __name__=='__main__': main()
