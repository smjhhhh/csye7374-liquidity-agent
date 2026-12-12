"""Optional report builder. Install reportlab to rebuild the PDF from the bundled evidence."""
import argparse
from pathlib import Path
import json
from reportlab.lib.colors import HexColor
from reportlab.lib.utils import simpleSplit
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

p = argparse.ArgumentParser(description=__doc__)
p.add_argument("--github", default="https://github.com/smjhhhh/csye7374-liquidity-agent", help="Published repository URL to place on page 1")
p.add_argument("--video", help="Optional presentation link")
p.add_argument("--output", default="Net-Liquidity-Agent.pdf")
args = p.parse_args()
P = Path(__file__).resolve().parent
read = lambda s: json.loads((P / "evidence" / (s+".json")).read_text(encoding="utf-8"))
metrics = read("summary")
routing = read("holdout-results")
demo = read("model-demo")
W, H = 612, 792
c = canvas.Canvas(str(args.output), pagesize=(W,H))
c.setTitle("Net Liquidity Agent | CSYE 7374")
fonts = []
for name, file, alt in [("Body","segoeui","Helvetica"),("Bold","segoeuib","Helvetica-Bold"),
                        ("Serif","georgia","Times-Roman"),("Mono","consola","Courier")]:
    path = Path("C:/Windows/Fonts") / (file + ".ttf")
    if path.exists():
        pdfmetrics.registerFont(TTFont(name,str(path)))
        fonts.append(name)
    else:
        fonts.append(alt)
B,D,S,M=fonts
ink="#153a3b"
muted="#476460"
teal="#076F5F"
rule="#CBDBD6"
wash="#EDF5F0"
rust="#A1492A"
sand="#FCF0E6"
white="#FFFFFF"
X,R=46,566
def box(x,y,w,h,col):
    c.setFillColor(HexColor(col))
    c.rect(x,H-y-h,w,h,fill=1,stroke=0)

def line(x,y,x2,y2,col=rule,weight=.6):
    c.setStrokeColor(HexColor(col))
    c.setLineWidth(weight)
    c.line(x,H-y,x2,H-y2)

def txt(x,y,s,size=10.5,f=B,col=ink,align="left"):
    c.setFont(f,size)
    c.setFillColor(HexColor(col))
    draw={"left":c.drawString,"right":c.drawRightString,"center":c.drawCentredString}
    draw[align](x,H-y,str(s))

def para(y,s,x=X,w=520,size=10.8,leading=15,col=ink,f=B):
    lines=simpleSplit(s,f,size,w)
    for j,li in enumerate(lines):
        txt(x,y+leading*j,li,size,f,col)
    return y+leading*len(lines)

def link(x,y,label,url,size=9):
    txt(x,y,label,size,D,teal)
    width=pdfmetrics.stringWidth(label,D,size)
    line(x,y+2,x+width,y+2,teal,.45)
    c.linkURL(url,(x,H-y-3,x+width,H-y+size),relative=0,thickness=0)

def header(no,section,title):
    box(0,0,W,6,teal)
    txt(X,36,"CSYE 7374     /     AGENTIC AI",9,D,teal)
    txt(R,36,section.upper(),9,D,muted,"right")
    line(X,49,R,49)
    txt(X,90,title,29,S)
    line(X,746,R,746)
    txt(X,764,"NET LIQUIDITY AGENT     /     FALL 2026",8.5,D,muted)
    txt(R,764,f"{no}   /   3",9,D,teal,"right")

def sub(y,s):
    txt(X,y,s,15.5,D)

def entry(y,k,v):
    txt(X,y,k,10.5,D,teal)
    return para(y,v,163,403,10.4,14.5)

def note(y,h,k,v,alarm=False):
    a=rust if alarm else teal
    box(X,y,520,h,sand if alarm else wash)
    box(X,y,3,h,a)
    txt(X+15,y+20,k,11,D,a)
    bottom=para(y+38,v,X+15,490,10.2,14,ink)
    if bottom-9 > y+h: print("Tight note",k,bottom-9,y+h)

