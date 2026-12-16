"""Free, conservative multilingual extraction from announcement text."""
import re
import unicodedata
from datetime import date, datetime

DATE = r'(?P<year>20\d{2})\s*[./\-년年]\s*(?P<month>\d{1,2})\s*[./\-월月]\s*(?P<day>\d{1,2})\s*(?:일|日)?'
CLOCK = r'(?:\s*\([^)\n]{1,12}\))?\s*(?:(?P<ampm>AM|PM|오전|오후|午前|午後)\s*)?(?P<hour>\d{1,2})\s*[:：]\s*(?P<minute>\d{2})(?:\s*(?P<ampm_after>AM|PM))?'
EVENT = r'活动时间|活动日期|活動時間|活動日期|演出时间|演出日期|签售时间|簽售時間|행사\s*일시|이벤트\s*일시|팬사인회\s*일시|팬사인회\s*일정|영상통화\s*일시|공연\s*일시|진행\s*일시|開催日時|開催日|公演日時|公演日|イベント日時|event\s*date(?:\s*/\s*time)?|fansign\s*date|concert\s*date|date\s*&\s*time'
DEADLINE = r'报名截止|應募截止|应募截止|招募截止|응모\s*마감|신청\s*마감|접수\s*마감|応募締切|申込締切|受付締切|application\s*deadline|entry\s*deadline|registration\s*deadline'
RESULT = r'中选名单公布|中签公布|中選名單公布|당첨자\s*발표|당첨\s*발표|当選発表|当落発表|winner\s*announcement|results?\s*announcement'
OPEN = r'开票时间|開票時間|预售开始|예매\s*오픈|티켓\s*오픈|선예매\s*오픈|販売開始|受付開始|ticket\s*sale\s*starts?|presale\s*starts?'
MEMBERS = {'Hongjoong':r'Hongjoong|홍중|ホンジュン','Seonghwa':r'Seonghwa|성화|ソンファ','Yunho':r'Yunho|윤호|ユンホ','Yeosang':r'Yeosang|여상|ヨサン','San':r'\bSan\b|(?<![가-힣])산(?![가-힣])|サン','Mingi':r'Mingi|민기|ミンギ','Wooyoung':r'Wooyoung|우영|ウヨン','Jongho':r'Jongho|종호|ジョンホ'}
KINDS=[('special','特殊互动活动',r'one\s*day\s*class|포토카드\s*꾸미기|인생네컷|1\s*:\s*1\s*photo'),('unit','双人视频签售',r'unit\s*(?:video|call)|유닛\s*영상통화'),('call','视频签售',r'视频通话|視頻通話|线上视频签名|線上視訊|video\s*(?:call|fansign)|fancall|영상통화|ヨントン|オンライン\s*サイン'),('meet','线下签售',r'fansign|fan\s*sign|팬사인회|팬싸|サイン会'),('ticket','开票 / 预售',r'presale|선예매|티켓\s*오픈|예매|チケット|先行受付'),('concert','演唱会 / 巡演',r'concert|world\s*tour|콘서트|월드\s*투어|公演|ライブ'),('official','粉丝活动',r'fan\s*meeting|팬미팅|ファンミーティング')]
def extract(text,label):
    pattern=r'(?:'+label+r')\s*[:：]?\s*'+DATE
    matches=list(re.finditer(pattern,text,re.I))
    if not matches: return None,None
    days=set(); stamps=set()
    for m in matches:
        try: day=date(int(m['year']),int(m['month']),int(m['day'])).isoformat()
        except ValueError: return None,None
        days.add(day)
        tail=text[m.end():].split('\n',1)[0]
        # An ambiguous range or second date needs manual review.
        if re.match(r'\s*(?:~|〜|～|至|から|부터|\s+-\s+)',tail): return None,None
        clock=re.match(CLOCK,tail,re.I)
        zone=re.search(r'\b(KST|JST|UTC|GMT|PST|PDT|EST|EDT)\b',tail,re.I)
        china=re.search(r'北京时间|北京時間',tail)
        if not clock or (not zone and not china): continue
        h=int(clock['hour']);minute=int(clock['minute'])
        mer=(clock['ampm'] or clock['ampm_after'] or '').upper()
        if mer:
            if not 1<=h<=12: continue
            h=h%12+(12 if mer in ('PM','오후','午後') else 0)
        if h>23 or minute>59: continue
        offset='+08:00' if china else {'KST':'+09:00','JST':'+09:00','UTC':'+00:00','GMT':'+00:00','PST':'-08:00','PDT':'-07:00','EST':'-05:00','EDT':'-04:00'}[zone[0].upper()]
        stamps.add(f'{day}T{h:02d}:{minute:02d}:00{offset}')
    if len(days)!=1: return None,None
    return next(iter(days)),next(iter(stamps)) if len(stamps)==1 else None

