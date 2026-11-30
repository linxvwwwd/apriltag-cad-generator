# AprilTag CAD Generator

Generate millimeter-accurate AprilTag DXF sketches for Fusion 360 and multicolor 3D printing.

**主要输出是 DXF**：毫米坐标、闭合直线轮廓、相邻黑格合并、保留内部孔洞。SVG 和 PNG 为辅助预览格式。Fusion 360 实际导入验收尚未完成，具体步骤见下文。

![tag36h11 ID 0 preview](examples/tag36h11_id0_50mm.png)

示例（ID 0，黑框 50 mm，完整图案 62.5 mm）：[下载 DXF](examples/tag36h11_id0_50mm.dxf) · [查看 PNG](examples/tag36h11_id0_50mm.png) · [测试记录](TEST_RESULTS.md)。下载 DXF 时请在 GitHub 文件页点击 Download raw file。

轻量 Python / Tkinter 程序，为 Fusion 360 草图、黑白双实体建模和 Bambu Studio 多色打印导出精确毫米 DXF。第一版支持 **tag36h11，ID 0–586**，全部官方编码随程序附带，启动和导出均不联网。

## 启动

Python 3.10+，推荐独立虚拟环境。普通使用只需要 ezdxf 和 Pillow，不需要 OpenCV。

Windows PowerShell：

```powershell
git clone https://github.com/linxvwwwd/apriltag-cad-generator.git
cd apriltag-cad-generator
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe main.py
```

Ubuntu：

```bash
sudo apt install python3-venv python3-tk
git clone https://github.com/linxvwwwd/apriltag-cad-generator.git
cd apriltag-cad-generator
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python main.py
```

已有依赖的环境直接 `pip install -r requirements.txt`，再 `python main.py`。离线机器需要预先安装依赖或准备对应平台的 wheel；官方 Tag 编码已自带，不需要首次下载。

## 参数与尺寸

**Tag size 是黑色外框外缘之间的距离**，对应 tag36h11 的检测角点间距。Pose Estimation 使用这一尺寸，不要使用底板总尺寸；例如 50 mm Tag 在使用米为单位的 Detector 中填 `tag_size=0.05`。

| 项目 | tag36h11 定义 | Tag size = 50 mm |
|---|---|---|
| 编码区 | 6 × 6 cells | 37.5 × 37.5 mm |
| 黑框外缘 | 8 × 8 cells | 50 × 50 mm |
| 单格 | Tag size / 8 | 6.25 mm |
| 标准白边，每侧 | 1 cell | 6.25 mm |
| 完整图案 | 10 × 10 cells | 62.5 × 62.5 mm |

默认勾选 **Standard margin (1 cell)**：修改 Tag size 或 Total size 会同步计算另一个值，White margin 为只读。取消勾选后可以填写自定义白边；此时 `Total size = Tag size + 2 × White margin`。

Tag size 与 Total size 中，**最后编辑的尺寸是计算依据**。修改白边时保留这个尺寸，计算另一个尺寸。例如最后编辑的是 Total size，则修改白边会调整 Tag size。这样不会同时保留三个互相冲突的独立输入。白边必须大于 0，避免白边消失、完整边界与黑框重合；空值、非有限数、负数和非法 ID 会禁用导出。

选择输出目录和不带扩展名的文件名，点击 Export DXF / SVG / PNG。DXF 默认为 Complete pattern。SVG/PNG 始终显示完整黑白图案，不受 DXF mode 影响。预览实时刷新，也可以点 Generate / Preview。更换 ID 或尺寸后，可以自行更新文件名；现有文件会询问是否覆盖。

## CAD 几何与编码来源

