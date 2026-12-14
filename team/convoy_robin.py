"""Owner-only convoy assistant. Generated changes remain unmerged."""
import base64, json, os, re, subprocess, sys
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import HTTPError

env=os.environ
game=Path('cortege-live.html')
source=game.read_text()
memory=json.loads(Path('team/convoy-memory.json').read_text())
repo=env.get('GITHUB_REPOSITORY','beatreelapp/algeria-rooms')
root='https://github.com/'+repo
models=[('GEMINI_API_KEY','gemini/gemini-3.1-flash-lite'),('GROQ_API_KEY','groq/llama-3.3-70b-versatile'),('OPENROUTER_API_KEY','openrouter/openrouter/free'),('GEMINI_API_KEY','gemini/gemini-2.5-flash')]
keys=[(k,m) for k,m in models if env.get(k) and m]
def gh(path,data=None,method=None):
    req=Request('https://api.github.com/repos/'+repo+'/'+path,data=None if data is None else json.dumps(data).encode(),method=method,headers={'Authorization':'Bearer '+env['GH_TOKEN'],'Content-Type':'application/json','User-Agent':'convoy-team'})
    with urlopen(req,timeout=30) as f:return json.load(f)
def check(html):
    if not all(x in html for x in ('function tick(','function draw(','window.convoyEvent','cortege-cars.js','</html>')):raise ValueError()
    scripts=re.findall(r'<script>(.*?)</script>',html,re.S)
    if not scripts:raise ValueError()
    subprocess.run(['node','--check'],input='\n'.join(scripts),text=True,check=True,capture_output=True,timeout=12)
def apply(edits):
    html=source
    if not edits or len(edits)>16:raise ValueError()
    for change in edits:
        a,b=change['old'],change['new']
        if not a or html.count(a)!=1 or len(a)+len(b)>18000:raise ValueError()
        html=html.replace(a,b,1)
    if html==source:raise ValueError()
    check(html)
    return html
def speed(task):
    match=re.search(r'\((\d+)\+Math.min\(5,convoy.length',source)
    if not match or not re.search('سرع|بط[ئءي]|نقص السرعة',task):return
    n=int(match[1])
    target=max(6,min(24,n+(-1 if re.search('نقص|بط|خف|قلل',task) else 1)))
    return [{'old':match[0],'new':match[0].replace('('+str(n),'('+str(target),1)}]
def request(prompt,model,key,mock=None):
    from openhands.sdk import LLM,Message,TextContent
    llm=LLM(model=model,api_key=key,num_retries=0,timeout=65)
    response=llm.completion(messages=[Message(role='user',content=[TextContent(text=prompt)])],**({'mock_response':mock} if mock else {}))
    text=''.join(getattr(c,'text','') for c in response.message.content)
    return json.loads(text[text.index('{'):text.rindex('}')+1])
def plan(task,history,execute):
    if not keys:
        changes=speed(task)
        if changes:
            return 'تعديل السرعة الأساسية بدرجة واحدة',apply(changes) if execute else None,'محلي'
        if re.search('حالة|وين وصل|واش بقى|مرحبا|تشخيص',task):
            return memory['status']+' • '+ '، '.join(memory['pending'])+'\\nالوضع المحلي يعمل. جرّب «نقص السرعة» ثم «طبق». المحادثة الذكية تحتاج مفتاحاً في [إعدادات اللعبة]('+root+'/settings/secrets/actions/new).',None,'محلي'
        return 'لم أنفّذ التغيير. أضف GEMINI_API_KEY أو GROQ_API_KEY أو OPENROUTER_API_KEY في [أسرار اللعبة]('+root+'/settings/secrets/actions/new) ثم اكتب كمّل.',None,'محلي'
    visible='\n'.join(line for line in source.splitlines() if len(line)<1800)
    if execute and speed(task):
        visible='\n'.join(l for l in visible.splitlines() if 'convoy.length' in l or 's+=' in l)
    if not execute:visible='\n'.join(l for l in visible.splitlines() if 'function ' in l or 'perform(' in l)
    prompt=('أنت مساعد لعبة الكورتاج. افهم الدارجة وأجب باختصار. لا تدع تنفيذ شيء. لا تقترح روابط أو أوامر خارج اللعبة. '
            'Return JSON only {"reply":"Arabic answer","edits":[{"old":"exact unique substring","new":"replacement"}]}. '
            +('Implement only the latest approved request. Keep existing features. No edits if unclear.' if execute else 'Discussion only. Explain or propose a specific plan. edits must be empty.')+
            '\nMemory:'+json.dumps(memory,ensure_ascii=False)+'\nCurrent source (large assets omitted):\n'+visible+'\nEarlier thread:'+history+'\nRequest:'+task)
    for k,m in keys:
        try:
            import contextlib, io
            with contextlib.redirect_stdout(io.StringIO()),contextlib.redirect_stderr(io.StringIO()):
                result=request(prompt,m,env[k])
            reply=result['reply'][:1300]
            if not isinstance(reply,str) or not reply.strip():continue
            if execute and result.get('edits'):return reply,apply(result['edits']),m
            if execute and speed(task):continue
            return reply,None,m
        except Exception as exc:
            print(m,type(exc).__name__,getattr(exc,"status_code",None))
            continue
    if execute and speed(task):return 'لم ينجح اتصال النماذج. جهّزت تعديل السرعة محلياً.',apply(speed(task)),'محلي'
    return 'تعذّر الحصول على رد صالح من النماذج المتاحة. لم تُنشر تعديلات. اكتب كمّل لإعادة المحاولة.',None,'احتياطي'
