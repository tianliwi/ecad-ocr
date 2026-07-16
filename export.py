"""导出模块：将结构化识别结果导出为 Excel / Markdown。

结果数据契约 (result dict):
{
    "title_block": {字段名: 值, ...},          # 图框标题栏
    "components": [ {列名: 值, ...}, ... ],       # 元件清单表（行列表）
    "component_columns": [列名, ...],            # 元件清单表列顺序
    "raw_text": [str, ...],                       # 全量识别文本（兜底）
}
"""
from __future__ import annotations

import os
import tempfile
from typing import Any


def _md_table(columns: list[str], rows: list[dict[str, Any]]) -> str:
    if not columns:
        return "_（未识别到元件清单表）_"
    header = "| " + " | ".join(columns) + " |"
    sep = "| " + " | ".join(["---"] * len(columns)) + " |"
    lines = [header, sep]
    for row in rows:
        cells = [str(row.get(c, "")).replace("\n", " ") for c in columns]
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines)


def to_markdown(result: dict[str, Any]) -> str:
    parts: list[str] = ["# 图纸识别结果", "", "## 图框标题栏", ""]
    tb = result.get("title_block") or {}
    if tb:
        parts.append("| 字段 | 值 |")
        parts.append("| --- | --- |")
        for k, v in tb.items():
            parts.append(f"| {k} | {str(v).replace(chr(10), ' ')} |")
    else:
        parts.append("_（未识别到标题栏字段）_")

    parts += ["", "## 元件清单表", ""]
    parts.append(_md_table(result.get("component_columns") or [],
                           result.get("components") or []))

    parts += ["", "## 全量识别文本", ""]
    raw = result.get("raw_text") or []
    parts.append("\n".join(f"- {t}" for t in raw) if raw else "_（无）_")
    return "\n".join(parts)


def to_excel(result: dict[str, Any], out_path: str | None = None) -> str:
    from openpyxl import Workbook

    if out_path is None:
        fd, out_path = tempfile.mkstemp(suffix=".xlsx", prefix="ecad_ocr_")
        os.close(fd)

    wb = Workbook()

    ws_tb = wb.active
    ws_tb.title = "标题栏"
    ws_tb.append(["字段", "值"])
    for k, v in (result.get("title_block") or {}).items():
        ws_tb.append([str(k), str(v)])

    ws_c = wb.create_sheet("元件清单")
    cols = result.get("component_columns") or []
    if cols:
        ws_c.append(cols)
        for row in result.get("components") or []:
            ws_c.append([str(row.get(c, "")) for c in cols])

    ws_r = wb.create_sheet("全量文本")
    ws_r.append(["文本"])
    for t in result.get("raw_text") or []:
        ws_r.append([str(t)])

    wb.save(out_path)
    return out_path
