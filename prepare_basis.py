"""
步骤1: 数据整理与对齐
步骤2: 核心指标计算（基差）

读取 ETF、沪深300指数 和 期货 CSV，按日期合并收盘价，计算基差，输出 basis.csv

注意：
- ETF价格单位: 元/份（约4.8）
- 期货价格单位: 点（约4800）
- 指数价格单位: 点（约4800）
- 基差 = 期货收盘价(点) - 指数收盘价(点)  （同单位相减）
- ETF保留供参考，但不用于基差计算
"""

import pandas as pd

# ========== 1. 读取数据 ==========
etf = pd.read_csv('data/510300ETF历史数据.csv')
idx = pd.read_csv('data/沪深300指数历史数据.csv')
fut = pd.read_csv('data/沪深300期货历史数据.csv')

# ========== 2. 提取关键字段 ==========

# ETF: 日期 + 收市（保留供参考）
etf_clean = etf[['日期', '收市']].copy()
etf_clean.rename(columns={'收市': 'ETF收盘价(元/份)'}, inplace=True)

# 指数: 日期 + 收市（含千分位逗号，需清洗）
idx_clean = idx[['日期', '收市']].copy()
idx_clean['指数收盘价'] = (
    idx_clean['收市']
    .str.replace(',', '', regex=False)
    .astype(float)
)
idx_clean.drop(columns=['收市'], inplace=True)

# 期货: 日期 + 收盘（含千分位逗号，需要清洗）
fut_clean = fut[['日期', '收盘']].copy()
fut_clean['期货收盘价'] = (
    fut_clean['收盘']
    .str.replace(',', '', regex=False)
    .astype(float)
)
fut_clean.drop(columns=['收盘'], inplace=True)

# ========== 3. 日期对齐合并 ==========
# 先合并期货和指数（同单位，用于计算基差）
merged = pd.merge(idx_clean, fut_clean, on='日期', how='inner')
# 再加入ETF供参考
merged = pd.merge(merged, etf_clean, on='日期', how='left')

merged['日期'] = pd.to_datetime(merged['日期'])
merged.sort_values('日期', inplace=True)
merged.reset_index(drop=True, inplace=True)

print(f'ETF 记录数: {len(etf)}')
print(f'指数 记录数: {len(idx)}')
print(f'期货 记录数: {len(fut)}')
print(f'对齐后交易日数: {len(merged)}')
print(f'日期范围: {merged["日期"].iloc[0].date()} ~ {merged["日期"].iloc[-1].date()}')
print()

# ========== 4. 计算基差 ==========
# 基差 = 期货收盘价(点) - 指数收盘价(点)  — 同单位，有意义！
merged['基差'] = merged['期货收盘价'] - merged['指数收盘价']

# ========== 5. 基本统计 ==========
print('=== 价格统计（同单位：点）===')
print(f'指数收盘价: 均值={merged["指数收盘价"].mean():.4f}, '
      f'最大={merged["指数收盘价"].max():.4f}, '
      f'最小={merged["指数收盘价"].min():.4f}')
print(f'期货收盘价: 均值={merged["期货收盘价"].mean():.2f}, '
      f'最大={merged["期货收盘价"].max():.2f}, '
      f'最小={merged["期货收盘价"].min():.2f}')
print()

print('=== 基差统计（期货-指数，单位：点）===')
mean_basis = merged['基差'].mean()
std_basis = merged['基差'].std()
print(f'基差均值(Mean): {mean_basis:.4f}')
print(f'基差标准差(Std): {std_basis:.4f}')
print(f'基差最大: {merged["基差"].max():.4f}')
print(f'基差最小: {merged["基差"].min():.4f}')
print(f'基差中位数: {merged["基差"].median():.4f}')
print(f'\n阈值参考:')
print(f'  Mean + 2×Std = {mean_basis + 2*std_basis:.4f}')
print(f'  Mean - 2×Std = {mean_basis - 2*std_basis:.4f}')
print()

print('=== ETF参考信息（元/份）===')
print(f'ETF收盘价: 均值={merged["ETF收盘价(元/份)"].mean():.4f}, '
      f'最大={merged["ETF收盘价(元/份)"].max():.4f}, '
      f'最小={merged["ETF收盘价(元/份)"].min():.4f}')
print()

# ========== 6. 输出 ==========
merged['日期'] = merged['日期'].dt.strftime('%Y-%m-%d')
merged.to_csv('data/basis.csv', index=False)
print('✅ 已保存 data/basis.csv')
print(f'列: {list(merged.columns)}')
print(merged.head())
