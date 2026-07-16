"""PP-StructureV3 封装：进程内只加载一次模型，输入图片返回归一化结果。

必须在导入 paddle 前关闭 oneDNN（规避 paddle 3.x 在 CPU 上的 PIR/oneDNN bug），
并禁用本任务用不到的子模块（方向矫正/公式/印章/图表）以提速。
"""
from __future__ import annotations

import os

os.environ.setdefault("FLAGS_use_mkldnn", "0")
os.environ.setdefault("PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK", "True")

from typing import Any

_PIPELINE = None


def _get_pipeline():
    global _PIPELINE
    if _PIPELINE is None:
        from paddleocr import PPStructureV3

        _PIPELINE = PPStructureV3(
            device="cpu",
            enable_mkldnn=False,
            use_doc_orientation_classify=False,
            use_doc_unwarping=False,
            use_formula_recognition=False,
            use_seal_recognition=False,
            use_chart_recognition=False,
            use_table_recognition=True,
        )
    return _PIPELINE


def analyze(image_path: str) -> dict[str, Any]:
    """对图片做版面+表格+文字识别，返回:
    {
        "raw_text": [str, ...],       # 全量识别文本
        "tables_html": [str, ...],    # 每个表格的 HTML
    }
    """
    pipe = _get_pipeline()
    output = list(pipe.predict(image_path))
    raw_text: list[str] = []
    tables_html: list[str] = []
    for res in output:
        j = res.json
        r = j.get("res", j)
        ocr = r.get("overall_ocr_res") or {}
        for t in ocr.get("rec_texts", []) or []:
            if str(t).strip():
                raw_text.append(str(t).strip())
        for tab in r.get("table_res_list", []) or []:
            html = tab.get("pred_html")
            if html:
                tables_html.append(html)
    return {"raw_text": raw_text, "tables_html": tables_html}
