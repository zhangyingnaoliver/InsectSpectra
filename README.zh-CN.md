# InsectSpectra

**V1.0 · 基于中红外光谱的昆虫日龄回归 · Windows x64**

[English](README.md) · [完整说明](src/README.zh-CN.md) · [软件与数据引用](src/CITATION.md) · [MIT 许可](LICENSE.txt) · [适用范围与材料条款](src/NOTICE.md)

InsectSpectra 将技术重复归并为观测，核查光谱和时间标签，在训练数据内部比较预处理与回归配置。验证时保持已知同源记录同组。独立检查工具 result_check（0.1.0）标记超出训练目标范围的预测，仅对历时目标另标负值，并保留原始预测。

## 先核对已有预测

从可信来源取得对应版本，解压至短路径。在仓库根目录打开 PowerShell，使用 Python 3.12.16。下列两步仅需标准库。已有匹配的解释器时，可用其路径替换 py -3.12。

~~~powershell
Set-Location -LiteralPath .\src
py -3.12 -B -X utf8 reproduce.py verify
py -3.12 -B -X utf8 reproduce.py evaluation --out ..\..\InsectSpectra_audit
~~~

预期通过 27 项测试，核查 174 条光谱对应的 1,392 行。SELECTOR 重复记录入选的 ENET 预测。请保持 src 目录不变，每次运行均在仓库外另建输出目录。校验清单用于核对文件完整性，来源可信度需另行确认。

## 按任务选择入口

| 任务 | 入口 | 用途 |
| --- | --- | --- |
| 准备自己的数据并建模 | [应用说明](src/v1/使用说明.txt) · [运行环境](src/dependencies.csv) | 使用 v1 工作副本。主入口为 insect_spectra.py，兼容原命令 insect_time.py。 |
| 体验完整训练流程 | [模拟示例](src/README.zh-CN.md) | 准备输入、比较候选、拟合并预测 3 条无标签示例。 |
| 回放蚊虫主例 | [主例说明](src/README.zh-CN.md) · [数据来源](src/CITATION.md) | 另取 Glasgow 2318 原档，重建划分并使用保存的模型预测，不重新拟合。仅加载可信模型。 |
| 检查与呈现结果 | [预测检查](src/result_check/README.zh-CN.md) · [制表与绘图](src/README.zh-CN.md) | 核对预测值或重建 V1.0 存档示例图表。绘图需另装对应程序包并使用本机获许可的字体。 |

## 证据范围

尖音库蚊（*Culex pipiens pipiens*）雌蚊的一个后续批次中，174 条观测参与计分。入选模型和开发集均值的 RMSE 分别为 12.975 天与 18.975 天。13 个负值均按原值计分。另有 20 条参考日龄未定，仅作预测。其他群体的预测表现仍待验证。

[来源索引](src/sources.csv)列出五项研究，其余四项为 RC1 历史汇总。仓库不含原始研究档案、合作方资料、第三方运行环境、程序包或字库文件。[版本记录](CHANGELOG.md)。

同一模型的回放可核对存档预测。若用不同数值方法重新求解同一岭回归问题，合并三折选出的配置保持一致，个体预测仍可相差数天。使用结果前请阅读[功能范围、求解精度与解释限制](src/README.zh-CN.md)。

## 图表复现范围

V1.0 的制表和绘图程序重建软件存档示例。论文沿用同一批 174 条计分预测，另行排版并补充了独立的求解敏感性分析。论文的图件、题注、表号及文献编号与存档示例存在差异。具体对应关系与限制见[复现指南](src/README.zh-CN.md)。
