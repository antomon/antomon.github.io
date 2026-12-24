"""Render standalone previews of Appendix D using the executed simulation."""
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib as mpl
from matplotlib.colors import ListedColormap
from matplotlib.patches import Patch
from matplotlib.ticker import PercentFormatter
import seaborn as sns
import numpy as np
import renewable_trust_simulation as sim

OUT = Path(__file__).parent / 'figures'
OUT.mkdir(exist_ok=True)
ink, navy, teal, amber, slate, pale, white = '#172B4D','#254B76','#087F8C','#B65C20','#64748B','#E2E8F0','#FFFFFF'
code = {sim.N:0,sim.U:1,sim.Y:2}
operational = np.array([[code[v] for v in values] for values in sim.results.values()]).T
proofs = np.array([[code[inputs[f'proof_{s}']] for inputs in sim.stages.values()] for s in sim.systems])
stages = ['Baseline','Under\nreview','Assumption\nrejected','Migration\nevaluated']

def heading(fig, kicker, title, subtitle):
    fig.text(.055,.95,kicker,fontsize=10,weight='bold',color=teal)
    fig.text(.055,.885,title,fontsize=18,weight='bold',color=ink)
    fig.text(.055,.835,subtitle,fontsize=11,color=slate)

def save(fig, name):
    for suffix in ('png','svg'):
        fig.savefig(OUT/f'{name}.{suffix}',dpi=180,facecolor=white)
    plt.close(fig)

with mpl.rc_context():
    sns.set_theme(style='white',font='DejaVu Sans',rc={'figure.facecolor':white,'axes.facecolor':white,'text.color':ink,'xtick.color':ink,'ytick.color':ink,'svg.fonttype':'path'})
    fig,axes = plt.subplots(1,2,figsize=(13,6.8))
    fig.subplots_adjust(left=.105,right=.965,top=.72,bottom=.26,wspace=.31)
    for ax,mat,title in zip(axes,(proofs,operational),('A. Assumed proof status','B. Operational assurance')):
        sns.heatmap(mat,ax=ax,cmap=ListedColormap([amber,pale,teal]),vmin=0,vmax=2,cbar=False,linewidths=3,linecolor=white,xticklabels=stages,yticklabels=[f'System {s}' for s in sim.systems])
        for (r,c),v in np.ndenumerate(mat):
            ax.text(c+.5,r+.5,['NO','OPEN','YES'][v],ha='center',va='center',weight='bold',fontsize=11,color=ink if v==1 else white)
        ax.set_title(title,loc='left',weight='bold',fontsize=12,color=navy,pad=12)
        ax.set_xticklabels(stages,rotation=0,fontsize=10)
        ax.set_yticklabels([f'System {s}' for s in sim.systems],rotation=0,fontsize=10)
        ax.tick_params(length=0)
    heading(fig,'RENEWABLE DIGITAL TRUST / FAILURE SIMULATION','When proofs remain valid but trust must be renewed','Four hypothetical systems · Four ordinal events')
    fig.legend(handles=[Patch(facecolor=teal,label='Satisfied'),Patch(facecolor=pale,label='Unresolved'),Patch(facecolor=amber,label='Unsatisfied')],loc='lower center',bbox_to_anchor=(.5,.14),ncol=3,frameon=False)
    fig.text(.055,.085,'Independent recovery restores System A; a shared dependency prevents recovery of System C.',fontsize=10,color=ink)
    fig.text(.055,.035,'Source: executed synthetic dependency model. Proof validity is an input, not a measured result.',fontsize=9,color=slate)
    save(fig,'assurance-evolution')

with mpl.rc_context():
    sns.set_theme(style='whitegrid',font='DejaVu Sans',rc={'figure.facecolor':white,'axes.facecolor':white,'text.color':ink,'xtick.color':ink,'ytick.color':ink,'svg.fonttype':'path'})
    fig,ax=plt.subplots(figsize=(11,6.8))
    fig.subplots_adjust(left=.12,right=.95,top=.73,bottom=.29)
    x=np.arange(len(stages)); p=(proofs==2).mean(axis=0); c=(operational==2).mean(axis=0)
    ax.step(x,p,where='post',color=navy,ls='--',lw=2.5,label='Assumed proof validity')
    ax.step(x,c,where='post',color=teal,lw=3,label='Operational assurance')
    ax.scatter(x,c,color=teal,s=65,zorder=5)
    ax.fill_between(x,c,p,step='post',color=amber,alpha=.12)
    for i,v in enumerate(c):
        ax.annotate(f'{v:.0%}',(i,v),xytext=(0,12 if i==len(c)-1 else -20),textcoords='offset points',ha='center',fontsize=11,weight='bold',color=teal)
    ax.set(xlim=(-.15,3.15),ylim=(0,1.12),xticks=x,xticklabels=stages,yticks=[0,.25,.5,.75,1],ylabel='Share of modeled systems')
    ax.yaxis.set_major_formatter(PercentFormatter(1))
    ax.grid(axis='x',visible=False); sns.despine(ax=ax)
    ax.legend(loc='lower center',bbox_to_anchor=(.5,-.35),ncol=2,frameon=False,fontsize=10)
    heading(fig,'RENEWABLE DIGITAL TRUST / PORTFOLIO RESILIENCE','Mathematical validity and operational assurance diverge','Synthetic event sequence · Four hypothetical systems')
    fig.text(.055,.085,'The shaded region is a modeled assurance gap, not a probability of compromise.',fontsize=10,color=ink)
    fig.text(.055,.035,'Source: executed synthetic dependency model. Stages are ordinal events, not elapsed time.',fontsize=9,color=slate)
    save(fig,'assurance-continuity')
