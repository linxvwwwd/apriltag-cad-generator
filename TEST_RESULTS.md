# 实际验证记录

日期：2026-11-30。执行平台：Windows，Python 3.12.6，Tk 8.6，ezdxf 1.4.5，Pillow 12.1.1。

## 自动化结果

执行 `python -m unittest discover -s tests -v`：**7 个测试方法全部通过，12.553 秒**。方法内部执行大量参数组合，并非只测了 7 个图案。

| 验证项目 | 实际覆盖 | 结果 |
|---|---|---|
| 编码与方向 | 全部 587 个 ID，逐格对比独立 OpenCV AprilTag 字典（考虑其 180° 标准方向差异） | 通过 |
| Detector | 全部 587 个 ID，OpenCV 5.0.0 `ArucoDetector` + `DICT_APRILTAG_36h11` | 全部识别为预期 ID |
| 整数轮廓 | 全部 587 个 ID 的闭环、重复边、零长度边、自交、有向面积、逐格占用 | 通过 |
| 角点与孔洞 | 穷举 512 种 3 × 3 二值布局，另检查对角接触及有孔方环 | 通过 |
| DXF 重新读取 | ID 0/1/10/100/586 × 20/30/50/100/37.5 mm × Center/Bottom-left，共 50 组 | 通过 |
| DXF 几何与单位 | Modelspace、毫米、Z=0、闭合 LWPOLYLINE、无 bulge、ezdxf audit、黑框/完整 Bounding Box、有向面积 | 通过，尺寸误差 ≤ 0.000001 mm |
| CAD 图案识别 | 从上述 50 份重新读取的 DXF 轮廓重建像素，与官方矩阵比对，再送 Detector | 全部一致且正确识别 |
| 方向与镜像 | 指定 5 个 ID 的四种旋转识别；DXF 及 SVG 坐标与官方矩阵逐格对比 | 通过 |
| 自定义留边与辅助格式 | 5 种尺寸 × 3 种白边；尺寸逆算、两种 DXF mode、SVG mm/viewBox/path 几何、PNG 黑白像素及尺寸 | 通过 |
| 异常输入 | 越界/非整数 ID，空值、负数、0、NaN、Infinity、过小 Total size，不支持的 family/origin | 通过 |

本次执行环境无法从 PyPI 临时安装包，因此通过进程级 `PYTHONPATH` 加载已有的 OpenCV / NumPy；没有修改其他项目环境或文件。在其他机器可以按标准依赖安装方式复现：

```bash
pip install -r requirements-test.txt
python -m unittest discover -s tests -v
```

应先进入克隆后的仓库目录，推荐在独立虚拟环境中安装依赖。

## GUI 与交付示例

Windows 实际创建 Tk 窗口并运行 `python -m tests.gui_smoke`，通过以下检查：初始预览，Total → Tag 计算，自定义白边计算，Tag → Total 计算，非法 ID/空输入时清除旧结果及禁用导出，恢复合法输入，GUI 调用 DXF/SVG/PNG 导出，非法文件名拦截。测试结束自动关闭窗口。此项属于程序化 GUI smoke test，未声称人工逐个点击验收。

执行 `python generate_examples.py` 已生成：

- `examples/tag36h11_id0_50mm.dxf`
- `examples/tag36h11_id0_50mm.svg`
- `examples/tag36h11_id0_50mm.png`

DXF 示例重新读取后：黑框 **50 × 50 mm**，完整外框 **62.5 × 62.5 mm**，白边 **6.25 mm**，中心原点；图案与 ID 0 官方编码一致。PNG 已实际打开检查黑白硬边界。

## 未完成的外部验收

未实际启动 Fusion 360、Bambu Studio、Ubuntu 或实体打印。不能以这些测试宣称已通过 Fusion Profile 识别或打印兼容性验证。README 给出完整导入、测量、Profile 拉伸、STL 共坐标系导出和多色打印的手动验收流程。
