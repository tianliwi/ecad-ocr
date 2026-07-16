"""电气图纸 OCR 网页应用（Gradio）。

上传图纸图片 → PP-StructureV3 识别 → 展示图框标题栏 + 元件清单表，
并提供 Excel / Markdown 下载。纯本地 CPU 运行。
"""
from __future__ import annotations

import os
import tempfile

import gradio as gr
import pandas as pd

import ocr_engine
import export
from postprocess import build_result

_ALLOWED_EXT = {".png", ".jpg", ".jpeg", ".bmp", ".tif", ".tiff", ".webp"}


def _empty_outputs(msg: str):
    return (
        pd.DataFrame(columns=["字段", "值"]),
        pd.DataFrame(),
        msg,
        None,
        None,
    )


def analyze_image(image_path: str | None, progress=gr.Progress()):
    if not image_path:
        return _empty_outputs("请先上传一张图纸图片。")

    ext = os.path.splitext(image_path)[1].lower()
    if ext not in _ALLOWED_EXT:
        return _empty_outputs(f"不支持的图片格式：{ext}")

    try:
        progress(0.1, desc="加载模型 / 识别中（首次运行需下载模型，请耐心等待）")
        ocr_out = ocr_engine.analyze(image_path)
    except Exception as e:  # noqa: BLE001
        return _empty_outputs(f"识别失败：{e}")

    result = build_result(ocr_out)

    # 标题栏
    tb = result.get("title_block") or {}
    title_df = (
        pd.DataFrame([[k, v] for k, v in tb.items()], columns=["字段", "值"])
        if tb
        else pd.DataFrame(columns=["字段", "值"])
    )

    # 元件清单
    cols = result.get("component_columns") or []
    comps = result.get("components") or []
    comp_df = pd.DataFrame(comps, columns=cols) if cols else pd.DataFrame()

    # 全量文本
    raw = result.get("raw_text") or []
    raw_text = "\n".join(raw) if raw else "（无）"

    # 导出文件
    md_str = export.to_markdown(result)
    fd, md_path = tempfile.mkstemp(suffix=".md", prefix="ecad_ocr_")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(md_str)
    xlsx_path = export.to_excel(result)

    if not tb and not cols:
        note = "未能可靠识别标题栏和元件清单表，请查看下方“全量识别文本”核对。"
        gr.Warning(note)

    return title_df, comp_df, raw_text, xlsx_path, md_path


def build_ui() -> gr.Blocks:
    with gr.Blocks(title="电气图纸 OCR") as demo:
        gr.Markdown(
            "# 电气图纸 OCR\n"
            "上传电气工程图纸图片，自动识别 **图框标题栏** 和 **元件清单表**。\n"
            "> 说明：本工具只做文字/表格数字化，不还原电气连线；识别结果请人工核对。"
        )
        with gr.Row():
            with gr.Column(scale=1):
                image_in = gr.Image(type="filepath", label="上传图纸图片")
                run_btn = gr.Button("开始识别", variant="primary")
            with gr.Column(scale=2):
                gr.Markdown("### 图框标题栏")
                title_out = gr.Dataframe(
                    headers=["字段", "值"], label="标题栏字段", wrap=True
                )
                gr.Markdown("### 元件清单表")
                comp_out = gr.Dataframe(label="元件清单", wrap=True)
                with gr.Accordion("全量识别文本（兜底核对）", open=False):
                    raw_out = gr.Textbox(label="全量文本", lines=12, max_lines=30)
                with gr.Row():
                    xlsx_out = gr.File(label="下载 Excel")
                    md_out = gr.File(label="下载 Markdown")

        run_btn.click(
            fn=analyze_image,
            inputs=image_in,
            outputs=[title_out, comp_out, raw_out, xlsx_out, md_out],
        )
    return demo


if __name__ == "__main__":
    build_ui().launch()
