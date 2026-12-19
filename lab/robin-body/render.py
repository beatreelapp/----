# Run beside Robin.ora with Python, Pillow and ffmpeg.
from PIL import Image
import zipfile,io,math,subprocess
im=Image.open(io.BytesIO(zipfile.ZipFile('Robin.ora').read('mergedimage.png'))).convert('RGB').resize((512,768))
p=subprocess.Popen('ffmpeg -v error -y -f rawvideo -pix_fmt rgb24 -s 512x768 -r 25 -i - -c:v libx264 -crf 18 -pix_fmt yuv420p -movflags +faststart Robin-body.mp4'.split(),stdin=subprocess.PIPE)
for i in range(125):
    t=2*math.pi*i/125
    breath=(1-math.cos(t))/2
    def point(x,y):
        lift=min(1,max(0,(320-y)/150))
        hair=max(0,1-abs(x-300)/30)*max(0,1-abs(y-116)/40)
        hem=max(0,1-abs(y-411)/47)*min(1,max(0,(112-abs(x-250))/35))
        dx=breath*(x-250)*.038*math.exp(-((y-195)/59)**2)
        dx+=hair*4*math.sin(2*t)+hem*3*math.sin(t+.012*y)
        return x-dx,y+4*lift*breath+hem*1.6*math.sin(t+x*.048)
    mesh=[((x,y,x+16,y+16),sum((point(a,b) for a,b in [(x,y),(x,y+16),(x+16,y+16),(x+16,y)]),())) for y in range(0,768,16) for x in range(0,512,16)]
    p.stdin.write(im.transform(im.size,Image.Transform.MESH,mesh,Image.Resampling.BICUBIC).tobytes())
p.stdin.close()
assert p.wait()==0
