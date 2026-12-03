"""Render six print and screen figures from the audited tables."""
import csv
import json
import math
from study import HERE
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter, MaxNLocator
import numpy as np

DEST = HERE/"figures"
DEST.mkdir(exist_ok=True)
TEAL, BLUE, INK, MUTED, WARM = "#08665F","#476087","#162A33","#48606D","#B34C2D"
plt.rcParams.update({"font.family":"DejaVu Sans","font.size":10,"axes.spines.top":False,
                     "axes.spines.right":False,"axes.spines.left":False,"axes.spines.bottom":False,
                     "axes.labelcolor":MUTED,"text.color":INK,"axes.titlecolor":INK,
                     "xtick.color":MUTED,"ytick.color":MUTED,"xtick.major.size":0,
                     "ytick.major.size":0,"svg.fonttype":"none","svg.hashsalt":"experiment-three"})


def layout(title, note, columns=1, height=5.5):
    fig, axes = plt.subplots(1,columns,figsize=(10.8,height),squeeze=False)
    fig.subplots_adjust(left=.09,right=.965,top=.735,bottom=.205,wspace=.18)
    fig.text(.086,.898,title,fontsize=19,weight="bold")
    fig.text(.088,.84,note,color=MUTED,fontsize=10.5)
    for ax in axes[0]:
        ax.grid(axis="y",color="#D8E1E4",lw=.7)
        ax.set_axisbelow(True)
        ax.tick_params(pad=7)
    return fig,axes[0]


def finish(fig,name,note):
    fig.text(.088,.048,note,fontsize=9.4,color=MUTED)
    fig.savefig(DEST/(name+".png"),dpi=300,facecolor="white")
    fig.savefig(DEST/(name+".svg"),metadata={"Date":None},facecolor="white")
    plt.close(fig)


def versions(ax,x,compact=False):
    ax.set_xlim(.68,len(x)+.32)
    ax.set_xticks(x[::2] if compact and len(x)>10 else x)
    ax.set_xlabel("Prompt version",labelpad=8)


def line(ax,x,y,label,color,dash=False):
    ax.plot(x,y,marker="s" if dash else "o",ms=5 if dash else 5.6,lw=1.9 if dash else 2.25,
            markerfacecolor="white" if dash else color,markeredgewidth=1.3,
            linestyle="--" if dash else "-",color=color,label=label,zorder=3)


def legend(ax):
    ax.legend(loc="lower left",bbox_to_anchor=(-.01,1.015),ncol=2,frameon=False,
              borderaxespad=0,handlelength=2.7,columnspacing=1.8)


def curves(dev,val,peak):
    x=np.arange(1,len(dev)+1)
    d=np.array([r["useful_f1"] for r in dev])
    v=np.array([r["useful_f1"] for r in val])
    fig,(ax,)=layout("Useful feedback classification across prompt versions",
                     "Starfield   /   100 development and 100 validation reviews   /   M2 human labels")
    low,high=([r[k] for r in val] for k in ("lower_95","upper_95"))
    ax.fill_between(x,low,high,color="#DEEFEB",lw=0)
    line(ax,x,d,"Development",BLUE,True)
    line(ax,x,v,"Validation",TEAL)
    ax.scatter(peak,v[peak-1],s=120,facecolor="white",edgecolor=TEAL,lw=2,zorder=5)
    ax.text(1,1.065,f"Selected    V{peak}  ·  {v[peak-1]:.3f}",transform=ax.transAxes,ha="right",
            fontsize=11,weight="bold",color=TEAL)
    ax.set_ylim(math.floor(min(min(low),min(d))*20)/20-.006,1.005)
    ax.set_ylabel("Useful-class F1",labelpad=10)
    versions(ax,x)
    legend(ax)
    finish(fig,"01-useful-f1","Shading shows pointwise 95% validation intervals from 2,000 stratified bootstrap samples. The ring marks the earliest maximum.")

    for rates in [True,False]:
        fig,axes=layout("Precision and recall for useful reviews" if rates else "Where classification errors occurred",
                        "Each version classified the same 100 reviews in each split. Both panels share a vertical scale.",columns=2)
        keys=("precision","recall") if rates else ("fp","fn")
        series=[r[k] for r in dev+val for k in keys]
        for ax,rows,name in zip(axes,[dev,val],["Development","Validation"]):
            ax.set_title(name,loc="left",fontweight="bold",pad=12)
            for k,color,dash in zip(keys,[BLUE,TEAL] if rates else [WARM,BLUE],[True,False]):
                line(ax,x,[r[k] for r in rows],k.title() if rates else {"fp":"False positives","fn":"False negatives"}[k],color,dash)
            versions(ax,x,True)
            if rates:
                ax.set_ylim(math.floor(min(series)*10)/10-.02,1.025)
                ax.yaxis.set_major_formatter(PercentFormatter(1,decimals=0))
            else:
                ax.set_ylim(-.45,max(series)+1)
                ax.yaxis.set_major_locator(MaxNLocator(integer=True,nbins=6))
        axes[0].set_ylabel("Rate" if rates else "Reviews",labelpad=9)
        handles,labels=axes[0].get_legend_handles_labels()
        fig.legend(handles,labels,loc="upper right",bbox_to_anchor=(.975,.936),ncol=2,frameon=False)
        finish(fig,"02-precision-recall" if rates else "03-errors",
               "Precision measures the share of predicted useful reviews confirmed by humans. Recall measures the share of human positives found."
               if rates else "False positives are reviews the model alone marked useful. False negatives are human positives the model missed.")

    fig,(ax,)=layout("Development and validation F1 gap",
                     "Positive values indicate higher development F1. Negative values indicate higher validation F1.")
    gap=100*(d-v)
    ax.bar(x,gap,color=[BLUE if g>=0 else TEAL for g in gap],width=.62)
    for i,g in zip(x,gap):
        ax.text(i,g+(.28 if g>=0 else -.28),f"{g:+.1f}",ha="center",va="bottom" if g>=0 else "top",fontsize=9)
    ax.set_ylim(min(0,min(gap))-1.6,max(0,max(gap))+1.6)
    ax.axhline(0,color=INK,lw=.85)
    ax.set_ylabel("F1 difference (points)",labelpad=9)
    versions(ax,x)
    finish(fig,"04-f1-gap","Each bar is 100 × (development F1 − validation F1). A gap alone cannot distinguish prompt fitting from differences between samples.")


