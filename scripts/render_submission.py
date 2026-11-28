"""Render the 60-second prototype walkthrough. Add --captions for burned-in subtitles.

Requires Pillow + ffmpeg. The default public cut has no subtitles.
"""
from pathlib import Path
import json, math, subprocess, sys, textwrap
from PIL import Image, ImageDraw, ImageFont
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'docs/assets'
FONT=next((p for p in [Path('/System/Library/Fonts/Avenir Next.ttc'),Path('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf')] if p.exists()),None)
def font(n): return ImageFont.truetype(str(FONT),n) if FONT else ImageFont.load_default()
INK='#202c29'; MUTED='#66716d'; BG='#fafbf8'; BLUE='#356fc4'; GREEN='#227653'; RED='#b13e35'; GOLD='#a16412'
scenes=[
 ('One verb. A different task.','The source says keep the API alias. The handoff says remove it.','Synthetic example · illustrative timing'),
 ('Evidence before approval.','Gemini proposes findings. Exact quotes are checked locally. A human decides.','Architecture walkthrough · Gemini calls require configured credentials'),
 ('Old approval is not new permission.','A new revision supersedes the old approval. Rejected packets stay held.','Revision lifecycle · enforced by the prototype'),
 ('Only the correction crosses the gate.','Revision 3 restores the instruction. Approve the current revision to release it.','Receiver contract · current and approved'),
 ('A real, repeatable release check.','The actual desk passes all five offline release checks. No model call is used.','Actual prototype capture · offline lifecycle test'),
 ('Built for the Google Cloud path.','Cloud Run hosts the gate. Gemini reviews. Firestore holds revisions and approved memory.','Configurable architecture · cloud deployment not verified'),
 ('HandoffGuard.','Catch meaning drift before the next agent acts.','Built and narrated by Mahek · Gemini × Kaggle prototype'),
 ('Preserve the intent.','Review the handoff before it becomes an action.','Explore the source, workflow, and local prototype'),
]
timeline_path=OUT/'voiceover-timeline.json'
timeline=json.loads(timeline_path.read_text()) if timeline_path.exists() else None
voiceover=OUT/'mahek-voiceover.m4a'
video_path=OUT/('handoffguard-silent.mp4' if voiceover.exists() else 'handoffguard-demo.mp4')
W,H,FPS=1280,720,15
CAPTIONS='--captions' in sys.argv
proc=subprocess.Popen(['ffmpeg','-y','-f','rawvideo','-vcodec','rawvideo','-pix_fmt','rgb24','-s',f'{W}x{H}','-r',str(FPS),'-i','-','-an','-c:v','libx264','-preset','fast','-crf','20','-pix_fmt','yuv420p','-movflags','+faststart',str(video_path)],stdin=subprocess.PIPE,stderr=open('/private/tmp/handoffguard-render.log','w'))
proof=Image.open(OUT/'release-proof.jpg').convert('RGB')
for frame in range(60*FPS):
 t=frame/FPS; scene=int(t//10); u=(t%10)/10
 if timeline:
  cues=timeline['scenes']; k=max(i for i,cue in enumerate(cues) if cue['at']<=t)
  cue=cues[k]; scene=cue['scene']; stop=cues[k+1]['at'] if k+1<len(cues) else 60
  u=(t-cue['at'])/(stop-cue['at'])
 im=Image.new('RGB',(W,H),BG); d=ImageDraw.Draw(im)
 def txt(x,y,s,n=22,c=INK):d.text((x,y),s,font=font(n),fill=c)
 def box(x,y,w,h,title,lines,c=GREEN):
  d.rounded_rectangle((x,y,x+w,y+h),radius=12,fill='white',outline='#ccd6cf',width=2)
  d.rounded_rectangle((x,y,x+6,y+h),radius=3,fill=c)
  txt(x+24,y+22,title,26,c)
  for j,line in enumerate(lines):txt(x+24,y+67+j*30,line,20)
 def arrow(x1,y1,x2,y2,c=GREEN):
  d.line((x1,y1,x2,y2),fill=c,width=3); ang=math.atan2(y2-y1,x2-x1)
  d.polygon([(x2,y2),(x2-13*math.cos(ang-.45),y2-13*math.sin(ang-.45)),(x2-13*math.cos(ang+.45),y2-13*math.sin(ang+.45))],fill=c)
  q=(u*2)%1; x=x1+(x2-x1)*q;y=y1+(y2-y1)*q;d.ellipse((x-6,y-6,x+6,y+6),fill=c)
 txt(48,28,'HANDOFFGUARD',20,GREEN);txt(880,28,'GEMINI × KAGGLE / PROTOTYPE',16,MUTED)
 txt(48,92,scenes[scene][0],44)
 txt(48,157,scenes[scene][2],18,MUTED)
 if scene==0:
  box(48,245,500,210,'SOURCE INSTRUCTION',['Keep the deprecated API alias.','Existing clients depend on it.'],BLUE)
  box(730,245,500,210,'OUTGOING HANDOFF',['Remove the deprecated API alias.','A changed verb reverses the task.'],RED)
  arrow(570,350,710,350,RED)
  if u>.45:txt(455,490,'RELEASE HELD FOR REVIEW',24,RED)
 elif scene==1:
  for j,(a,b,c) in enumerate([('01 · Preflight',['Recognized secrets','and overrides blocked'],RED),('02 · Gemini',['Structured findings','with quoted evidence'],GREEN),('03 · Reviewer',['Quotes checked locally','Approve / reject / clarify'],BLUE)]):
   if u>j*.18:box(48+j*420,250,365,220,a,b,c)
   if j and u>j*.18:arrow(420+(j-1)*420,360,455+(j-1)*420,360)
 elif scene==2:
  box(48,250,340,220,'REVISION 1',['Approved baseline','Superseded by the edit'],GOLD)
  if u>.15:box(470,250,340,220,'REVISION 2',['Keep → remove','Reviewer rejects'],RED);arrow(405,355,450,355,RED)
  if u>.4:box(890,250,340,220,'RELEASE ENDPOINT',['Old approval: held','Rejected revision: held'],RED)
 elif scene==3:
  box(48,250,420,220,'REVISION 3',['Keep the deprecated API alias.','Corrected current revision'],GOLD)
  if u>.2:box(550,250,260,220,'REVIEWER',['Approve current','revision'],BLUE);arrow(485,350,530,350)
  if u>.5:box(890,250,340,220,'RECEIVING AGENT',['Release available','Approved revision 3'],GREEN);arrow(825,350,870,350)
 elif scene==4:
  # Actual screenshot, never a fabricated model response.
  thumb=proof.crop((0,0,proof.width,int(proof.height*.58)));thumb.thumbnail((1120,350));im.paste(thumb,((W-thumb.width)//2,215))
  txt(48,575,'32 offline tests passed · 5/5 release checks passed',20,GREEN)
 elif scene==5:
  for x,y,w,title,lines,c in [(48,230,320,'Firebase',['Optional Hosting + Auth'],BLUE),(470,230,320,'Cloud Run',['Review + release API'],GREEN),(890,230,340,'Gemini',['Review + embeddings'],GREEN),(470,440,320,'Firestore',['Revisions + memory'],GOLD),(890,440,340,'Storage / BigQuery',['Optional evidence + export'],GOLD)]:box(x,y,w,140,title,lines,c)
  arrow(380,300,450,300);arrow(805,300,870,300);arrow(630,380,630,425,GOLD)
  txt(48,460,'Local mode',24,MUTED);txt(48,502,'Python + SQLite',22);txt(48,548,'Same release policy.',20)
 elif scene==6:
  for j,(title,lines,c) in enumerate([
   ('COMPARE',['Original instruction','Proposed handoff'],BLUE),
   ('REVIEW',['Cited evidence','Human decision'],GOLD),
   ('RELEASE',['Current revision','Approved intent'],GREEN)]):
   box(48+j*420,265,365,220,title,lines,c)
   if j:arrow(420+(j-1)*420,375,455+(j-1)*420,375)
  txt(48,530,'By Mahek Ara',24,MUTED)
 else:
  for j,(a,b) in enumerate([('01','Preserve the intent.'),('02','Make the evidence visible.'),('03','Review before action.')]):
   txt(64,240+j*86,a,24,GREEN);txt(145,230+j*86,b,38)
  txt(64,535,'github.com/mahekara28/HandoffGuard',23,GREEN)
  txt(64,574,'mahekara28.github.io/HandoffGuard',20,MUTED)
 if CAPTIONS:
  d.rectangle((0,620,W,H),fill=INK)
  caption=scenes[scene][1]
  if timeline:
   caption=next((c['text'] for c in timeline['captions'] if c['start']<=t<c['end']),'')
  for j,line in enumerate(textwrap.wrap(caption,90)):txt(48,636+j*28,line,23,'#ffffff')
 d.rectangle((0,710,int(W*(t/60)),720),fill='#8bc6a4')
 txt(1170,590,f'{int(t):02d} / 60',16,MUTED)
 proc.stdin.write(im.tobytes())
 if frame==0 or (scene in [4,5] and .6<u<.6+1/(FPS*(stop-cue['at']) if timeline else FPS*10)):
  im.save(OUT/f'video-frame-{scene}.png')
proc.stdin.close()
if proc.wait():raise RuntimeError('ffmpeg failed; see render log')
if voiceover.exists():
 subprocess.run(['ffmpeg','-hide_banner','-loglevel','error','-y','-i',str(video_path),'-i',str(voiceover),
                 '-map','0:v:0','-map','1:a:0','-c:v','copy','-c:a','copy','-t','60',
                 '-metadata','title=HandoffGuard — narrated by Mahek',
                 '-movflags','+faststart',str(OUT/'handoffguard-demo.mp4')],check=True)
 video_path.unlink()
print(OUT/'handoffguard-demo.mp4')