def tab(y,cols,rows,xs,emph=()):
    box(X,y,520,23,ink)
    for i,k in enumerate(cols):
        txt(xs[i],y+15,k,9,D,white,"right" if i else "left")
    for j,row in enumerate(rows):
        yy=y+23+j*25
        if j%2==0:box(X,yy,520,25,wash)
        for i,k in enumerate(row):
            high=(j,i) in emph
            txt(xs[i],yy+16,k,10.2,D if high or i==0 else B,teal if high else ink,"right" if i else "left")
        line(X,yy+25,R,yy+25)

header(1,"Mingjie Shen    /    Individual final project","Net Liquidity Agent")
base = args.github.rstrip("/")
link(X,112,base,base,9.4)
if args.video:
    link(472,112,"Recorded demo",args.video)
para(141,"Which balance explains a change in US net liquidity? Can a forecast be justified with the data available on that date? This bilingual agent reconstructs a snapshot, explains the change, projects a path and checks a past projection against its outcome.",size=11.7,leading=16.5)
sub(211,"From loan records to time-sensitive evidence")
para(232,"The mortgage mini project queried 150 synthetic loans and logged tool calls. Its post-check could flag issues without correcting the answer. The new agent can stop a calculation when an input is stale. It preserves partial answers and shows which checks passed. Codex assisted with code, tests and report preparation.")
link(X,296,"Project design and setup",base+"/blob/main/README.md")
link(204,296,"Tool traces",base+"/blob/main/evidence/model-demo.json")
link(302,296,"Evaluation data",base+"/tree/main/evidence")
link(433,296,"Data and attribution",base+"/blob/main/SOURCE.md")
box(X,318,520,89,wash)
txt(60,337,"DECISION SNAPSHOT     /     SEPTEMBER 18, 2026     /     USD BILLIONS",8.6,D,teal)
for x,k,v in [(60,"Fed assets","6,746.548"),(207,"Treasury cash","972.675"),(347,"Reverse repos","0.576"),(472,"Net liquidity","5,773.297")]:
    txt(x,360,k,9.5,D,muted)
    txt(x,389,v,17.2,S)
for x,op in [(177,"-"),(317,"-"),(443,"=")]:txt(x,388,op,17,S,teal)
sub(438,"How the agent decides what to return")
entry(462,"1   Choose a task","A local Qwen model or offline rules select a level, change, forecast or review. Python parses the date and horizon. Ambiguous prompts can trigger a clarification.")
entry(516,"2   Check inputs","The original model delays weekly Fed assets (WALCL) by two calendar days, uses the prior Treasury General Account (TGA) close and takes overnight reverse repos (RRP) on the decision day. These are replay assumptions.")
entry(581,"3   Build the path","The calendar method adds net issuance and average non-debt flows on comparable dates in the prior three years. The seasonal method uses the median change over those years. The original model averages both TGA paths and holds WALCL and RRP fixed.")
entry(658,"4   Verify or stop","Python recomputes balances in millions and reconciles signed contributions. A review fixes the forecast before accessing the target observations. Unsupported tasks and missing evidence appear in the trace.")
txt(X,731,"Sources",8.8,D,muted)
for x,label,url in [(92,"WALCL","https://fred.stlouisfed.org/series/WALCL"),(153,"Treasury statement","https://fiscaldata.treasury.gov/datasets/daily-treasury-statement/"),(265,"RRPONTSYD","https://fred.stlouisfed.org/series/RRPONTSYD"),(348,"Treasury auctions","https://www.treasurydirect.gov/auctions/how-auctions-work/"),(462,"H.4.1 timing","https://www.federalreserve.gov/releases/h41/")]:link(x,731,label,url,8.8)
c.showPage()

