import re,os,sys,json,time,base64,io,urllib.request,urllib.error
s=open('team/troie_chat.py').read();exec(s[s.index("def zai("):s.index("def gem(")])
from PIL import Image,ImageDraw
k=os.environ.get('ZAI_API_KEY','').strip();print('KEY', 'present' if k else 'MISSING', len(k)>20)
im=Image.new('RGB',(400,500),'black');d=ImageDraw.Draw(im);d.ellipse((100,100,300,300),fill='red');d.text((120,400),'SPLIT  SPEED  42',fill='white');b=io.BytesIO();im.save(b,'JPEG')
for name,a in (('TEXT',('Answer JSON only: {"sum": 17+25}',)),('VISION',('What shape and colour is in the picture and what words? JSON only: {"shape":"","colour":"","words":""}',[('Picture:',base64.b64encode(b.getvalue()).decode())]))):
    t=time.time();print(name,zai(*a),round(time.time()-t,1),'s')
# raw error text if any (never the key)
for m in ('glm-4.7-flash','glm-4.6v-flash'):
    try:
        r=urllib.request.urlopen(urllib.request.Request('https://api.z.ai/api/paas/v4/chat/completions',data=json.dumps({'model':m,'messages':[{'role':'user','content':'say ok'}],'max_tokens':20}).encode(),headers={'Content-Type':'application/json','Authorization':'Bearer '+k}),timeout=90);print('RAW',m,'ok',json.load(r).get('usage'))
    except urllib.error.HTTPError as e:print('RAW',m,e.code,e.read()[:300])
    except Exception as e:print('RAW',m,str(e)[:200])
