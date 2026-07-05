"""
步骤4: 套利策略构建与回测
步骤5: 绩效评价（统计指标 + 基差走势图）

策略逻辑：
- 基差 > Mean+2×Std → 正向套利（卖期货、买ETF），基差回归至均值时平仓
- 基差 < Mean-2×Std → 反向套利（买期货、卖ETF），基差回归至均值时平仓

基差 = 期货收盘价(点) - 指数收盘价(点)
"""

import pandas as pd
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
import matplotlib.dates as mdates
import matplotlib.font_manager as fm
import sys

# ========== 设置中文字体 ==========
plt.rcParams['font.sans-serif'] = ['SimHei', 'WenQuanYi Micro Hei', 'Noto Sans CJK SC',
                                    'Noto Sans SC', 'DejaVu Sans']
plt.rcParams['axes.unicode_minus'] = False

# ========== 读取数据 ==========
df = pd.read_csv('data/basis.csv')
df['日期'] = pd.to_datetime(df['日期'])
df.sort_values('日期', inplace=True)
df.reset_index(drop=True, inplace=True)

# ========== 计算阈值 ==========
mean_basis = df['基差'].mean()
std_basis = df['基差'].std()
upper_threshold = mean_basis + 2 * std_basis
lower_threshold = mean_basis - 2 * std_basis

print(f'基差均值: {mean_basis:.4f}')
print(f'上阈值 (Mean+2σ): {upper_threshold:.4f}')
print(f'下阈值 (Mean-2σ): {lower_threshold:.4f}')
print()

# ========== 交易成本设定 ==========
# 名义本金按指数点数 × 每点价值（沪深300每点300元）
# 期货一手 = 指数×300
# ETF交易按名义金额的比例计算
# 简化：按每笔交易(开+平)总成本的0.2%估算名义本金的成本
TRADE_COST_RATE = 0.002  # 0.2%

# ========== 回测引擎 ==========
trades = []
position = None  # 'long' or 'short'
entry_basis = None
entry_idx = None
entry_date = None
entry_index = None

for i in range(len(df)):
    basis = df.loc[i, '基差']
    date = df.loc[i, '日期']
    index_price = df.loc[i, '指数收盘价']  # 用于计算名义本金

    if position is None:
        # ===== 开仓信号 =====
        if basis > upper_threshold:
            position = 'short'   # 正向套利: 卖期货买ETF → 做空基差
            entry_basis = basis
            entry_idx = i
            entry_date = date
            entry_index = index_price
            print(f'[正向套利] 开仓 @ {date.date()}  基差={basis:.4f}  (>{upper_threshold:.4f})')
        elif basis < lower_threshold:
            position = 'long'    # 反向套利: 买期货卖ETF → 做多基差
            entry_basis = basis
            entry_idx = i
            entry_date = date
            entry_index = index_price
            print(f'[反向套利] 开仓 @ {date.date()}  基差={basis:.4f}  (<{lower_threshold:.4f})')

    elif position == 'short':
        # 正向套利平仓：基差回归到均值附近
        if basis <= mean_basis:
            gross_profit = entry_basis - basis  # 做空基差，基差下跌则盈利
            # 交易成本基于名义本金计算：成本(点) = 指数价格 × 成本率
            cost = (entry_index + index_price) * TRADE_COST_RATE / 2
            net_profit = gross_profit - cost
            trades.append({
                '开仓日期': entry_date,
                '平仓日期': date,
                '方向': '正向套利(空基差)',
                '开仓基差': entry_basis,
                '平仓基差': basis,
                '毛利': gross_profit,
                '交易成本': cost,
                '净利': net_profit
            })
            print(f'[正向套利] 平仓 @ {date.date()}  基差={basis:.4f}  '
                  f'毛利={gross_profit:.4f}  净利={net_profit:.4f}')
            position = None
            entry_basis = None

    elif position == 'long':
        # 反向套利平仓：基差回归到均值附近
        if basis >= mean_basis:
            gross_profit = basis - entry_basis  # 做多基差，基差上涨则盈利
            cost = (entry_index + index_price) * TRADE_COST_RATE / 2
            net_profit = gross_profit - cost
            trades.append({
                '开仓日期': entry_date,
                '平仓日期': date,
                '方向': '反向套利(多基差)',
                '开仓基差': entry_basis,
                '平仓基差': basis,
                '毛利': gross_profit,
                '交易成本': cost,
                '净利': net_profit
            })
            print(f'[反向套利] 平仓 @ {date.date()}  基差={basis:.4f}  '
                  f'毛利={gross_profit:.4f}  净利={net_profit:.4f}')
            position = None
            entry_basis = None

