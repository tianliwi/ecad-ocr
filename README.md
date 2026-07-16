# 电气图纸 OCR 网页应用

上传电气工程图纸图片，自动识别 **图框标题栏** 和 **元件清单表**，并导出 Excel / Markdown。
基于 PaddleOCR PP-StructureV3，纯本地 CPU 运行。

## 能做什么

- 识别图框标题栏（工程名 / 图号 / 设计单位 / 图别 / 图名）
- 识别元件清单表（元件代号 / 名称 / 型号规范 / 数量 / 安装地点）
- 全量文字兜底展示
- 导出 Excel（标题栏 / 元件清单 / 全量文本三个 sheet）和 Markdown

## 不做什么

- 不还原电气连线 / 拓扑 / 网表
- 不理解回路逻辑
- 识别结果需人工核对（易混字符 O/0、I/1 等）

## 环境搭建（Windows）

> 注意：PaddlePaddle 头文件路径很深，若 Python 安装在深路径（如 Microsoft Store 版），
> 直接安装会触发 Windows 长路径（MAX_PATH 260）报错。建议把虚拟环境建在**极短路径**下。

```powershell
python -m venv C:\eo
C:\eo\Scripts\python.exe -m pip install -r requirements.txt
# PP-StructureV3 需要额外依赖：
C:\eo\Scripts\python.exe -m pip install "paddlex[ocr]"
```

## 运行

```powershell
C:\eo\Scripts\python.exe app.py
```

启动后浏览器打开 `http://127.0.0.1:7860`，上传图纸即可。首次运行会自动下载模型（较慢）。

## 目录结构

- `app.py` — Gradio 入口与界面
- `ocr_engine.py` — PP-StructureV3 封装（进程内只加载一次模型）
- `postprocess.py` — 标题栏 / 元件清单表解析
- `export.py` — Excel / Markdown 导出
- `docs/superpowers/specs/` — 设计文档

## 踩坑记录（重要）

搭建过程中遇到的三个坑及解决办法：

1. **Windows 长路径报错**
   现象：`pip install paddlepaddle` 报 `OSError: [Errno 2] No such file or directory`，
   路径指向 paddle 很深的头文件（如 `...cutlass_extensions...fine_grained_scale_zero_iterator.h`）。
   原因：Windows MAX_PATH(260) 限制，Store 版 Python 的 site-packages 基础路径本身就很长。
   解决：把虚拟环境建在**极短路径**下（本项目用 `C:\eo`），或启用系统长路径支持。

2. **PP-StructureV3 缺少额外依赖**
   现象：`DependencyError: PP-StructureV3 requires additional dependencies`。
   解决：额外安装 `pip install "paddlex[ocr]"`。

3. **paddle 3.x 在 CPU 上的 oneDNN/PIR bug**
   现象：推理时报 `NotImplementedError: ConvertPirAttribute2RuntimeAttribute ... onednn`。
   解决：导入 paddle 前设置 `FLAGS_use_mkldnn=0`，并给 `PPStructureV3` 传 `enable_mkldnn=False`
   （见 `ocr_engine.py`）。

## 其他实现细节

- 禁用方向矫正 / 公式 / 印章 / 图表子模块以提速。
- 模型在进程内只加载一次（`ocr_engine._get_pipeline` 单例）。