header(2,"Agent reliability","Did the agent choose the right task?")
para(119,"An exact plan requires three matches at once. The agent must select the correct task, decision date and number of weekdays. Both planners share the same date parser and scope checks. A fallback to rules counts as a failure for the model.",size=11.3,leading=16)
sub(188,"A separate test after prompt development")
para(209,"An initial Qwen prompt scored 23/24 on development questions. After clarifying that Python checks the date and horizon, Qwen scored 24/24 on the same set. The planner was then frozen. A separate authoring agent created 36 new questions without seeing the implementation, split evenly between English and Chinese and across six intents.")
tab(273,["Question set","N","Rules","Local Qwen","Fallbacks"],[["Development","24","21/24","24/24","0"],["New prompts","36","24/36","35/36","0"]],[57,251,346,457,553],[(1,3)])
txt(X,367,"Qwen3.5-35B-A3B, Q4_K_M quantization, temperature 0. One scored run per new question.",9.4,B,muted)
note(384,82,"A correct calculation can answer the wrong question","A Chinese prompt asked for Fed assets minus Treasury cash and reverse repos. Rules rejected it. Qwen requested a forecast. That calculation passed every check but answered the wrong question. A new check routes this balance formula to the level tool. The table preserves the original score.",True)
sub(495,"What changes when timing is enforced?")
para(516,"Across 432 dates with both comparisons available, joining records by observation date used a TGA balance too early on all 432 under the model’s lag convention. It also advanced WALCL on 176 dates. The median absolute gap between the two snapshots was $20.895bn. This measures sensitivity to timing assumptions, not forecast skill.")
note(581,80,"December 8, 2026    /    Partial answer","The balances supported a $5,851.545bn level. The latest auction announcement was October 15, already 53 days old at the December 7 TGA anchor. The agent withheld the projection under an explicit seven-day freshness rule. That limit is a prototype setting.")
para(685,"Tests also corrupt the measurement scale and a forecast value, remove future observations and alter future auction awards. The port matched the prior Python model over 2,060 forecast steps to within $0.000001bn. Matching the original implementation only establishes calculation fidelity.",size=10.2,leading=14.2)
c.showPage()

header(3,"Forecast evaluation","When does the blend help?")
para(118,"The replay starts each Friday from January 3, 2025 through September 25, 2026. It tests three horizons on 91 origins. Of 273 possible pairs, 15 lacked an origin RRP and 14 lacked a target observation. All four methods use the same remaining 244 pairs.",size=11.3,leading=16)
sub(184,"Mean absolute error in net liquidity, USD billions")
rows=[]
for h,x in metrics["horizons"].items():
    rows.append([h+" days",str(x["n"])]+[f"{x['mae'][m]:.2f}" for m in ("flat","calendar","seasonal","blend")]+[f"{x['coverage']*100:.1f}%"])
tab(200,["Horizon","N","Flat","Calendar","Seasonal","Blend","Coverage"],rows,[56,157,218,305,394,464,554],[(0,5),(1,5),(2,4)])
para(317,"Lower error is better. Flat holds all three balances constant. Coverage measures how often the realized level fell inside the blend’s band. Targets use exact TGA and RRP observations and the latest WALCL observation through that date.",size=9.45,leading=13.3,col=muted)
para(368,"The blend beat flat on 51/81, 58/82 and 48/81 forecasts. The 10-day mean absolute error fell from $90.02bn to $64.18bn. At 15 days, seasonal alone did better than the blend. The two components can disagree enough for averaging to hurt.")
sub(431,"The largest miss came from one origin")
txt(X,453,"May 30 to June 20, 2025    /    Actual minus forecast, USD billions",10,D,muted)
r=demo[5]["review"]
colors=[teal,"#419B87","#A1492A"]
cur=46
for i,(k,v) in enumerate(r["parts"].items()):
    w=520*v/r["error"]
    box(cur,468,w-1,15,colors[i])
    cur+=w
for x,(k,v),col in zip([X,184,351],r["parts"].items(),[teal,teal,rust]):
    txt(x,502,k+"   +"+f"{v:.3f}",10.3,D,col)
txt(R,502,"Total   +334.175",10.3,D,ink,"right")
para(526,"The 15-day blend projected $5,842.078bn. The realized level was $6,176.253bn. RRP fell from $315.657bn to $138.283bn while the model held it constant. That assumption explains over half the miss. Flat also missed, by $218.510bn.")
note(577,83,"Wider bands covered more outcomes at a cost","The original band reverses TGA error percentiles 20 and 80. A separate test fit both bands on the same 143 complete cases from 2022 to 2024. On 82 targets, using full net errors raised 10-day coverage from 48.8% to 63.4%. Width rose from $104.61bn to $154.82bn. The agent retains the original band.")
para(682,"The files were captured on December 9, 2026. Revised values, weekday approximations and overlapping targets limit the evidence. This retrospective comparison cannot establish live performance. The next test should archive forecasts before the corresponding releases.",size=10.1,leading=14)
txt(X,733,"Python 3.10+    /    python evaluate.py    /    python bands.py    /    python -m unittest discover",9.2,M,teal)
c.showPage()
c.save()
