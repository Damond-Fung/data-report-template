#!/usr/bin/env python3
"""
数据分析与图表生成脚本
功能：销售分析、用户行为分析、运营数据分析，生成图表和JSON结果
用法：python data_analyzer.py <csv> --type <sales|user> -d <date_col> -v <value_col> ...
"""

import argparse
import json
import logging
from pathlib import Path
import pandas as pd
import numpy as np

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s | %(levelname)s | %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S'
)
logger = logging.getLogger(__name__)

# ============================================================
# 配色方案（唯一来源，供 SKILL.md 和 ui-design-spec.md 引用）
# ============================================================
CHART_COLORS = [
    '#2563EB',  # 专业蓝 (主色)
    '#7C3AED',  # 沉稳紫
    '#059669',  # 翡翠绿 (成功)
    '#D97706',  # 琥珀黄 (警告)
    '#DC2626',  # 警示红 (危险)
    '#6B7280',  # 石灰灰 (中性)
    '#0891B2',  # 青色
    '#4F46E5',  # 靛蓝
]
UP_COLOR = '#059669'    # 上升/达标
DOWN_COLOR = '#DC2626'  # 下降/未达标


# ============================================================
# Matplotlib 全局配置
# ============================================================
def setup_matplotlib():
    """配置 matplotlib 全局样式"""
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt

    plt.rcParams.update({
        'font.family': 'sans-serif',
        'font.sans-serif': ['Arial', 'SimHei', 'DejaVu Sans'],
        'font.size': 10,
        'axes.titlesize': 13,
        'axes.titleweight': 'medium',
        'axes.labelsize': 9,
        'axes.grid': True,
        'grid.alpha': 0.3,
        'grid.linestyle': '--',
        'figure.facecolor': 'white',
        'axes.facecolor': 'white',
        'axes.edgecolor': '#E5E7EB',
        'axes.spines.top': False,
        'axes.spines.right': False,
        'savefig.dpi': 150,
        'savefig.bbox': 'tight',
    })
    return plt


# ============================================================
# 通用分析函数
# ============================================================

def compute_kpi(df: pd.DataFrame, metrics: dict) -> dict:
    """计算 KPI 指标"""
    result = {}
    for col, agg in metrics.items():
        if col in df.columns:
            result[col] = getattr(df[col], agg)() if hasattr(df[col], agg) else None
    return result


def compute_period_change(df: pd.DataFrame, date_col: str, value_col: str,
                         period: str = 'ME') -> pd.DataFrame:
    """计算环比变化"""
    df = df.copy()
    df[date_col] = pd.to_datetime(df[date_col])
    df = df.set_index(date_col)
    grouped = df[value_col].resample(period).sum()
    comparison = pd.DataFrame({
        'current': grouped,
        'previous': grouped.shift(1)
    })
    comparison['change'] = comparison['current'] - comparison['previous']
    comparison['change_pct'] = (
        (comparison['change'] / comparison['previous'].replace(0, np.nan)) * 100
    ).round(2)
    return comparison.dropna()


def compute_yoy(df: pd.DataFrame, date_col: str, value_col: str,
               period: str = 'ME') -> pd.DataFrame:
    """计算同比变化"""
    df = df.copy()
    df[date_col] = pd.to_datetime(df[date_col])
    df = df.set_index(date_col)
    grouped = df[value_col].resample(period).sum()
    comparison = pd.DataFrame({
        'current': grouped,
        'last_year': grouped.shift(12) if period == 'ME' else grouped.shift(4)
    })
    comparison['yoy_change'] = comparison['current'] - comparison['last_year']
    comparison['yoy_pct'] = (
        (comparison['yoy_change'] / comparison['last_year'].replace(0, np.nan)) * 100
    ).round(2)
    return comparison.dropna()


# ============================================================
# 图表生成函数
# ============================================================

