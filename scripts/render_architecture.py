"""Render the submission architecture. Requires Pillow + diagrams icon assets."""
from pathlib import Path
import math
from PIL import Image, ImageDraw, ImageFont
import sys

ROOT=Path(__file__).resolve().parents[1]
ASSETS=ROOT/'docs/assets'
ICONS=Path(sys.prefix)/f'lib/python{sys.version_info.major}.{sys.version_info.minor}/site-packages/resources'
W,H=2048,1660
im=Image.new('RGB',(W,H),'#f7f9fc');d=ImageDraw.Draw(im)
FONT='/System/Library/Fonts/Supplemental/Arial.ttf'
BOLD='/System/Library/Fonts/Supplemental/Arial Bold.ttf'
INK='#172b4d'; MUTED='#52627b'; BLUE='#4285f4'; GREEN='#23894d'; GOLD='#b47d00'
def text(x,y,s,n=23,c=INK,bold=False):
 d.text((x,y),s,font=ImageFont.truetype(BOLD if bold else FONT,n),fill=c)
def box(x,y,w,h,title,lines=(),icon=None,color=BLUE,fill='white',n=24):
 d.rounded_rectangle((x,y,x+w,y+h),radius=14,fill=fill,outline='#d9e2ef',width=2)
 tx=x+22
 if icon:
  p=ICONS/icon
  if p.exists():
   a=Image.open(p).convert('RGBA');a.thumbnail((50,50));im.paste(a,(x+20,y+18),a);tx=x+82
 text(tx,y+24,title,n,color,True)
 yy=y+(80 if icon else 66)
 for line in lines:text(x+22,yy,line,21);yy+=29
def arrow(points,color='#6a7d97',dash=False):
 if dash:
  for (x1,y1),(x2,y2) in zip(points,points[1:]):
   length=math.hypot(x2-x1,y2-y1)
   for k in range(0,int(length),18):
    a=k/length;b=min(k+9,length)/length
    d.line((x1+(x2-x1)*a,y1+(y2-y1)*a,x1+(x2-x1)*b,y1+(y2-y1)*b),fill=color,width=3)
 else:d.line(points,fill=color,width=3,joint='curve')
 (x1,y1),(x2,y2)=points[-2:];a=math.atan2(y2-y1,x2-x1)
 d.polygon([(x2,y2),(x2-13*math.cos(a-.5),y2-13*math.sin(a-.5)),(x2-13*math.cos(a+.5),y2-13*math.sin(a+.5))],fill=color)

text(56,34,'HANDOFFGUARD / SYSTEM & DEPLOYMENT ARCHITECTURE',20,BLUE,True)
text(56,80,'Evidence before the next agent acts.',49,INK,True)
d.rounded_rectangle((56,158,1992,255),14,fill='#eaf4ee',outline='#bad9c7',width=2)
text(80,177,'VERIFIED TODAY',19,GREEN,True)
text(300,177,'GitHub Pages: project + MP4   |   Local desk: Python + SQLite',25,INK,True)
text(300,216,'32 offline tests passed · 5/5 release checks · Gemini calls and GCP deployment still require live validation.',21,MUTED)

# GCP is an explicit target boundary, not a representation of running resources.
d.rounded_rectangle((320,296,1992,1500),18,fill='white',outline=BLUE,width=3)
text(350,315,'GOOGLE CLOUD PROJECT',23,BLUE,True)
text(1045,317,'CONFIGURATION IN REPO / CLOUD NOT LIVE VERIFIED',19,MUTED,True)

d.rounded_rectangle((350,375,720,1020),14,fill='#fffcf2',outline='#e3be53',width=2)
text(372,394,'01 / FIREBASE ACCESS',21,GOLD,True)
box(373,446,324,171,'Firebase Hosting',['Optional HTTPS desk','Rewrite to Cloud Run'],icon='firebase/develop/hosting.png',color=GOLD,n=23)
box(373,654,324,200,'Firebase Auth',['Verified ID tokens','Member / reviewer UIDs','Separate receiver access'],icon='firebase/develop/authentication.png',color=GOLD,n=23)
text(374,893,'Alternative demo auth:',20,MUTED,True)
text(374,927,'X-Review-Token header',21)
text(374,961,'Secrets never in the browser.',19,MUTED)

