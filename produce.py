import os,re,subprocess,sys,shutil,wave,time,urllib.parse
import requests
from PIL import Image
import imageio_ffmpeg
FF=imageio_ffmpeg.get_ffmpeg_exe();ROOT=os.path.dirname(os.path.abspath(__file__));os.chdir(ROOT)
WORK=os.path.join(ROOT,'work');os.makedirs(WORK,exist_ok=True)
def log(m):print(m,flush=True)
def run(cmd):
 log('$ '+' '.join(map(str,cmd)));subprocess.run(cmd,check=True)
def dur(f):
 out=subprocess.run([FF,'-i',f],capture_output=True,text=True).stderr
 m=re.search(r'Duration: (\d+):(\d+):([0-9.]+)',out)
 return int(m.group(1))*3600+int(m.group(2))*60+float(m.group(3)) if m else 0
def parse():
 t=open('dialogue-5min.md',encoding='utf-8').read();segs=[];cur=[];title=''
 for line in t.splitlines():
  if line.startswith('## '):
   if cur:segs.append((title,cur))
   title=line[3:].strip();cur=[]
  m=re.match(r'.*(أبو سعيد|أبو علي)\s*[:：]\s*[«"](.+?)[»"]\s*$',line)
  if m:cur.append((m.group(1),m.group(2).strip()))
 if cur:segs.append((title,cur))
 return [(t,s) for t,s in segs if s]
def first_path(r):
 if isinstance(r,(list,tuple)):return first_path(r[0])
 if isinstance(r,dict):return r.get('path') or r.get('url')
 return r
def images():
 from gradio_client import Client
 prompts={
 'abu-saeed':"Photorealistic front-facing upper-body portrait of an elderly male macaque monkey, grey muzzle and wise expression, wearing authentic traditional Hadrami men's clothing from Mukalla Yemen: a white embroidered kummah cap, a clean cream long-sleeve buttoned qamis shirt fully covering his chest, a wide brown kamar belt around the waist, and a folded beige habwa cloth draped over one shoulder. Mouth closed, neutral gentle expression, looking directly at camera, centered, plain warm light background, ultra detailed fur, natural daylight, no text, no bare chest, no green sarong",
 'abu-ali':"Photorealistic front-facing upper-body portrait of a young adult male macaque monkey with light golden-brown fur and cheerful expression, wearing authentic traditional Hadrami men's clothing from Mukalla Yemen: a white embroidered kummah cap, a clean light-blue long-sleeve buttoned qamis shirt fully covering his chest, a dark brown kamar belt around the waist, and a folded striped habwa cloth over one shoulder. Mouth closed, gentle smile, looking directly at camera, centered, plain warm light background, ultra detailed fur, natural daylight, no text, no bare chest, no green sarong"}
 for name,prompt in prompts.items():
  out=os.path.join(WORK,name+'.png')
  if os.path.exists(out):log('exists '+out);continue
  for a in range(3):
   try:
    c=Client('black-forest-labs/FLUX.1-schnell',verbose=False)
    r=c.predict(prompt,seed=42 if name=='abu-saeed' else 77,randomize_seed=False,width=1024,height=1024,guidance_scale=0,num_inference_steps=4,api_name='/infer')
    src=first_path(r);log(name+' FLUX '+str(src));Image.open(src).convert('RGB').resize((512,512)).save(out);break
   except Exception as e:
    log(f'FLUX {name} attempt {a+1} ERR {type(e).__name__}: {str(e)[:400]}');time.sleep(20)
  else:raise RuntimeError('FLUX failed '+name)
