#!/usr/bin/env python3
"""
数据加载与清洗脚本
功能：支持多种文件格式加载、数据质量检查、标准化清洗流程
用法：python data_loader.py <file> [--output <path>] [--report-type <type>]
"""

import argparse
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


def load_file(filepath: str) -> pd.DataFrame:
    """
    根据文件扩展名自动选择加载方式
    
    支持格式：.csv, .xlsx, .xls, .json, .parquet
    """
    path = Path(filepath)
    if not path.exists():
        raise FileNotFoundError(f"文件不存在: {filepath}")

    ext = path.suffix.lower()
    loaders = {
        '.csv': lambda: pd.read_csv(filepath, encoding='utf-8-sig'),
        '.xlsx': lambda: pd.read_excel(filepath, engine='openpyxl'),
        '.xls': lambda: pd.read_excel(filepath, engine='xlrd'),
        '.json': lambda: pd.read_json(filepath),
        '.parquet': lambda: pd.read_parquet(filepath),
    }

    if ext not in loaders:
        raise ValueError(f"不支持的格式: {ext}，支持: {list(loaders.keys())}")

    df = loaders[ext]()
    logger.info(f"✅ 加载成功: {filepath} | 形状: {df.shape} | 列数: {len(df.columns)}")
    return df


def quality_report(df: pd.DataFrame) -> dict:
    """
    生成数据质量报告
    
    返回：shape, duplicates, completeness, rating
    """
    total_cells = df.shape[0] * df.shape[1]
    missing_cells = df.isnull().sum().sum()
    completeness = round((1 - missing_cells / total_cells) * 100, 1)

    return {
        'shape': df.shape,
        'duplicates': int(df.duplicated().sum()),
        'completeness': completeness,
        'rating': '优秀' if completeness > 99 else '良好' if completeness > 95 else '需关注'
    }


def clean_column_names(df: pd.DataFrame) -> pd.DataFrame:
    """标准化列名：小写、下划线、去除特殊字符"""
    df.columns = [
        c.strip()
         .lower()
         .replace(' ', '_')
         .replace('-', '_')
         .replace('/', '_')
         .replace('\\', '_')
        for c in df.columns
    ]
    df.columns = [c.replace('__', '_').strip('_') for c in df.columns]
    logger.info(f"✅ 列名标准化: {list(df.columns)}")
    return df


def clean_pipeline(df: pd.DataFrame, dtype_map: dict = None) -> pd.DataFrame:
    """
    完整清洗流水线
    
    步骤：列名标准化 → 类型转换 → 去重 → 缺失值处理
    """
    # Step 1: 列名标准化
    df = clean_column_names(df)

    # Step 2: 类型转换
    if dtype_map:
        for col, dtype in dtype_map.items():
            if col in df.columns:
                try:
                    df[col] = df[col].astype(dtype)
                    logger.info(f"🔄 {col} → {dtype}")
                except Exception as e:
                    logger.warning(f"⚠️ {col} 类型转换失败: {e}")

    # Step 3: 自动检测日期列
    for col in df.columns:
        if df[col].dtype == 'object':
            try:
                df[col] = pd.to_datetime(df[col])
                logger.info(f"📅 日期列: {col}")
            except Exception:
                pass

    # Step 4: 去重
    dup_count = df.duplicated().sum()
    if dup_count > 0:
        df = df.drop_duplicates(keep='last')
        logger.info(f"🗑️ 去重: {dup_count} 行")

    # Step 5: 缺失值处理
    df = handle_missing(df)

    logger.info(f"✅ 清洗完成: {df.shape}")
    return df


def handle_missing(df: pd.DataFrame) -> pd.DataFrame:
    """
    缺失值处理策略：
    - 缺失率 > 50%：删除列
    - 缺失率 5%-50%：填充（数值→中位数，分类→众数）
    - 缺失率 < 5%：不处理或删除行
    """
    for col in df.columns:
        missing_pct = df[col].isnull().sum() / len(df) * 100

        if missing_pct == 0:
            continue

        if missing_pct > 50:
            df = df.drop(columns=[col])
            logger.warning(f"🗑️ 删除高缺失列: {col} ({missing_pct:.1f}%)")
        elif df[col].dtype in ['float64', 'int64', 'float32', 'int32']:
            df[col] = df[col].fillna(df[col].median())
            logger.info(f"🔧 {col}: 中位数填充 ({missing_pct:.1f}%)")
        else:
            mode_val = df[col].mode()[0] if not df[col].mode().empty else 'Unknown'
            df[col] = df[col].fillna(mode_val)
            logger.info(f"🔧 {col}: 众数填充 ({missing_pct:.1f}%)")

    return df


def remove_outliers(df: pd.DataFrame, columns: list = None, factor: float = 1.5) -> pd.DataFrame:
    """
    IQR方法检测并处理异常值
    
    异常值范围: < (Q1 - 1.5×IQR) 或 > (Q3 + 1.5×IQR)
    """
    if columns is None:
        columns = df.select_dtypes(include='number').columns.tolist()

    for col in columns:
        if col not in df.columns:
            continue

        Q1 = df[col].quantile(0.25)
        Q3 = df[col].quantile(0.75)
        IQR = Q3 - Q1
        lower = Q1 - factor * IQR
        upper = Q3 + factor * IQR

        outlier_count = ((df[col] < lower) | (df[col] > upper)).sum()
        if outlier_count > 0:
            df[col] = df[col].clip(lower, upper)
            logger.info(f"✂️ {col}: 截断 {outlier_count} 个异常值到 [{lower:.2f}, {upper:.2f}]")

    return df


def main():
    parser = argparse.ArgumentParser(description='数据加载与清洗工具')
    parser.add_argument('filepath', help='数据文件路径')
    parser.add_argument('--output', '-o', help='输出路径 (CSV)')
    parser.add_argument('--report-type', choices=['sales', 'user', 'operation'],
                       help='报告类型（自动应用预设清洗策略）')
    parser.add_argument('--remove-outliers', action='store_true', help='处理异常值')
    args = parser.parse_args()

    # 加载数据
    df = load_file(args.filepath)

    # 质量报告
    qr = quality_report(df)
    print(f"\n📊 数据质量报告:")
    print(f"   形状: {qr['shape']}")
    print(f"   重复行: {qr['duplicates']}")
    print(f"   完整性: {qr['completeness']}%")
    print(f"   评级: {qr['rating']}")

    # 清洗
    dtype_map = None
    if args.report_type == 'sales':
        dtype_map = {'date': 'datetime64[ns]', 'amount': 'float64', 'quantity': 'int64'}
    elif args.report_type == 'user':
        dtype_map = {'date': 'datetime64[ns]', 'user_id': 'str'}

    df = clean_pipeline(df, dtype_map)

    if args.remove_outliers:
        df = remove_outliers(df)

    # 输出
    if args.output:
        df.to_csv(args.output, index=False, encoding='utf-8-sig')
        logger.info(f"💾 已保存: {args.output}")

    return df


if __name__ == '__main__':
    main()
