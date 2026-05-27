#!/usr/bin/env python3
"""
报告生成脚本
功能：将分析结果组装为标准 DOCX 报告
用法：python report_builder.py --config <json> --output <docx>
"""

import argparse
import json
import logging
from datetime import datetime
from pathlib import Path

logging.basicConfig(level=logging.INFO, format='%(message)s')
logger = logging.getLogger(__name__)


def create_report(config_path: str, output_path: str):
    """
    根据 JSON 配置文件生成 DOCX 报告
    
    配置结构：
    {
        "cover": {"title": "...", "subtitle": "...", "period": "...", "department": "...", "date": "..."},
        "summary": {"findings": [...], "kpis": {...}, "recommendations": [...]},
        "analysis": {"sections": [{"title": "...", "description": "...", "chart_path": "...", "table": {...}}]},
        "conclusions": {"findings": [...], "actions": [...], "risks": [...]}
    }
    """
    try:
        from docx import Document
        from docx.shared import Inches, Pt, RGBColor, Cm
        from docx.enum.text import WD_ALIGN_PARAGRAPH
        from docx.oxml.ns import qn
    except ImportError:
        raise ImportError("请安装 python-docx: pip install python-docx")

    with open(config_path, 'r', encoding='utf-8') as f:
        config = json.load(f)

    doc = Document()

    # 设置默认字体
    style = doc.styles['Normal']
    style.font.name = 'Arial'
    style._element.rPr.rFonts.set(qn('w:eastAsia'), '微软雅黑')
    style.font.size = Pt(11)

    # 1. 封面页
    _add_cover_page(doc, config.get('cover', {}))
    doc.add_page_break()

    # 2. 执行摘要
    _add_summary(doc, config.get('summary', {}))

    # 3. 核心分析
    _add_analysis(doc, config.get('analysis', {}))

    # 4. 结论与建议
    _add_conclusions(doc, config.get('conclusions', {}))

    doc.save(output_path)
    logger.info(f"✅ 报告已生成: {output_path}")


def _add_cover_page(doc, cover_config):
    """添加封面页"""
    # 空白占位使内容居中
    for _ in range(6):
        doc.add_paragraph()

    # 主标题
    title = doc.add_paragraph()
    run = title.add_run(cover_config.get('title', '数据分析报告'))
    run.font.size = Pt(28)
    run.font.bold = True
    run.font.color.rgb = RGBColor(37, 99, 235)  # 主色 #2563EB
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER

    # 副标题
    if cover_config.get('subtitle'):
        subtitle = doc.add_paragraph()
        run = subtitle.add_run(cover_config['subtitle'])
        run.font.size = Pt(16)
        run.font.color.rgb = RGBColor(107, 114, 128)  # #6B7280
        subtitle.alignment = WD_ALIGN_PARAGRAPH.CENTER

    doc.add_paragraph()

    # 信息行
    info_items = [
        ('分析周期', cover_config.get('period', '')),
        ('编制部门', cover_config.get('department', '')),
        ('编制日期', cover_config.get('date', datetime.now().strftime('%Y-%m-%d'))),
    ]
    for label, value in info_items:
        if value:
            p = doc.add_paragraph()
            p.add_run(f"{label}: {value}")
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER


def _add_summary(doc, summary_config):
    """添加执行摘要"""
    doc.add_heading('执行摘要', level=1)

    # 核心结论
    if summary_config.get('findings'):
        doc.add_heading('核心结论', level=2)
        for finding in summary_config['findings']:
            p = doc.add_paragraph(style='List Bullet')
            p.add_run(finding)

    # 关键数据
    if summary_config.get('kpis'):
        doc.add_heading('关键数据', level=2)
        _add_kpi_cards(doc, summary_config['kpis'])

    # 主要建议
    if summary_config.get('recommendations'):
        doc.add_heading('主要建议', level=2)
        for rec in summary_config['recommendations']:
            p = doc.add_paragraph(style='List Bullet')
            p.add_run(rec)