def publish(html,n,task):
    Path("proposed.html").write_text(html)
    preview=re.sub(r'<script src="cortege-cars.js[^"]*"></script>',lambda _: '<script>'+Path('cortege-cars.js').read_text()+'</script>',html)
    Path('preview.html').write_text(preview)
    return '\n[حمّل convoy-preview بعد انتهاء الفحص]('+root+'/actions/runs/'+env['GITHUB_RUN_ID']+')\nافتح preview.html مع الإنترنت. نجح فحص صياغة JavaScript فقط. لم تتغير اللعبة الأساسية.'
def chat():
    event=json.loads(Path(env['GITHUB_EVENT_PATH']).read_text())
    issue=event['issue']
    if issue['user']['login']!=repo.split('/')[0] or 'pull_request' in issue:return
    n=issue['number'];path=f'issues/{n}/comments'
    msg=event.get('comment',issue)
    if msg['user']['login']!=issue['user']['login']:return
    rows=[];page=max(1,(issue['comments']+99)//100)
    for p in range(max(1,page-1),page+1):rows+=gh(path+f'?per_page=100&page={p}')
    marker='<!--convoy-'+str(msg['id'])+'-->'
    if any(x['user']['login']=='github-actions[bot]' and marker in x['body'] for x in rows):return
    prior=[x for x in rows if x['id']<msg['id'] and (x['user']['login']==issue['user']['login'] or (x['user']['login']=='github-actions[bot]' and '<!--convoy-' in x['body']))]
    history='\n'.join(x['user']['login']+': '+x['body'][:900] for x in prior[-12:])
    text=msg['body'].strip()[:2500] if 'comment' in event else 'حالة'
    resume=bool(re.fullmatch('كمل|كمّل|طبق|طبّق|نفذ|نفّذ|ابدأ|ابدا|واصل',text))
    execute=resume or bool(re.match(r'^(طبق|طبّق|نفذ|نفّذ|عدل|غيّر|أضف|اضف|صلح|انقص|زيد)\s',text))
    if resume:
        text=''
        for x in reversed(prior):
            if x['user']['login']=='github-actions[bot]':
                if 'convoy-preview' in x['body']:break
                continue
            if x['body'].strip() not in ('كمل','كمّل','طبق','طبّق','نفذ','نفّذ','ابدأ','ابدا','واصل','حالة','تشخيص'):
                text=x['body'][:2500];break
    if not text:reply='حدّد التعديل التالي. إذا عندك معاينة سابقة جرّبها قبل المتابعة.'
    else:
        reply,html,model=plan(text,history,execute)
        reply='**'+model+'** · '+reply.replace('@','＠')
        if html:reply+=publish(html,n,text)
        elif execute:reply+='\nلا يوجد تعديل جديد.'
    if any(env[k] in reply for k,m in keys):raise ValueError()
    gh(path,{'body':reply+'\n'+marker})
if __name__=='__main__':
    if sys.argv[1]=='test':
        check(source)
        assert source
        try:apply([dict(old='function ',new='')])
        except ValueError:pass
        else:raise AssertionError()
    else:chat()