def plot_line(data: pd.Series, title: str, xlabel: str, ylabel: str,
              path: str, color: str = '#2563EB', fill: bool = True):
    """折线趋势图"""
    plt = setup_matplotlib()
    fig, ax = plt.subplots(figsize=(10, 5))

    ax.plot(data.index, data.values, color=color, linewidth=2.5, marker='o', markersize=5)
    if fill:
        ax.fill_between(data.index, data.values, alpha=0.1, color=color)

    ax.set_title(title, fontsize=13, fontweight='medium', pad=15)
    ax.set_xlabel(xlabel)
    ax.set_ylabel(ylabel)
    ax.yaxis.set_major_formatter(plt.FuncFormatter(lambda x, p: format(int(x), ',')))

    # 数据标签
    if len(data) <= 12:
        for x, y in zip(data.index, data.values):
            ax.annotate(f'{y:,.0f}', (x, y), textcoords="offset points",
                       xytext=(0, 10), ha='center', fontsize=8, color='#374151')

    plt.savefig(path)
    plt.close()
    logger.info(f"📈 已生成: {path}")


def plot_bar(data: pd.Series, title: str, xlabel: str, ylabel: str,
             path: str, horizontal: bool = False, color: str = None):
    """柱状对比图"""
    plt = setup_matplotlib()
    fig, ax = plt.subplots(figsize=(10, 5))

    colors = [CHART_COLORS[i % len(CHART_COLORS)] for i in range(len(data))] if color is None else color

    if horizontal:
        bars = ax.barh(data.index, data.values, color=colors, height=0.6, edgecolor='white')
        ax.set_xlabel(ylabel)
        ax.set_ylabel(xlabel)
        for bar, val in zip(bars, data.values):
            ax.text(bar.get_width() + max(data.values) * 0.01,
                   bar.get_y() + bar.get_height() / 2,
                   f'{val:,.0f}', va='center', fontsize=9)
    else:
        bars = ax.bar(range(len(data)), data.values, color=colors, width=0.6, edgecolor='white')
        ax.set_xticks(range(len(data)))
        ax.set_xticklabels(data.index, rotation=30, ha='right')
        ax.set_xlabel(xlabel)
        ax.set_ylabel(ylabel)
        for bar, val in zip(bars, data.values):
            ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + max(data.values) * 0.01,
                   f'{val:,.0f}', ha='center', fontsize=9)

    ax.set_title(title, fontsize=13, fontweight='medium', pad=15)
    plt.savefig(path)
    plt.close()
    logger.info(f"📊 已生成: {path}")


def plot_pie(data: pd.Series, title: str, path: str, max_slices: int = 6):
    """饼图/环形图"""
    plt = setup_matplotlib()
    fig, ax = plt.subplots(figsize=(8, 8))

    # 超过6个分类时合并为"其他"
    if len(data) > max_slices:
        top = data.nlargest(max_slices - 1)
        other = pd.Series({'其他': data.sum() - top.sum()})
        data = pd.concat([top, other])

    colors = CHART_COLORS[:len(data)]
    wedges, texts, autotexts = ax.pie(
        data.values, labels=data.index, autopct='%1.1f%%',
        colors=colors, startangle=90, pctdistance=0.75,
        wedgeprops=dict(width=0.45, edgecolor='white', linewidth=2)
    )

    # 中心文字
    ax.text(0, 0, f'总计\n{data.sum():,.0f}', ha='center', va='center',
           fontsize=14, fontweight='bold', color='#1F2937')

    ax.set_title(title, fontsize=13, fontweight='medium', pad=20)
    plt.savefig(path)
    plt.close()
    logger.info(f"🥧 已生成: {path}")


def plot_funnel(stages: list, values: list, title: str, path: str):
    """漏斗图"""
    plt = setup_matplotlib()
    fig, ax = plt.subplots(figsize=(10, 6))

    max_val = max(values) if max(values) > 0 else 1
    colors_funnel = ['#2563EB', '#3B82F6', '#60A5FA', '#93C5FD', '#BFDBFE']

    for i, (stage, val) in enumerate(zip(stages, values)):
        width = val / max_val
        left = (1 - width) / 2
        color = colors_funnel[i % len(colors_funnel)]

        ax.barh(len(stages) - 1 - i, width, left=left, height=0.7,
               color=color, edgecolor='white', linewidth=2)

        ax.text(0.5, len(stages) - 1 - i, f'{stage}\n{val:,.0f}',
               ha='center', va='center', fontsize=10, fontweight='bold', color='white')

        # 转化率标签
        if i > 0:
            rate = values[i] / values[i - 1] * 100
            ax.text(1.02, len(stages) - 1 - i + 0.35,
                   f'{rate:.1f}%', ha='left', va='center', fontsize=9, color='#6B7280')

    ax.set_xlim(0, 1.15)
    ax.axis('off')
    ax.set_title(title, fontsize=13, fontweight='medium', pad=15)
    plt.savefig(path)
    plt.close()
    logger.info(f"🔽 已生成: {path}")