def _add_kpi_cards(doc, kpis):
    """添加 KPI 卡片表格"""
    kpi_list = list(kpis.items())
    rows = max(1, (len(kpi_list) + 2) // 3)  # 每行3个

    table = doc.add_table(rows=rows, cols=min(3, len(kpi_list)))
    table.style = 'Table Grid'

    for i, (label, value) in enumerate(kpi_list):
        row_idx = i // 3
        col_idx = i % 3
        if row_idx < rows and col_idx < min(3, len(kpi_list)):
            cell = table.cell(row_idx, col_idx)

            # 标签
            p = cell.paragraphs[0]
            run = p.add_run(label)
            run.font.size = Pt(10)
            run.font.color.rgb = RGBColor(107, 114, 128)

            # 数值
            p = cell.add_paragraph()
            run = p.add_run(str(value))
            run.font.size = Pt(18)
            run.font.bold = True


def _add_analysis(doc, analysis_config):
    """添加核心分析章节"""
    doc.add_heading('核心分析', level=1)

    if not analysis_config:
        doc.add_paragraph("暂无分析数据")
        return

    for section in analysis_config.get('sections', []):
        # 章节标题
        doc.add_heading(section.get('title', '分析'), level=2)

        # 文字描述
        if section.get('description'):
            doc.add_paragraph(section['description'])

        # 图表
        if section.get('chart_path') and Path(section['chart_path']).exists():
            try:
                doc.add_picture(section['chart_path'], width=Inches(5.5))
                doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER

                # 图注
                if section.get('chart_caption'):
                    caption = doc.add_paragraph()
                    caption.alignment = WD_ALIGN_PARAGRAPH.CENTER
                    run = caption.add_run(f"图: {section['chart_caption']}")
                    run.font.size = Pt(9)
                    run.font.color.rgb = RGBColor(107, 114, 128)
            except Exception as e:
                logger.warning(f"⚠️ 插入图表失败: {e}")

        # 数据表格
        if section.get('table'):
            _add_data_table(doc, section['table'])


def _add_data_table(doc, table_data):
    """添加数据表格"""
    headers = table_data.get('headers', [])
    rows = table_data.get('rows', [])

    if not headers or not rows:
        return

    table = doc.add_table(rows=1 + len(rows), cols=len(headers))
    table.style = 'Table Grid'

    # 表头
    hdr_cells = table.rows[0].cells
    for i, header in enumerate(headers):
        hdr_cells[i].text = header
        for paragraph in hdr_cells[i].paragraphs:
            for run in paragraph.runs:
                run.font.bold = True
                run.font.color.rgb = RGBColor(255, 255, 255)

    # 数据行
    for i, row_data in enumerate(rows):
        row_cells = table.rows[i + 1].cells
        for j, cell_value in enumerate(row_data):
            row_cells[j].text = str(cell_value)


def _add_conclusions(doc, conclusions_config):
    """添加结论与建议"""
    doc.add_heading('结论与建议', level=1)

    # 核心发现
    if conclusions_config.get('findings'):
        doc.add_heading('核心发现', level=2)
        for finding in conclusions_config['findings']:
            p = doc.add_paragraph(style='List Bullet')
            p.add_run(finding)

    # 行动建议
    if conclusions_config.get('actions'):
        doc.add_heading('行动建议', level=2)
        for i, action in enumerate(conclusions_config['actions'], 1):
            p = doc.add_paragraph()
            p.add_run(f"P{i}. ").bold = True
            p.add_run(action)

    # 风险提示
    if conclusions_config.get('risks'):
        doc.add_heading('风险提示', level=2)
        for risk in conclusions_config['risks']:
            p = doc.add_paragraph(style='List Bullet')
            p.add_run(risk)


def create_report_config(report_type: str, analysis_results: dict,
                        date_range: str = '', department: str = '') -> dict:
    """
    根据分析结果自动生成报告配置
    
    用于快速生成报告，无需手动编写 JSON
    """
    config = {
        "cover": {
            "title": f"{report_type}数据分析报告",
            "period": date_range or analysis_results.get('date_range', ''),
            "department": department,
            "date": datetime.now().strftime('%Y-%m-%d')
        },
        "summary": {
            "findings": analysis_results.get('findings', []),
            "kpis": analysis_results.get('kpi', {}),
            "recommendations": analysis_results.get('recommendations', [])
        },
        "analysis": {
            "sections": analysis_results.get('sections', [])
        },
        "conclusions": {
            "findings": analysis_results.get('findings', []),
            "actions": analysis_results.get('actions', []),
            "risks": analysis_results.get('risks', [])
        }
    }
    return config


def main():
    parser = argparse.ArgumentParser(description='报告生成工具')
    parser.add_argument('--config', '-c', required=True, help='报告配置文件 (JSON)')
    parser.add_argument('--output', '-o', required=True, help='输出 DOCX 路径')
    args = parser.parse_args()

    create_report(args.config, args.output)


if __name__ == '__main__':
    main()