# 处理样本期末仍未平仓的头寸
if position is not None:
    last_basis = df.loc[len(df)-1, '基差']
    last_date = df.loc[len(df)-1, '日期']
    if position == 'short':
        gross_profit = entry_basis - last_basis
    else:
        gross_profit = last_basis - entry_basis
    last_index = df.loc[len(df)-1, '指数收盘价']
    cost = (entry_index + last_index) * TRADE_COST_RATE / 2
    net_profit = gross_profit - cost
    trades.append({
        '开仓日期': entry_date,
        '平仓日期': last_date,
        '方向': '正向套利(空基差)' if position == 'short' else '反向套利(多基差)',
        '开仓基差': entry_basis,
        '平仓基差': last_basis,
        '毛利': gross_profit,
        '交易成本': cost,
        '净利': net_profit
    })
    print(f'[期末平仓] @ {last_date.date()}  净利={net_profit:.4f}')

# ========== 绩效统计 ==========
print(f'\n{"="*60}')
print(f'                    绩效统计')
print(f'{"="*60}')

if trades:
    trades_df = pd.DataFrame(trades)
    trades_df.to_csv('data/trades.csv', index=False)

    total_trades = len(trades_df)
    win_trades = len(trades_df[trades_df['净利'] > 0])
    win_rate = win_trades / total_trades * 100
    total_gross = trades_df['毛利'].sum()
    total_cost = trades_df['交易成本'].sum()
    total_net = trades_df['净利'].sum()

    print(f'交易次数:          {total_trades}')
    print(f'盈利次数:          {win_trades}')
    print(f'胜率:              {win_rate:.1f}%')
    print(f'总毛利:            {total_gross:.4f}')
    print(f'总交易成本:        {total_cost:.4f}')
    print(f'总净收益:          {total_net:.4f}')
    print(f'平均每笔净利:      {total_net/total_trades:.4f}')
    print()

    # 分方向统计
    for direction in ['正向套利(空基差)', '反向套利(多基差)']:
        sub = trades_df[trades_df['方向'] == direction]
        if len(sub) > 0:
            print(f'--- {direction} ---')
            print(f'  交易次数: {len(sub)}')
            print(f'  盈利次数: {len(sub[sub["净利"] > 0])}')
            print(f'  总净收益: {sub["净利"].sum():.4f}')
            print()

    print(f'交易明细已保存至 data/trades.csv')
else:
    print('样本期内未触发任何交易')

# ========== 绘图 ==========
fig, ax = plt.subplots(figsize=(16, 8))
fig.patch.set_facecolor('#f8f9fa')

dates = df['日期']
basis = df['基差']

# 主曲线
ax.plot(dates, basis, color='#2c3e50', linewidth=1.5, label='基差 (期货 - 指数)', zorder=3)

# 零线（参考）
ax.axhline(y=0, color='gray', linestyle='-', linewidth=0.5, alpha=0.3)

# 均值线
ax.axhline(y=mean_basis, color='#27ae60', linestyle='--', linewidth=1.2,
           label=f'均值 (Mean) = {mean_basis:.2f}', alpha=0.8)

# 阈值线
ax.axhline(y=upper_threshold, color='#e74c3c', linestyle='--', linewidth=1.2,
           label=f'上阈值 (Mean+2σ) = {upper_threshold:.2f}', alpha=0.8)