def confidence_chart(hist):
    fig,axes=layout("Confidence in correct and incorrect labels",
                    f"Each group sums to 100% within its split. Scores pool all {len(hist)//42} passes over the same reviews.",columns=2)
    for ax,split in zip(axes,["development","validation"]):
        ax.set_title(split.title(),loc="left",fontweight="bold",pad=12)
        rows=[r for r in hist if r["split"]==split]
        x=np.arange(21)
        for name,offset,color in [("correct",-.2,TEAL),("incorrect",.2,WARM)]:
            counts=np.array([sum(int(r[name]) for r in rows if int(r["confidence"])==c) for c in x])
            ax.bar(x+offset,counts/counts.sum(),width=.39,color=color,label=name.title())
        ax.set(xlim=(-.65,20.7),ylim=(0,1),xticks=x[::2])
        ax.set_xlabel("Reported confidence (0–20)",labelpad=8)
        ax.yaxis.set_major_formatter(PercentFormatter(1,decimals=0))
    axes[0].set_ylabel("Share within outcome",labelpad=9)
    fig.legend(*axes[0].get_legend_handles_labels(),loc="upper right",bbox_to_anchor=(.975,.94),frameon=False,ncol=2)
    finish(fig,"05-confidence","Confidence measures the model’s stated certainty in its label. The same review contributes once per version.")


def matrices(dev,val,peak):
    fig,axes=plt.subplots(2,2,figsize=(9.2,7.7))
    fig.subplots_adjust(left=.16,right=.955,top=.785,bottom=.135,wspace=.35,hspace=.55)
    fig.text(.072,.915,"Baseline and selected prompt",fontsize=20,weight="bold")
    fig.text(.074,.865,"Counts per 100 reviews   /   Rows show human labels and columns show predictions",color=MUTED)
    for i,(name,rows) in enumerate([("Development",dev),("Validation",val)]):
        for j,(label,num) in enumerate([("Baseline",1),("Selected",peak)]):
            ax=axes[i,j]
            row=rows[num-1]
            ax.set_title(f"{name}   ·   {label} V{num}",loc="left",fontsize=11,weight="bold",pad=11)
            for a,key in enumerate(["tn","fp","fn","tp"]):
                y,x=divmod(a,2)
                ax.add_patch(plt.Rectangle((x-.5,y-.5),1,1,facecolor="#E3F1EF" if x==y else "#FBEDE6",ec="white",lw=2))
                ax.text(x,y-.08,str(int(row[key])),ha="center",va="center",fontsize=21,weight="bold",color=TEAL if x==y else WARM)
                ax.text(x,y+.22,key.upper(),ha="center",va="center",fontsize=9,color=MUTED)
            ax.set(xlim=(-.5,1.5),ylim=(1.5,-.5),xticks=[0,1],yticks=[0,1],
                   xticklabels=["Not useful","Useful"],yticklabels=["Not useful","Useful"])
            if i==1:
                ax.set_xlabel("Model prediction",labelpad=7)
            if j==0:
                ax.set_ylabel("Human label",labelpad=8)
    fig.text(.074,.035,"Teal cells show agreement. Orange cells show false positives (FP) and false negatives (FN).",color=MUTED,fontsize=9.5)
    fig.savefig(DEST/"06-matrices.png",dpi=300)
    fig.savefig(DEST/"06-matrices.svg",metadata={"Date":None})
    plt.close(fig)


def render(scores,hist,peak):
    dev,val=([r for r in scores if r["split"]==split] for split in ("development","validation"))
    curves(dev,val,peak)
    confidence_chart(hist)
    matrices(dev,val,peak)


if __name__=="__main__":
    with (HERE/"scores.csv").open() as stream:
        scores=[{k:float(v) if k in ("useful_f1","precision","recall","fp","fn","lower_95","upper_95") and v else v
                 for k,v in r.items()} for r in csv.DictReader(stream)]
    with (HERE/"confidence.csv").open() as stream:
        hist=list(csv.DictReader(stream))
    render(scores,hist,json.loads((HERE/"selection.json").read_bytes())["best_validation"])