# ============================================================
# 报告类型分析器
# ============================================================

def analyze_sales(df: pd.DataFrame, date_col: str, amount_col: str,
                  category_col: str = None, region_col: str = None,
                  channel_col: str = None, user_col: str = None,
                  output_dir: str = './charts') -> dict:
    """
    销售数据分析
    
    分析维度：趋势、品类、区域、渠道、客户
    """
    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)
    results = {'sections': []}

    df = df.copy()
    df[date_col] = pd.to_datetime(df[date_col])

    # KPI 计算
    results['kpi'] = {
        '总销售额': f"¥{df[amount_col].sum():,.0f}",
        '总订单数': f"{len(df):,}",
        '客单价': f"¥{df[amount_col].mean():,.0f}",
    }

    # 1. 销售趋势
    monthly = df.groupby(pd.Grouper(key=date_col, freq='ME'))[amount_col].sum()
    plot_line(monthly, '月度销售趋势', '月份', '销售额', str(output / 'trend.png'))
    results['sections'].append({
        'title': '销售趋势分析',
        'description': f'分析周期内总销售额 ¥{df[amount_col].sum():,.0f}，月均销售额 ¥{monthly.mean():,.0f}',
        'chart_path': str(output / 'trend.png'),
        'chart_caption': '月度销售趋势'
    })

    # 2. 品类分析
    if category_col and category_col in df.columns:
        cat_sales = df.groupby(category_col)[amount_col].sum().nlargest(10)
        plot_bar(cat_sales, '品类销售 TOP10', '品类', '销售额',
                str(output / 'category.png'), horizontal=True)
        plot_pie(cat_sales.head(6), '品类销售占比', str(output / 'category_pie.png'))
        results['sections'].append({
            'title': '品类分析',
            'description': f'热销品类：{cat_sales.index[0]}，销售额 ¥{cat_sales.iloc[0]:,.0f}',
            'chart_path': str(output / 'category.png'),
            'chart_caption': '品类销售排名'
        })

    # 3. 区域分析
    if region_col and region_col in df.columns:
        reg_sales = df.groupby(region_col)[amount_col].sum().nlargest(10)
        plot_bar(reg_sales, '区域销售排名', '区域', '销售额',
                str(output / 'region.png'), horizontal=True)
        results['sections'].append({
            'title': '区域分析',
            'description': f'销售最高区域：{reg_sales.index[0]}',
            'chart_path': str(output / 'region.png'),
            'chart_caption': '区域销售排名'
        })

    # 4. 渠道分析
    if channel_col and channel_col in df.columns:
        ch_sales = df.groupby(channel_col)[amount_col].sum()
        plot_pie(ch_sales, '渠道销售占比', str(output / 'channel_pie.png'))
        results['sections'].append({
            'title': '渠道分析',
            'description': f'主要销售渠道：{ch_sales.idxmax()}',
            'chart_path': str(output / 'channel_pie.png'),
            'chart_caption': '渠道销售占比'
        })

    # 5. 客户分析
    if user_col and user_col in df.columns:
        user_orders = df.groupby(user_col).size()
        new_customers = (user_orders == 1).sum()
        returning_customers = (user_orders > 1).sum()
        customer_dist = pd.Series({
            '新客户': new_customers,
            '回头客': returning_customers
        })
        plot_pie(customer_dist, '新老客户分布', str(output / 'customer_pie.png'))
        results['sections'].append({
            'title': '客户分析',
            'description': f'新客户 {new_customers} 人，回头客 {returning_customers} 人',
            'chart_path': str(output / 'customer_pie.png'),
            'chart_caption': '新老客户分布'
        })

    # 6. 环比
    mom = compute_period_change(df, date_col, amount_col)
    results['mom'] = mom.tail(6).reset_index().assign(
        **{date_col: lambda x: x[date_col].astype(str)}
    ).to_dict('records')

    results['charts'] = [str(f) for f in output.glob('*.png')]
    return results


