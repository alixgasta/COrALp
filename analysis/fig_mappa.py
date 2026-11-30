import json, matplotlib; matplotlib.use('Agg')
import matplotlib.patheffects
import matplotlib.pyplot as plt, seaborn as sns
from shapely.geometry import shape
from matplotlib.patches import Polygon as MP
plt.rcParams['font.family']='Liberation Sans'
V=sns.color_palette('viridis',10)
d=json.load(open('geo/nuts3.json'))['features']; d0=json.load(open('geo/nuts0.json'))['features']
AL={'FRK28':('Alta Savoia',V[0]),'FRK27':('Savoia',V[1]),'FRL02':('Alte Alpi',V[2]),'FRL01':("Alpi dell'Alta\nProvenza",V[3]),'FRL03':('Alpi\nMarittime',V[4]),
    'ITC20':("Valle d'Aosta",V[5]),'ITC11':('Torino',V[6]),'ITC16':('Cuneo',V[7]),'ITC31':('Imperia',V[8])}
AL={k:(n,sns.desaturate(c,.75)) for k,(n,c) in AL.items()}
OFF={'FRL03':(0.05,0.08),'ITC31':(0.05,0.0)}
def polys(g):
    s=shape(g); return list(s.geoms) if s.geom_type=='MultiPolygon' else [s]
fig,ax=plt.subplots(figsize=(7.2,7.6),dpi=300)
ax.set_facecolor('#eaf2f6')
for f in d:
    i=f['properties']['id']
    if i[:2] not in ('IT','FR','CH','MC'): continue
    for p in polys(f['geometry']):
        if i in AL: ax.add_patch(MP(list(p.exterior.coords),fc=AL[i][1],ec='white',lw=0.9,zorder=3))
        else: ax.add_patch(MP(list(p.exterior.coords),fc='#f2f2f2',ec='#d0d0d0',lw=0.4,zorder=1))
for f in d0:
    if f['properties']['id'] in ('IT','FR','CH'):
        for p in polys(f['geometry']):
            x,y=p.exterior.xy; ax.plot(x,y,color='#5c5c5c',lw=1.1,zorder=4)
for f in d:
    i=f['properties']['id']
    if i in AL:
        c=shape(f['geometry']).representative_point(); dx,dy=OFF.get(i,(0,0))
        ax.text(c.x+dx,c.y+dy,AL[i][0],ha='center',va='center',fontsize=8.5,fontweight='bold',color='white' if i!='ITC31' else '#1f1f1f',zorder=6,
                path_effects=[] if i=='ITC31' else [matplotlib.patheffects.withStroke(linewidth=2,foreground=(0,0,0,0.35))])
ax.text(8.55,45.95,'SVIZZERA',fontsize=8,color='#7a7a7a',ha='center',style='italic')
ax.text(8.6,44.75,'ITALIA',fontsize=10,color='#5c5c5c',ha='center',fontweight='bold')
ax.text(5.25,44.6,'FRANCIA',fontsize=10,color='#5c5c5c',ha='center',fontweight='bold')
ax.text(7.6,43.55,'Mar Ligure',fontsize=8,color='#5b8aa6',ha='center',style='italic')
ax.set_xlim(4.9,9.0); ax.set_ylim(43.45,46.45); ax.set_aspect(1/0.71)
ax.set_xticks([]); ax.set_yticks([])
for s in ax.spines.values(): s.set_color('#cccccc')
ax.set_title("Area di cooperazione del Programma ALCOTRA\n",fontsize=12,fontweight='bold')
ax.text(0.5,1.01,'Nove territori NUTS III: quattro italiani e cinque francesi',transform=ax.transAxes,ha='center',fontsize=8.5,color='#5c5c5c')
ax.text(0.99,0.01,'Confini: Eurostat GISCO, NUTS 2021',transform=ax.transAxes,ha='right',va='bottom',fontsize=6.5,color='#7a7a7a')
plt.savefig('fig/Fig00_mappa_ALCOTRA.png',bbox_inches='tight',facecolor='white')