def short_deadline(text, published):
    """An explicit closing marker plus date/time and KST, with publication context."""
    try:
        from datetime import timedelta, timezone
        local=datetime.fromisoformat(published.replace('Z','+00:00')).astimezone(timezone(timedelta(hours=9)))
    except (ValueError, TypeError, AttributeError): return None
    pattern=r'(?:📆|📅|🗓️?|응모\s*마감|応募締切|application\s*deadline)\s*[:：]?\s*[~〜～]\s*(\d{1,2})[./](\d{1,2})\s+(?:(AM|PM|오전|오후)\s*)?(\d{1,2}):(\d{2})\s*\(?KST\)?'
    found=set()
    for m in re.finditer(pattern,text,re.I):
        month,day,h,minute=int(m[1]),int(m[2]),int(m[4]),int(m[5])
        if m[3]:
            if not 1<=h<=12: continue
            h=h%12+(12 if m[3].upper() in ('PM','오후') else 0)
        if h>23 or minute>59: continue
        for year in (local.year,local.year+1):
            try: d=date(year,month,day)
            except ValueError: continue
            if 0<=(d-local.date()).days<=90:
                found.add(f'{d.isoformat()}T{h:02d}:{minute:02d}:00+09:00')
    return next(iter(found)) if len(found)==1 else None

def parse_rules(parent,raw):
    text=unicodedata.normalize('NFKC',raw.get('text',''))
    text=re.sub(r'https?://\S+','',text)
    e=dict(parent)
    e['rule_parsed']=True
    matched=next(((k,title) for k,title,pattern in KINDS if re.search(pattern,text,re.I)),None)
    if matched:
        e['type'],title=matched
        e['title']=title+' · '+e.get('store','')
    names=[name for name,pattern in MEMBERS.items() if re.search(pattern,text,re.I)]
    if names: e['members']=names if len(names)<8 else 'all'
    notes=[]
    cancelled=re.search(r'cancel(?:led|lation)|postponed|취소|연기|中止|延期',text,re.I)
    day,start=extract(text,OPEN if e.get('type')=='ticket' else EVENT)
    dd,deadline=extract(text,DEADLINE)
    if not dd and matched and e.get('type') in ('meet','call','unit','special') and re.search(r'event\s*open|응모|신청|fansign|fan\s*sign|팬사인|영상통화|video\s*call',text,re.I):
        deadline=short_deadline(text,raw.get('published'))
        if deadline: dd=deadline[:10]
    rd,result=extract(text,RESULT)
    if cancelled:
        day=start=dd=deadline=rd=result=None
        notes.append('可能为取消或延期公告，请核对原文。')
    e.update({'date':day,'start':start,'deadline':deadline,'result':result,'verified':False})
    if dd and not deadline: notes.append('应募截止日期：'+dd+'（具体时间或时区未确认）')
    if rd and not result: notes.append('开奖日期：'+rd+'（具体时间或时区未确认）')
    if not day: notes.append('活动日期未能从正文明确识别。')
    if day and not start: notes.append('具体时间或时区待确认。')
    e['notes']='免费规则解析 · 待核实。'+' '.join(notes)+' 请查看原始公告。'
    return e