def analyze_user(df: pd.DataFrame, date_col: str, user_col: str,
                 event_col: str = None, output_dir: str = './charts') -> dict:
    """
    用户行为分析
    
    分析维度：活跃度、留存、漏斗、时段
    """
    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)
    results = {'sections': []}

    df[date_col] = pd.to_datetime(df[date_col])

    results['kpi'] = {
        '总用户数': f"{df[user_col].nunique():,}",
        '总记录数': f"{len(df):,}",
        '时间范围': f"{df[date_col].min().date()} ~ {df[date_col].max().date()}",
    }

    # 1. DAU 趋势
    daily = df.groupby(df[date_col].dt.date)[user_col].nunique()
    plot_line(daily, '日活跃用户 (DAU) 趋势', '日期', 'DAU', str(output / 'dau.png'))
    results['sections'].append({
        'title': '用户活跃度',
        'description': f'日均活跃用户 {daily.mean():.0f} 人',
        'chart_path': str(output / 'dau.png'),
        'chart_caption': 'DAU 趋势'
    })

    # 2. 活跃时段
    hourly = df.groupby(df[date_col].dt.hour)[user_col].nunique()
    plot_bar(hourly, '用户活跃时段分布', '时段', '活跃用户数', str(output / 'hourly.png'))
    results['sections'].append({
        'title': '活跃时段',
        'description': f'活跃高峰：{hourly.idxmax()}:00',
        'chart_path': str(output / 'hourly.png'),
        'chart_caption': '活跃时段分布'
    })

    # 3. 转化漏斗
    if event_col and event_col in df.columns:
        funnel_stages = ['访问', '浏览', '加购', '下单', '支付']
        funnel_values = []
        for stage in funnel_stages:
            count = df[df[event_col].str.contains(stage, na=False)][user_col].nunique()
            funnel_values.append(count if count > 0 else max(funnel_values) * 0.7 if funnel_values else 100)

        if max(funnel_values) > 0:
            plot_funnel(funnel_stages, funnel_values, '用户转化漏斗', str(output / 'funnel.png'))
            results['sections'].append({
                'title': '转化漏斗',
                'description': f'整体转化率 {funnel_values[-1]/funnel_values[0]*100:.1f}%',
                'chart_path': str(output / 'funnel.png'),
                'chart_caption': '转化漏斗'
            })

    results['charts'] = [str(f) for f in output.glob('*.png')]
    return results


# ============================================================
# CLI 入口
# ============================================================

def main():
    parser = argparse.ArgumentParser(description='数据分析与图表生成工具')
    parser.add_argument('input', help='输入数据文件 (CSV)')
    parser.add_argument('--type', '-t', required=True, choices=['sales', 'user'],
                       help='分析类型')
    parser.add_argument('--date-col', '-d', default='date', help='日期列名')
    parser.add_argument('--value-col', '-v', default='amount', help='数值列名')
    parser.add_argument('--category-col', '-c', help='分类列名')
    parser.add_argument('--region-col', '-r', help='区域列名')
    parser.add_argument('--channel-col', help='渠道列名')
    parser.add_argument('--user-col', '-u', default='user_id', help='用户ID列名')
    parser.add_argument('--event-col', help='事件列名（用于漏斗分析）')
    parser.add_argument('--output-dir', '-o', default='./charts', help='图表输出目录')
    parser.add_argument('--output-json', help='分析结果 JSON 输出路径')
    args = parser.parse_args()

    df = pd.read_csv(args.input)
    logger.info(f"📊 加载数据: {df.shape}")

    if args.type == 'sales':
        results = analyze_sales(
            df, args.date_col, args.value_col,
            args.category_col, args.region_col,
            args.channel_col, args.user_col,
            args.output_dir
        )
    else:
        results = analyze_user(
            df, args.date_col, args.user_col,
            args.event_col, args.output_dir
        )

    if args.output_json:
        with open(args.output_json, 'w', encoding='utf-8') as f:
            json.dump(results, f, ensure_ascii=False, indent=2, default=str)
        logger.info(f"📋 分析结果已保存: {args.output_json}")

    print(json.dumps(results, ensure_ascii=False, indent=2, default=str))


if __name__ == '__main__':
    main()