- [官方 AprilTag 仓库](https://github.com/AprilRobotics/apriltag)、[官方图案库](https://github.com/AprilRobotics/apriltag-imgs)。
- `assets/tag36h11.c` 是原样保留的官方编码资源，包含 587 个 codeword、36 个 bit 坐标，以及 `width_at_border=8`、`total_width=10`。
- `assets/apriltag_to_image.reference.c` 保留官方渲染函数及其许可证，仅作为参考，不需要编译 C。bit 置 1 表示白色，其他编码格为黑色。
- 来源 URL 与原始 Git blob SHA 记录在 `assets/PROVENANCE.json`；载入时校验原始 family 文件的 Git blob SHA，允许 Windows CRLF 换行转换。
- 直接按官方 `apriltag_to_image` 规则建立 10 × 10 像素矩阵，不拟合图片轮廓，不随机编码。保留官方方向。OpenCV 字典的标准方向相对官方方向旋转 180°，测试显式处理此差异。
- 图像 Y 向下转换为 CAD Y 向上，仅转换一次；CAD 从 +Z 朝 XY 平面看与官方图像一致。Center 原点位于完整图案中心；Bottom-left 原点位于完整图案左下角。

轮廓在整数网格上构造：相邻黑格共享边先抵消，沿剩余有向边追踪。角点接触时分开追踪；若环仍包含重复角点，拆成简单闭环。保留外环和孔洞的有向面积，只删除严格共线的中间顶点，最后一次映射为毫米。角点接触的多个环可以共享单个顶点，不能因此人为添加间隙、桥接或微小偏移。

DXF：R2010、Modelspace、`$INSUNITS=4`、`$MEASUREMENT=1`、Z=0，实体仅为闭合 LWPOLYLINE，直线无 bulge，不带文字、尺寸、Spline 或网格。

| DXF mode | TAG_PATTERN | OUTER_BOUNDARY |
|---|---|---|
| Black pattern only | 合并后的黑色区域边界，含孔洞 | 无 |
| Complete pattern（默认） | 同上 | 完整白色底板外框 |

Layer 用来区分几何，不自动指定实体颜色或材料。黑白区域各自可能包含多个 Profile，需要选择同一颜色的所有区域。

SVG 的 width/height 使用 mm，viewBox 和 path 坐标也直接使用目标毫米数值。不同 CAD 对 SVG 单位的处理可能不同，**不能保证 SVG 在所有 CAD 中 1:1 导入**；使用 DXF 作为尺寸依据。

PNG 默认 1000 × 1000，只包含 0/255 黑白像素，不抗锯齿，写入目标尺寸对应的 DPI。PNG 像素网格和 DPI 存储有量化误差；PNG/预览仅供检查，不能代替 DXF 的精确几何。极端白边比例使编码格不足一个预览像素时会报错，应使用合理尺寸比例。

## Fusion 360 → Bambu Studio

1. 在程序选择 Family、ID、Tag size；通常保留标准白边。
2. 导出 **Complete pattern DXF**。
3. Fusion 中选择「插入 → 插入 DXF」。
4. 选择已有凹槽底面（或先在此面建立草图，按当前 Fusion 工作流插入）。
5. 确认导入单位为 **mm**，缩放系数为 1。Center 默认把完整图案中心放在草图原点，需要时平移对齐凹槽，不要缩放。
6. 测量黑框外边长；示例必须是 **50 × 50 mm**，白色外框必须是 **62.5 × 62.5 mm**。核对朝向，应从图案可见面看，避免从底面观察造成视觉镜像。
7. 分别选择黑色与白色 Profile；黑色包括黑框和内部黑色岛，白色包括外白边和内部白格。孔洞与岛可能产生多个 Profile，需要逐个或多选。
8. 分别「拉伸 → 新建实体」，采用相同起始平面和高度，保持黑白实体顶面共面，不留缝、不叠体。需要共同基底时可另建底板；不要让孤立编码格成为无支撑零件。
9. 分别导出 STL，使用 mm，保留装配位置和共同坐标系，禁止逐个居中或移动后导出。
10. Bambu Studio 同时导入两组 STL，选择作为同一个多零件对象加载，分别分配黑白耗材。切片前检查编码格方向、位置及顶面齐平。多实体 3MF 也可作为后续工作流改进。

### 手动验收（本项目尚未实际在 Fusion 360 验证）

- 打开 `examples/tag36h11_id0_50mm.dxf`，导入时不缩放，验证上面的两组尺寸。
- 确认 Profile 能选择，黑白区域互补且无缺格；尤其检查仅角点接触的区域。
- 拉伸并检查实体无缝、顶面共面，Bambu 中位置没有变化。
- 打印后用卡尺测量实际黑框尺寸，并用实际相机 Detector 验证 ID=0。打印收缩、流量、接缝、表面反光会影响最终尺寸和检测，需要在打印与标定环节验收。

## 自动化测试与示例

```bash
pip install -r requirements-test.txt
python -m unittest discover -s tests -v
python -m tests.gui_smoke
python generate_examples.py
```

GUI smoke 需要桌面环境，Headless Ubuntu 可安装 xvfb 后用 `xvfb-run -a python -m tests.gui_smoke`。一般测试不启动 GUI。

测试覆盖：全部 587 个官方编码与独立 OpenCV AprilTag 字典逐格对比、全部 ID 的 Detector 识别；全部编码的闭环、重复/零长度边、自交、面积和逐格占用；512 种 3 × 3 二值拓扑，包括角点接触及内部孔洞。

指定 ID **0、1、10、100、586** × 尺寸 **20、30、50、100、37.5 mm** × 两种原点，逐个实际写出并重新读取 DXF，验证毫米单位、Z=0、闭合直线多段线、边界尺寸和面积（绝对误差 ≤ 0.000001），从重新读取的 CAD 轮廓采样重建图案，并检测正确 ID。另验证自定义白边、两种导出模式、SVG 实际几何、PNG 黑白像素、非法输入；GUI smoke 检查尺寸双向计算、错误状态和三种导出操作。

实际执行结果和环境见 `TEST_RESULTS.md`。这不等同于 Fusion 导入兼容性或实体打印测试。

无需 GUI 也可以调用：

```python
from tag_generator import Dimensions, Tag, export_svg, export_png
from dxf_exporter import export_dxf

tag = Tag(0, Dimensions.from_tag(50), origin="Center")
export_dxf(tag, "tag0.dxf")
export_svg(tag, "tag0.svg")
export_png(tag, "tag0.png")
```

## 文件结构与限制

`main.py` 管 GUI；`tag_generator.py` 管编码、尺寸、整数拓扑及 SVG/PNG；`dxf_exporter.py` 管 DXF；`assets/` 保存官方资源；`tests/` 保存验证；`examples/` 保存 ID 0 / 50 mm 示例。

目前只实现 tag36h11；加入其他 family 前必须读取其官方 bit 坐标、边框和布局定义，不能套用这里的 8/10 公式。当前只导出二维草图，不直接输出 STEP/STL/3MF。没有实际运行 Ubuntu 或 Fusion 360，Windows GUI 和自动化结果见测试记录。后续优先考虑 Fusion 实际导入回归、打包独立可执行文件、增加经过独立验证的 family 和多实体 3MF 导出。

官方资源使用其文件内附带的 BSD 条款，版权属于 The Regents of The University of Michigan；重新分发时请保留相应版权及免责声明。