box(820,446,530,398,'Cloud Run · HandoffGuard',[],icon='gcp/compute/run.png',color=BLUE,n=26)
for yy,num,title,desc in [(539,'1','Preflight','Block recognized secrets / overrides'),(622,'2','Semantic review','Gemini findings → exact-quote validation'),(705,'3','Decision + revision gate','Approve / reject / clarify current revision')]:
 d.ellipse((844,yy,882,yy+38),fill='#eaf1fe');text(856,yy+4,num,24,BLUE,True)
 text(900,yy-1,title,24,INK,True);text(900,yy+32,desc,20,MUTED)
box(820,904,530,116,'Receiver release API',['Only the approved current revision crosses.'],color=GREEN,fill='#f0f8f2',n=25)

box(1475,398,475,180,'Gemini',['Structured review + embeddings','Developer API OR Vertex AI route','Configured model availability required'],icon='gcp/ml/vertex-ai.png',n=26)
box(1475,625,475,180,'Firestore Native',['Revisioned packets + atomic updates','Approved memory / 768-d vectors','Local backend alternative: SQLite'],icon='gcp/database/firestore.png',n=26)
box(1475,853,475,140,'Cloud Storage',['Optional evidence archive','Object creation uses generation guard'],icon='gcp/storage/storage.png',color=GOLD,n=26)
box(1475,1030,475,133,'BigQuery',['Optional manual aggregate export','risk_export.py / no raw source text'],icon='gcp/analytics/bigquery.png',color=GOLD,n=26)

# Primary request, persistence and release routes.
arrow([(697,531),(820,531)]);text(730,498,'HTTPS',17,MUTED)
arrow([(697,743),(780,743),(780,804),(820,804)]);text(729,762,'ID token',17,MUTED)
arrow([(1350,515),(1410,515),(1410,488),(1475,488)])
arrow([(1350,670),(1475,670)]);text(1375,640,'persist',17,MUTED)
arrow([(1350,789),(1408,789),(1408,924),(1475,924)],dash=True)
arrow([(1085,844),(1085,904)],GREEN);text(1103,863,'policy gate',17,GREEN)
arrow([(1950,715),(1972,715),(1972,1095),(1950,1095)],dash=True);text(1735,1004,'batch counts',17,MUTED)

box(40,446,230,195,'Producer agent',['Google ADK','Context Relay','Source + handoff'],color=MUTED,n=23)
box(40,696,230,175,'Human reviewer',['Inspect evidence','Approve / reject','Request clarification'],color=MUTED,n=23)
box(40,922,230,140,'Receiving agent',['Poll release API','Use reviewed intent'],color=GREEN,n=23)
arrow([(270,494),(303,494),(303,365),(1085,365),(1085,446)])
arrow([(270,778),(336,778),(336,531),(373,531)])
arrow([(820,974),(745,974),(745,1090),(300,1090),(300,1000),(270,1000)],GREEN)

# Delivery and supporting services are separated from the request plane.
d.rounded_rectangle((350,1200,1960,1470),14,fill='#f5f7fc',outline='#d7deea',width=2)
text(372,1221,'02 / DELIVERY & OPERATIONS — DEPLOYMENT CONFIGURATION',21,BLUE,True)
box(373,1280,285,158,'Cloud Build',['Docker build','cloudbuild.yaml'],icon='gcp/devtools/build.png',n=23)
box(704,1280,285,158,'Artifact Registry',['Container images','BUILD_ID tags'],icon='gcp/devtools/container-registry.png',n=21)
box(1035,1280,285,158,'Secret Manager',['Model / review keys','Runtime injection'],icon='gcp/security/secret-manager.png',n=22)
box(1366,1280,265,158,'IAM identity',['Runtime account','Least privilege'],icon='gcp/security/iam.png',n=23)
box(1677,1280,260,158,'Cloud Logging',['Metadata only','No handoff text'],icon='gcp/operations/logging.png',n=21)
arrow([(658,1355),(704,1355)]);arrow([(989,1355),(1015,1355),(1015,1181),(1390,1181),(1390,828),(1350,828)])
text(1050,1108,'Deploy tagged image',19,MUTED)
text(1050,1138,'Cloud Run /healthz probes',19,MUTED)

text(56,1540,'READING THE DIAGRAM',19,BLUE,True)
text(350,1539,'Solid: primary request + state path    Dashed: optional archive / batch export',23)
text(350,1581,'No VPC, GKE, load balancer or queue is implied. Managed service boundaries follow the current source configuration.',20,MUTED)
im.save(ASSETS/'gcp-architecture.png',optimize=True)
print(ASSETS/'gcp-architecture.png')
