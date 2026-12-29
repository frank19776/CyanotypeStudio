# Cyanotype Studio · 蓝晒制版

[English (AI-translated)](README.en.md) · [下载中英文版](https://github.com/frank19776/CyanotypeStudio/releases/latest)

用自己晒出的色阶校准数字负片。导入一张实晒色靶，检查采样点，再把照片或多页 PDF 转成可打印的单黑或 CMYK 透明片印版。软件在 Windows 本机处理文件，无需上传到服务器。

**Windows 64 位** · **中文界面** · **版本 2.0.0** · [CC BY-SA 3.0](LICENSE)

## 2.0 叠片模式

启动后选择「常规制版」或「叠片模式」。切换模式可保留各自已打开的文件。叠片使用纯 K，常规模式继续支持四色增密。

### 先测实际的纸白

1. 按实际大小、单面打印 [A4 叠片校准靶](targets/Stack-K101-A4.pdf) 的前两页。需要三片时再打印第 3 页。三页中央是相同的 A5 单黑 101 档色靶，外框标记供套准。保留外框。
2. 用不同蓝晒纸分别晒三次。第一张只放 1 号片，第二张对齐 1、2 号片，第三张可选，使用对齐的 1、2、3 号片。保持涂布、灯距、曝光、处理与干燥条件一致。每次更换蓝晒纸。
3. 等显色稳定后，以相同扫描设置读取，关闭自动对比度。手机拍摄请固定机位、曝光和白平衡，避免高光过曝。按中央裁切线取 A5 区域，保留最下方的 K0。用常规模式先做手机白场校正、手动定位、修点或灯光补正时，分别保存纯 K 校准 JSON。
4. 按总片数导入实晒图片、扫描 PDF 首页或校准 JSON。点击文件名复核采样位置。Y100 是拟合的 K100 线性亮度，越高代表实晒纸白越亮。若没有逐层提升，请核对导入顺序与扫描曝光。第三层没有增益时可移除。不要把三张透明片的电子打印文件当作实晒照片。

### 让补偿片只在需要的位置加墨

选择正像原稿。主片沿用单片校准的反查曲线及其灯光设置。起始 K 默认为 70%，主片 K 不超过此值时，补偿片图像区不喷墨。提高起点可缩小加墨范围。补偿强度默认 100%，可先用渐变条试晒再降低。可选轻微锐化，默认关闭。预览显示第一份原稿首页的喷墨区域，白色代表无墨，实际透明片的片基本身也会挡光。

程序以各层 K0 估计空白片基的影响，再用相同 K 值下的实测曲线和 K100 提白幅度估算局部补偿，优先分给第一张补偿片。不同墨量组合采用插值，不能直接得出真实紫外透射率。高光是否能进一步变白还受墨水饱和、底片散射、纸白与曝光影响。

### 对齐并打印

所有原稿合并为一个 PDF。P001、P002 等对应原稿页，每组依次为 BASE 主片、MASK 1 和可选 MASK 2。默认按 A4 等比放入 15 mm 页边距以内，不放大小图。选择「原尺寸＋外框」会在原尺寸外增加每边至少 15 mm，需要足够大的介质。按 100% 单面打印，关闭驱动缩放、再次反相与自动增强。用直尺量每张的 20 mm 标尺。

主片靠近感光纸。保持左上三角同向，透光对准左上和右下的十字，检查另两角圆环是否同心。短竖条依次错开，便于检查漏片。固定一边，遮挡图外标记再曝光。如果只有部分角能对齐，请先检查各张打印缩放和进纸方向。

## 追加 A5 四色实晒稿

先选 101 档单黑校准，再点「追加 A5 四色」，导入沿纸边裁齐的 A5 四色实晒稿。核对圆点后点「合并并试配」，再应用试配或生成混合靶实晒回读。请保存新校准，原单黑校准仍可选用。

## 亮度与对比度

预览下方可调亮度和对比度。加减按钮每次调整一档，归零可恢复默认值。调整在反相前应用到本批全部页面，不改动校准。重新选择原稿会归零。

## 快速开始

1. 在本仓库的 Releases 中下载 `CyanotypeStudio-2.0.0-Windows-x64.zip`，解压后运行 `CyanotypeStudio.exe`。便携版未进行数字签名。
2. 在透明片上按实际大小打印[单黑 101 格色靶](targets/K-A5-1pct.pdf)，按平时的工艺曝光、冲洗并等到显色稳定。
3. 扫描实晒成品，或用[白场定位页](targets/A4-White-Field.pdf)固定机位拍摄空白页和放好 A5 实晒稿的页面。选择「导入色靶」或「手机白场」。
4. 核对圆点是否落在各色块中心。在「数据修点」里排除受反光、划痕或涂布影响的测量值。保存校准，供相同条件的后续制版复用。
5. 选择正像原稿，在「蓝晒估样」和「灯下估样」中比较阶调，导出 PDF 或 TIFF。负片已反相，打印时请避免再次反相。

[详细使用说明](docs/guide.md) · [版本说明](CHANGELOG.md)

## 校准与制版

| 功能 | 用法 |
| --- | --- |
| 逐图校准 | 多选色靶后，每张分别计算密度、阶调和灯光分布，按文件名切换或单独保存。 |
| 采样编辑 | 在色块、曲线或数据表中选点，调节筛选阈值，排除、恢复或手改亮度 Y。 |
| 转换意图 | 相对比色按线性亮度映射，可感知按 L* 分配阶调。两者均使用实测的蓝晒黑白点。 |
| 晒相灯补正 | 使用行间底蓝估计曝光分布，可调整强度和方向。拍摄反光和涂布也会影响估算，应先小样试晒。 |
| 四色增密 | 根据[四色靶](targets/CMYK-A5-5pct.pdf)或 [A4 拼版](targets/CMYK-K-A4.pdf)试配，再生成混合靶实晒回读。 |

扫描或手机照片给出的是相对密度估算。单色响应无法直接预测多色叠印效果，实际出片还受打印机驱动、墨量、灯距和材料影响。PDF 会栅格化，需保留专色或复杂色彩管理时建议先在原软件中处理。

## 源码运行与打包

开发环境为 Windows x64、Python 3.12，需安装 Tcl/Tk 组件。以下命令在仓库根目录的 PowerShell 中运行。

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m unittest discover -s tests
.\.venv\Scripts\python.exe studio.py
```

构建便携版并执行自检。

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-build.txt
.\.venv\Scripts\python.exe -m PyInstaller --noconfirm CyanotypeStudio.spec
.\dist\CyanotypeStudio.exe --verify
```

自检结果写入当前工作目录的 `verification.txt`。生成混合色靶时使用 Windows 自带的 Arial Bold 字体。

## 许可与署名

Cyanotype Studio contributors 以 [知识共享署名—相同方式共享 3.0 未本地化版（CC BY-SA 3.0）](https://creativecommons.org/licenses/by-sa/3.0/) 提供本项目的原创代码、说明、图标和色靶。完整条款见 [LICENSE](LICENSE)。再发布时请保留项目名、作者署名和许可链接，标明修改，并依照许可的相同方式共享条款发布改编作品。

第三方组件保留各自的许可证，详见[第三方声明](docs/Third-party-notices.zip)。用户的照片、原稿和个人校准文件不包含在本项目中。


## 主要贡献者 · Main contributors

- [@frank19776](https://github.com/frank19776) — 项目发起、工艺设计、实晒测试与反馈 / Project lead, process design and print testing
- OpenAI ChatGPT (Codex) — AI 助手，参与代码实现、自动化测试、文档与英文翻译 / AI assistant for implementation, automated tests, documentation and English translation
- DeepSeek — AI 助手，补充和完善了项目发起人的部分构想 / AI assistant that helped refine some initial ideas from the project lead
