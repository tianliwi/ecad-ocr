"""后处理：从 OCR/表格结果中定位「元件清单表」和「图框标题栏」，
映射为结构化数据。无法可靠判定时诚实兜底，原样保留。
"""
from __future__ import annotations

from html.parser import HTMLParser
from typing import Any

# 元件清单表表头关键字（用于识别是哪张表 + 定位表头行）
_COMP_HEADER_KEYS = ["代号", "名称", "型号", "数量", "地点", "规范"]
# 标题栏关键字
_TITLE_KEYS = ["图号", "电力局", "竣工图", "制图", "校核", "会签", "描图", "批准"]
# 标题栏中作为「标签」的字段名，其后一格视为取值
_TITLE_LABELS = ["批准", "校核", "会签", "描图", "图号", "设计", "审核", "设计负责人"]


class _TableParser(HTMLParser):
    """把一段 <table> HTML 解析成 rows(list[list[str]])。忽略 colspan/rowspan，
    仅按出现顺序收集每行的单元格文本。"""

    def __init__(self) -> None:
        super().__init__()
        self.rows: list[list[str]] = []
        self._row: list[str] | None = None
        self._cell: list[str] | None = None

    def handle_starttag(self, tag: str, attrs: Any) -> None:
        if tag == "tr":
            self._row = []
        elif tag in ("td", "th"):
            self._cell = []

    def handle_endtag(self, tag: str) -> None:
        if tag in ("td", "th") and self._cell is not None and self._row is not None:
            self._row.append(" ".join("".join(self._cell).split()))
            self._cell = None
        elif tag == "tr" and self._row is not None:
            self.rows.append(self._row)
            self._row = None

    def handle_data(self, data: str) -> None:
        if self._cell is not None:
            self._cell.append(data)


def parse_table(html: str) -> list[list[str]]:
    p = _TableParser()
    p.feed(html or "")
    return p.rows


def _flat(rows: list[list[str]]) -> str:
    return " ".join(c for r in rows for c in r)


def _score_component(rows: list[list[str]]) -> int:
    text = _flat(rows)
    return sum(1 for k in _COMP_HEADER_KEYS if k in text)


def _score_title(rows: list[list[str]]) -> int:
    text = _flat(rows)
    return sum(1 for k in _TITLE_KEYS if k in text)


def _find_header_row(rows: list[list[str]]) -> int:
    """返回最像元件清单表头的行索引（命中关键字最多者），找不到返回 -1。"""
    best_i, best_score = -1, 0
    for i, r in enumerate(rows):
        joined = " ".join(r)
        score = sum(1 for k in _COMP_HEADER_KEYS if k in joined)
        if score > best_score:
            best_i, best_score = i, score
    return best_i if best_score >= 2 else -1


def extract_components(tables: list[list[list[str]]]) -> tuple[list[str], list[dict[str, str]]]:
    """从所有表中挑出元件清单表，返回 (列名, 行列表)。找不到返回 ([], [])。"""
    if not tables:
        return [], []
    cand = max(tables, key=_score_component)
    if _score_component(cand) < 2:
        return [], []
    header_i = _find_header_row(cand)
    if header_i < 0:
        return [], []
    columns = [c for c in cand[header_i]]
    ncol = len(columns)
    data_rows: list[dict[str, str]] = []
    for i, r in enumerate(cand):
        if i == header_i:
            continue
        cells = r[:ncol] + [""] * (ncol - len(r)) if len(r) < ncol else r[:ncol]
        if any(x.strip() for x in cells):
            data_rows.append({columns[k]: cells[k] for k in range(ncol)})
    return columns, data_rows


def extract_title_block(tables: list[list[list[str]]]) -> dict[str, str]:
    """从所有表中挑出标题栏表，尽力提取键值。找不到返回 {}。"""
    if not tables:
        return {}
    cand = max(tables, key=_score_title)
    if _score_title(cand) < 2:
        return {}
    cells = [c for r in cand for c in r]
    tb: dict[str, str] = {}

    # 标签→后一格取值
    for i, c in enumerate(cells):
        for label in _TITLE_LABELS:
            if c.strip() == label and i + 1 < len(cells):
                val = cells[i + 1].strip()
                if val and val not in _TITLE_LABELS:
                    tb[label] = val

    # 语义字段（按内容特征识别独立信息格）
    for c in cells:
        s = c.strip()
        if not s:
            continue
        if "电力局" in s or "制图" in s:
            tb.setdefault("设计单位", s)
        elif ("变电所" in s or s.endswith("工程")) and "工程" in s:
            tb.setdefault("工程名称", s)
        elif s in ("竣工图", "施工图", "设计图"):
            tb.setdefault("图别", s)
        elif "回路图" in s or "原理图" in s or "操作" in s:
            tb.setdefault("图名", s)
    return tb


def build_result(ocr_out: dict[str, Any]) -> dict[str, Any]:
    """把 ocr_engine.analyze 的输出转成展示/导出用的结构化结果。"""
    tables = [parse_table(h) for h in ocr_out.get("tables_html", [])]
    columns, components = extract_components(tables)
    title_block = extract_title_block(tables)
    return {
        "title_block": title_block,
        "component_columns": columns,
        "components": components,
        "raw_text": ocr_out.get("raw_text", []),
    }
