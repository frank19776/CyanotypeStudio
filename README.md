# Cyanotype Studio · 蓝晒制版

[English (AI-translated)](README.en.md) · [下载中英文版](https://github.com/frank19776/CyanotypeStudio/releases/latest)

用自己晒出的色阶校准数字负片。导入一张实晒色靶，检查采样点，再把照片或多页 PDF 转成可打印的单黑或 CMYK 透明片印版。软件在 Windows 本机处理文件，无需上传到服务器。

**Windows 64 位** · **中文界面** · **版本 1.6.0** · [CC BY-SA 3.0](LICENSE)

## 追加 A5 四色实晒稿

先选 101 档单黑校准，再点「追加 A5 四色」，导入沿纸边裁齐的 A5 四色实晒稿。核对圆点后点「合并并试配」，再应用试配或生成混合靶实晒回读。请保存新校准，原单黑校准仍可选用。

## 亮度与对比度

预览下方可调亮度和对比度。加减按钮每次调整一档，归零可恢复默认值。调整在反相前应用到本批全部页面，不改动校准。重新选择原稿会归零。

## 快速开始

1. 在本仓库的 Releases 中下载 `CyanotypeStudio-1.6.0-Windows-x64.zip`，解压后运行 `CyanotypeStudio.exe`。便携版未进行数字签名。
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
