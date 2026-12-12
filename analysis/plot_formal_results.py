"""Build report figures and reproducible bootstrap tables from the DeepSeek v0.3 run."""
import csv
from pathlib import Path
import random

import matplotlib
matplotlib.use('Agg')
from matplotlib import font_manager
import matplotlib.pyplot as plt
from matplotlib.ticker import MultipleLocator
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
INPUT = ROOT / 'data/formal/deepseek_flash_v0.3/验收数据.csv'
PALETTE = {'neutral':'#566478', 'positive':'#087B78', 'negative':'#B45034', 'contrast':'#344F89'}
CONDITIONS = ('N', 'PL', 'PH', 'ML', 'MH')
DRAW_COUNT = 10_000
SEED = 20261212


def load_data():
    with INPUT.open(encoding='utf-8-sig', newline='') as file:
        rows = list(csv.DictReader(file))
    if len(rows) != 750 or len({row['试次'] for row in rows}) != 750 or any(row['状态'] != '有效' for row in rows):
        raise ValueError('This analysis expects the 750 distinct and valid v0.3 trials.')
    roles = sorted({row['角色'] for row in rows})
    pairs = sorted({row['配对编号'] for row in rows if row['配对编号']})
    if (len(roles), len(pairs)) != (5, 10):
        raise ValueError('Unexpected number of personas or review pairs.')
    baseline = np.zeros((5, 30), dtype=int)
    comments = np.zeros((10, 5, 4, 3), dtype=int)
    for idx, role in enumerate(roles):
        scores = [int(row['意愿']) for row in rows if row['角色'] == role and row['条件'] == 'N']
        if len(scores) != 30:
            raise ValueError(f'Unexpected number of baseline observations: {role}')
        baseline[idx] = scores
        for pack_idx, pair in enumerate(pairs):
            for cond_idx, condition in enumerate(CONDITIONS[1:]):
                cell = {int(row['重复序号']):int(row['意愿']) for row in rows
                        if row['角色']==role and row['配对编号']==pair and row['条件']==condition}
                if sorted(cell) != [1, 2, 3]:
                    raise ValueError(f'Missing repeat: {role}, {pair}, {condition}')
                comments[pack_idx,idx,cond_idx] = [cell[repeat] for repeat in (1,2,3)]
    if np.any((comments<1)|(comments>7)) or np.any((baseline<1)|(baseline>7)):
        raise ValueError('Purchase intent beyond 1–7.')
    return baseline, comments


def estimates(values):
    n, pl, ph, ml, mh = values
    positive = (pl+ph)/2
    negative = (ml+mh)/2
    return {
        'N':n, 'PL':pl, 'PH':ph, 'ML':ml, 'MH':mh, 'POS':positive, 'NEG':negative,
        'POS_NEG':positive-negative, 'POS_N':positive-n, 'NEG_N':negative-n,
        'LOW_GAP':pl-ml, 'HIGH_GAP':ph-mh, 'POS_LIKES':ph-pl, 'NEG_LIKES':mh-ml,
        'INTERACTION':(ph-mh)-(pl-ml),
    }


def summarize(baseline, comments):
    packs = comments.mean(axis=(1,3))
    points = estimates([baseline.mean(), *packs.mean(axis=0)])
    pack_rng = random.Random(SEED)
    pack_draws = np.array([pack_rng.choices(range(len(packs)), k=len(packs)) for _ in range(DRAW_COUNT)])
    comment_means = packs[pack_draws].mean(axis=1)
    rng = np.random.default_rng(SEED)
    baseline_draws = rng.integers(0, 30, size=(DRAW_COUNT,5,30))
    baseline_means = baseline[np.arange(5)[None,:,None],baseline_draws].mean(axis=(1,2))
    simulated = estimates([baseline_means,*comment_means.T])
    return {key:(float(point), *np.quantile(simulated[key],[.025,.975],method='lower')) for key,point in points.items()}


def setup():
    regular = Path('C:/Windows/Fonts/msyh.ttc')
    if regular.is_file():
        font_manager.fontManager.addfont(regular)
        family = font_manager.FontProperties(fname=regular).get_name()
        bold = regular.with_name('msyhbd.ttc')
        if bold.is_file():
            font_manager.fontManager.addfont(bold)
    else:
        family='sans-serif'
    plt.rcParams.update({'font.family':family,'font.size':11,'pdf.fonttype':42,
        'axes.unicode_minus':False,'text.color':'#17293C','axes.labelcolor':'#284159',
        'xtick.color':'#466078','ytick.color':'#284159','axes.edgecolor':'#C3CDD8',
        'axes.spines.top':False,'axes.spines.right':False,'figure.facecolor':'white'})


def export(fig, stem):
    fig.savefig(ROOT / f'figures/{stem}.png', dpi=300, facecolor='white')
    fig.savefig(ROOT / f'figures/{stem}.pdf', facecolor='white')
    plt.close(fig)


def draw_interval(ax, stats, ypos, color, marker_size=62):
    point, low, high = stats
    ax.hlines(ypos,low,high,color=color,linewidth=2)
    ax.vlines([low,high],ypos-.07,ypos+.07,color=color,linewidth=1.2)
    ax.scatter(point,ypos,s=marker_size,color=color,edgecolor='white',linewidth=0.8,zorder=4)


