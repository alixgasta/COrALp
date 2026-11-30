import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt, seaborn as sns
from matplotlib.patches import FancyBboxPatch, Circle, FancyArrowPatch
plt.rcParams['font.family']='Liberation Sans'
V=[sns.desaturate(c,.75) for c in sns.color_palette('viridis',10)]
cols=[V[0],V[2],V[4],V[6],V[8]]
steps=[
 ('Dataset\nfloristici','8.985 record',['Baseflor: 4.771','Alpi Mediterranee:\n3.501','Falla et al.: 527','Flora endemica: 186']),
 ('Riconciliazione\ntassonomica','5.457 registrazioni',['4.946 senza conflitti','448 risolti su WCVP','9 corretti a mano','15 ibridi artificiali','39 non risolte']),
 ('Arricchimento\ntramite API','IUCN e Species+',['1.283 taxa con\nconservation\nassessment','Minacce, habitat,\ntrend, quote','105 taxa in\nappendice CITES']),
 ('Evidenze di uso\nalimentare','6 fonti',['7.264 evidenze','WCFP, Gori et al.,\nAlimurgITA, Falla et al.,\nIUCN, articoli WoS','Taxa tossici\nsegnalati']),
 ('Database\nrelazionale','2.199 alimurgici',['SQLite: 26 tabelle,\n3 viste','is_edible calcolato\ndalle evidenze','Registro delle\nmodifiche']),
]
FS=15
fig,ax=plt.subplots(figsize=(18,5.6),dpi=200); ax.set_xlim(0,18); ax.set_ylim(0,5.6); ax.axis('off')
W,H,gap=3.2,5.05,0.45; x0=0.05
for i,(t,big,bl) in enumerate(steps):
    x=x0+i*(W+gap); c=cols[i]; y0=0.05
    ax.add_patch(FancyBboxPatch((x,y0),W,H,boxstyle='round,pad=0,rounding_size=0.12',fc='white',ec='#cccccc',lw=1.3))
    ax.add_patch(FancyBboxPatch((x,y0+H-1.95),W,1.95,boxstyle='round,pad=0,rounding_size=0.12',fc=c,ec=c,alpha=.18))
    ax.add_patch(Circle((x+W/2,y0+H),0.3,fc=c,ec='white',lw=2,zorder=5))
    ax.text(x+W/2,y0+H,str(i+1),ha='center',va='center',color='white',fontsize=17,fontweight='bold',zorder=6)
    ax.text(x+W/2,y0+H-0.78,t,ha='center',va='center',fontsize=FS+1.5,fontweight='bold',color='#1f1f1f',linespacing=1.1)
    ax.text(x+W/2,y0+H-1.6,big,ha='center',va='center',fontsize=FS+0.5,fontweight='bold',color=sns.desaturate(c,1) if i<4 else '#3d6b2a')
    y=y0+H-2.3
    for b in bl:
        ax.text(x+0.15,y,'•',ha='left',va='top',fontsize=FS,color=c)
        ax.text(x+0.38,y,b,ha='left',va='top',fontsize=FS,color='#333333',linespacing=1.15)
        y-=0.42+0.3*b.count('\n')+0.12
    if i<4:
        ax.add_patch(FancyArrowPatch((x+W+0.03,y0+H/2),(x+W+gap-0.03,y0+H/2),arrowstyle='-|>,head_length=8,head_width=6',color='#5c5c5c',lw=2.2))
plt.savefig('fig/Fig01_pipeline.png',bbox_inches='tight',facecolor='white')