ax.axhline(y=lower_threshold, color='#3498db', linestyle='--', linewidth=1.2,
           label=f'下阈值 (Mean-2σ) = {lower_threshold:.2f}', alpha=0.8)

# 阈值区间填充
ax.fill_between(dates, lower_threshold, upper_threshold,
                color='#2ecc71', alpha=0.06, label='正常波动区间')

# 标记交易点位
if trades:
    for t in trades:
        open_date = t['开仓日期']
        close_date = t['平仓日期']
        open_basis = t['开仓基差']
        close_basis = t['平仓基差']

        if t['方向'] == '正向套利(空基差)':
            ax.scatter(open_date, open_basis, color='#e74c3c', s=100, marker='v',
                       zorder=5, edgecolors='white', linewidth=0.8)
            ax.scatter(close_date, close_basis, color='#27ae60', s=100, marker='o',
                       zorder=5, edgecolors='white', linewidth=0.8)
        else:
            ax.scatter(open_date, open_basis, color='#3498db', s=100, marker='^',
                       zorder=5, edgecolors='white', linewidth=0.8)
            ax.scatter(close_date, close_basis, color='#27ae60', s=100, marker='o',
                       zorder=5, edgecolors='white', linewidth=0.8)

        # 连接开平仓线
        ax.plot([open_date, close_date], [open_basis, close_basis],
                color='gray', linewidth=0.8, linestyle=':', alpha=0.6, zorder=2)

# 图例
legend_elements = [
    plt.Line2D([0], [0], color='#2c3e50', lw=1.5, label='基差 (期货-指数)'),
    plt.Line2D([0], [0], color='#27ae60', ls='--', lw=1.2, label=f'均值 ({mean_basis:.1f})'),
    plt.Line2D([0], [0], color='#e74c3c', ls='--', lw=1.2, label=f'上阈值 ({upper_threshold:.1f})'),
    plt.Line2D([0], [0], color='#3498db', ls='--', lw=1.2, label=f'下阈值 ({lower_threshold:.1f})'),
    plt.Line2D([0], [0], marker='v', color='w', markerfacecolor='#e74c3c', markersize=8, label='正向套利开仓'),
    plt.Line2D([0], [0], marker='^', color='w', markerfacecolor='#3498db', markersize=8, label='反向套利开仓'),
    plt.Line2D([0], [0], marker='o', color='w', markerfacecolor='#27ae60', markersize=8, label='平仓'),
]

ax.legend(handles=legend_elements, loc='upper right', framealpha=0.9,
          edgecolor='#ddd', fontsize=10)

# 标题和标签
if trades:
    title = (f'沪深300股指期货基差走势及套利策略回测\n'
             f'样本期: {dates.iloc[0].strftime("%Y-%m-%d")} ~ {dates.iloc[-1].strftime("%Y-%m-%d")}  '
             f'|  交易次数: {len(trades)}  胜率: {win_rate:.1f}%  净收益: {total_net:.1f}点')
else:
    title = (f'沪深300股指期货基差走势\n'
             f'样本期: {dates.iloc[0].strftime("%Y-%m-%d")} ~ {dates.iloc[-1].strftime("%Y-%m-%d")}')
ax.set_title(title, fontsize=14, fontweight='bold', pad=15)
ax.set_ylabel('基差 (点)', fontsize=12)
ax.set_xlabel('日期', fontsize=12)

# X轴日期格式
ax.xaxis.set_major_locator(mdates.MonthLocator(interval=2))
ax.xaxis.set_major_formatter(mdates.DateFormatter('%Y-%m'))
plt.xticks(rotation=45)
ax.set_xlim(dates.iloc[0], dates.iloc[-1])

# 网格
ax.grid(True, alpha=0.3, linestyle=':')
ax.set_facecolor('#ffffff')

# 边框
for spine in ax.spines.values():
    spine.set_color('#dddddd')

plt.tight_layout()
plt.savefig('data/basis_backtest.png', dpi=150, bbox_inches='tight')
print(f'\n✅ 基差走势图已保存至 data/basis_backtest.png')