def group_figure(stats):
    fig,ax=plt.subplots(figsize=(8.4,4.55))
    fig.subplots_adjust(top=.79,left=.20,right=.74,bottom=.22)
    fig.text(.07,.92,'五种条件下的购买意愿',fontsize=20,fontweight='bold')
    fig.text(.07,.855,'DeepSeek 模拟购物决策  ·  每组 150 次',fontsize=10.5,color='#52667B')
    yvalues = [4,3,2,1,0]
    labels = ['无评论','正评 · 低赞','正评 · 高赞','负评 · 低赞','负评 · 高赞']
    colors = ['neutral','positive','positive','negative','negative']
    for code,y,color in zip(CONDITIONS,yvalues,colors,strict=True):
        value,low,high=stats[code]
        draw_interval(ax,stats[code],y,PALETTE[color],marker_size=24)
        ax.text(1.045,y,f'{value:.2f}  [{low:.2f}, {high:.2f}]',transform=ax.get_yaxis_transform(),
                va='center',fontsize=10,color=PALETTE[color],fontweight='bold')
    ax.text(1.045,4.45,'均分与 95% 区间',transform=ax.get_yaxis_transform(),va='bottom',fontsize=9,color='#52667B')
    ax.set(xlim=(1,7),ylim=(-.55,4.55),yticks=yvalues,yticklabels=labels,xlabel='购买意愿（1–7 分）')
    ax.tick_params(axis='y',length=0,pad=10)
    ax.xaxis.set_major_locator(MultipleLocator(1))
    ax.grid(axis='x',color='#E3EBF2',linewidth=.8)
    ax.spines['left'].set_visible(False)
    fig.text(.07,.045,'误差线为自助法 95% 百分位区间。评论组以配对评论包为重抽样单位。',fontsize=9,color='#52667B')
    export(fig,'图1_五组购买意愿')


def interaction_figure(stats):
    fig,(lines,forest)=plt.subplots(1,2,figsize=(10.7,4.95),gridspec_kw={'width_ratios':[.90,1.30]})
    fig.subplots_adjust(top=.76,left=.09,right=.88,bottom=.24,wspace=.76)
    fig.text(.055,.92,'点赞是否放大正负评论的差距？',fontsize=19,fontweight='bold')
    fig.text(.055,.86,'评论倾向 × 点赞数    |    50 个完整的 Persona–评论包配对',fontsize=10.5,color='#52667B')
    lines.set_title('A  各条件的购买意愿均分',loc='left',fontsize=11.5,fontweight='bold',pad=12)
    for codes,color,label in [(('PL','PH'),'positive','正评'),(('ML','MH'),'negative','负评')]:
        vals=[stats[code][0] for code in codes]
        shade=PALETTE[color]
        lines.plot([0,1],vals,marker='o',color=shade,markersize=7,lw=2)
        for x,mean in enumerate(vals):
            lines.annotate(f'{mean:.2f}',(x,mean),xytext=(0,9),textcoords='offset points',ha='center',
                           fontsize=9,color=shade)
        lines.text(1.13,vals[1],label,va='center',color=shade,fontsize=10,fontweight='bold')
    lines.set(xlim=(-.2,1.42),ylim=(1,7),xticks=[0,1],xticklabels=['低赞','高赞'],ylabel='购买意愿（1–7 分）')
    lines.yaxis.set_major_locator(MultipleLocator(1))
    lines.grid(axis='y',color='#E3EBF2',linewidth=.8)
    lines.set_axisbelow(True)
    forest.set_title('B  高赞相对低赞的变化与交互',loc='left',fontsize=11.5,fontweight='bold',pad=12)
    codes=['POS_LIKES','NEG_LIKES','INTERACTION']
    colors=['positive','negative','contrast']
    forest.axvline(0,color='#8495A8',ls='--',linewidth=1,zorder=0)
    forest.axhspan(-.36,.36,color='#EDF3FB',zorder=-1)
    for y,code,color in zip([2,1,0],codes,colors,strict=True):
        value,low,high=stats[code]
        draw_interval(forest,stats[code],y,PALETTE[color])
        forest.text(1.04,y,f'{value:+.3f}',transform=forest.get_yaxis_transform(),
                    va='center',color=PALETTE[color],fontweight='bold',fontsize=10)
    ends=[bound for code in codes for bound in stats[code][1:]]
    side=max(.15,max(map(abs,ends))+.025)
    forest.set(xlim=(-side,side),ylim=(-.45,2.5),yticks=[2,1,0],yticklabels=['正评：高赞−低赞','负评：高赞−低赞','点赞交互'],
               xlabel='购买意愿变化（分）')
    forest.tick_params(axis='y',length=0,pad=7,labelsize=9.5)
    forest.xaxis.set_major_locator(MultipleLocator(.1))
    forest.spines['left'].set_visible(False)
    gap_note=f'低赞的正负差为 {stats["LOW_GAP"][0]:.3f} 分，高赞为 {stats["HIGH_GAP"][0]:.3f} 分。交互等于两者之差。'
    fig.text(.055,.085,gap_note,fontsize=9.5,color='#284159')
    fig.text(.055,.045,'面板 B 的误差线为按评论包重抽样的 95% 百分位区间。',fontsize=9,color='#52667B')
    export(fig,'图2_评论倾向与点赞交互')


def main():
    baseline,comments=load_data()
    stats=summarize(baseline,comments)
    assert abs(stats['INTERACTION'][0]-2/75)<1e-12
    with (ROOT/'analysis/正式实验统计估计.csv').open('w',encoding='utf-8-sig',newline='') as file:
        writer=csv.writer(file)
        writer.writerow(['指标','估计值','95%下界','95%上界'])
        for name,values in stats.items():
            writer.writerow([name,*(round(float(value),6) for value in values)])
            print(name,*(f'{value:.3f}' for value in values))
    setup()
    group_figure(stats)
    interaction_figure(stats)


if __name__=='__main__':
    main()