BGS=['Khor al-Mukalla.jpg','Mukalla port Yemen.jpg','Trading on the Al Mukalla street Yemen 08 Feb 2010.jpg','Sikkat Yaqoub.jpg','Al-Gwayzi Fort.jpg','Mukalla.jpg','Old Mukalla.jpg','Sultan al-Quaiti Palace.jpg','Mukalla Museum.jpg','Al-mukalla.webp','YEMEN MUKALLA.jpg','Khor al-Mukalla.jpg']
def backgrounds():
 credits=[]
 for i,title in enumerate(BGS):
  out=os.path.join(WORK,f'bg{i}.png')
  api='https://commons.wikimedia.org/w/api.php?action=query&titles='+urllib.parse.quote('File:'+title)+'&prop=imageinfo&iiprop=url|extmetadata&iiurlwidth=1280&format=json'
  data=requests.get(api,headers={'User-Agent':'monkeys-video/1.0'},timeout=60).json()
  page=list(data['query']['pages'].values())[0];info=page['imageinfo'][0]
  meta=info.get('extmetadata',{});lic=meta.get('LicenseShortName',{}).get('value','')
  artist=re.sub('<[^>]+>','',meta.get('Artist',{}).get('value',''))
  log(f'BG {i} {title} license={lic} artist={artist}')
  credits.append(f'{i}: {title} | {lic} | {artist} | {info["descriptionurl"]}')
  if os.path.exists(out):continue
  raw=os.path.join(WORK,f'bg{i}_raw')
  open(raw,'wb').write(requests.get(info.get('thumburl',info['url']),headers={'User-Agent':'monkeys-video/1.0'},timeout=120).content)
  im=Image.open(raw).convert('RGB');W,H=im.size;s=max(1280/W,720/H)
  im=im.resize((int(W*s+1),int(H*s+1)));x=(im.size[0]-1280)//2;y=(im.size[1]-720)//2
  im.crop((x,y,x+1280,y+720)).save(out)
 open(os.path.join(WORK,'credits.txt'),'w',encoding='utf-8').write('\n'.join(credits))
 log('backgrounds done')
def tts_line(text,who,out):
 from gradio_client import Client,handle_file
 speed=0.95 if who=='أبو سعيد' else 1.05
 for a in range(3):
  try:
   c=Client('smsonsmson/arabic-voice-cloning',verbose=False)
   r=c.predict(text,handle_file('salim-voice-combined-enhanced.wav'),[],'🇾🇪 اللهجة اليمنية (Yemeni)',0.75,1.0,5.0,50,0.85,speed,True,api_name='/clone_voice')
   src=first_path(r);log(f'TTS ok dur={dur(src):.1f}')
   run([FF,'-y','-i',src,'-ar','24000','-ac','1',out]);return
  except Exception as e:
   log(f'TTS attempt {a+1} ERR {type(e).__name__}: {str(e)[:400]}');time.sleep(20)
 raise RuntimeError('TTS failed')
def joy(img,audio,out):
 from gradio_client import Client,handle_file
 for a in range(3):
  try:
   c=Client('Acuna-personal/joyvasa-avatar',verbose=False)
   r=c.predict(handle_file(img),handle_file(audio),2.0,'Animal',api_name='/generate')
   src=first_path(r);log(f'JOY ok dur={dur(src):.1f}');shutil.copy(src,out);return
  except Exception as e:
   log(f'JOY attempt {a+1} ERR {type(e).__name__}: {str(e)[:500]}');time.sleep(30)
 raise RuntimeError('JOY failed')
def silence(sec,out):
 with wave.open(out,'wb') as w:
  w.setnchannels(1);w.setsampwidth(2);w.setframerate(24000);w.writeframes(b'\x00\x00'*int(sec*24000))
def concat(files,out):
 lst=out+'.txt';open(lst,'w').write('\n'.join(f"file '{os.path.abspath(f)}'" for f in files))
 run([FF,'-y','-f','concat','-safe','0','-i',lst,'-c','copy',out])
def produce():
 images();backgrounds();segs=parse();log(f'scenes={len(segs)} lines={sum(len(s) for _,s in segs)}')
 tracks=[]
 for i,(title,seg) in enumerate(segs):
  parts={'أبو سعيد':[],'أبو علي':[],'full':[]}
  for j,(who,text) in enumerate(seg):
   f=os.path.join(WORK,f's{i}_{j}.wav')
   if not os.path.exists(f):log(f'TTS scene {i+1}/{len(segs)} line {j+1} {who}: {text}');tts_line(text,who,f)
   d=dur(f);parts['full'].append(f)
   for k in ['أبو سعيد','أبو علي']:
    if k==who:parts[k].append(f)
    else:
     sf=os.path.join(WORK,f'sil_{i}_{j}_{k}.wav');silence(d,sf);parts[k].append(sf)
  scene={}
  for k,v in parts.items():
   o=os.path.join(WORK,f'scene{i}_{k}.wav');concat(v,o);scene[k]=o
  tracks.append(scene);log(f'scene {i+1} audio dur={dur(scene["full"]):.1f}')
 full=os.path.join(WORK,'full.wav');concat([t['full'] for t in tracks],full);log(f'FULL AUDIO dur={dur(full):.1f}')
 vids=[]
 for i,t in enumerate(tracks):
  pair={}
  for who,img in [('أبو سعيد','abu-saeed.png'),('أبو علي','abu-ali.png')]:
   o=os.path.join(WORK,f'joy{i}_{who}.mp4')
   if not os.path.exists(o):log(f'JOY scene {i+1}/{len(tracks)} {who}');joy(os.path.join(WORK,img),t[who],o)
   pair[who]=o
  o=os.path.join(WORK,f'comp{i}.mp4')
  if not os.path.exists(o):
   run([FF,'-y','-loop','1','-i',os.path.join(WORK,f'bg{i}.png'),'-i',pair['أبو سعيد'],'-i',pair['أبو علي'],'-i',t['full'],'-filter_complex','[1:v]scale=560:560[a];[2:v]scale=560:560[b];[0:v][a]overlay=40:120[v1];[v1][b]overlay=680:120,format=yuv420p[v]','-map','[v]','-map','3:a','-r','25','-shortest','-c:v','libx264','-preset','veryfast','-crf','20','-c:a','aac',o])
  vids.append(o);log(f'scene {i+1} composed dur={dur(o):.1f}')
 raw=os.path.join(WORK,'raw.mp4');concat(vids,raw);d=dur(raw);log(f'RAW dur={d:.1f}')
 final=os.path.join(ROOT,'final.mp4')
 if d<300:
  run([FF,'-y','-i',raw,'-vf',f'tpad=stop_mode=clone:stop_duration={300-d:.2f},format=yuv420p','-af','apad=whole_dur=300','-t','300','-c:v','libx264','-preset','veryfast','-crf','20','-c:a','aac',final])
 elif d>300:
  r=d/300;run([FF,'-y','-i',raw,'-filter_complex',f'[0:v]setpts=PTS/{r:.4f}[v];[0:a]atempo={r:.4f}[a]','-map','[v]','-map','[a]','-t','300','-c:v','libx264','-preset','veryfast','-crf','20','-c:a','aac',final])
 else:shutil.copy(raw,final)
 info=subprocess.run([FF,'-i',final],capture_output=True,text=True).stderr
 log('FINAL '+str([l.strip() for l in info.splitlines() if 'Duration' in l or 'Stream' in l]))
 for sec in [5,60,150,240,295]:
  run([FF,'-y','-ss',str(sec),'-i',final,'-frames:v','1',os.path.join(WORK,f'frame{sec}.png')])
 vol=subprocess.run([FF,'-i',final,'-af','volumedetect','-f','null','-'],capture_output=True,text=True).stderr
 log('VOL '+str([l.strip() for l in vol.splitlines() if 'mean_volume' in l or 'max_volume' in l]))
 log(f'FINAL DONE dur={dur(final):.1f} size={os.path.getsize(final)}')
if __name__=='__main__':
 stage=sys.argv[1] if len(sys.argv)>1 else 'all'
 {'images':images,'backgrounds':backgrounds,'all':produce}[stage]()
