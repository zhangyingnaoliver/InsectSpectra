# InsectSpectra 使用与复现指南
**InsectSpectra V1.0 · Windows x64**  
昆虫发育光谱分析与时间预测软件 V1.0 · 独立配套工具 result_check 0.1.0  
[英文说明](README.md) · [引用与来源](CITATION.md) · [使用范围](NOTICE.md) · [MIT](../LICENSE.txt)

主例复现覆盖输入准备、重建划分和已保存模型预测。模拟小例包含训练。主例回放命令不重新训练。其他四项研究采用 RC1，来源和验证范围见 sources.csv。

主要入口为 v1/insect_spectra.py。旧命令 v1/insect_time.py 调用同一实现。单独使用时请先复制工作目录，详见 v1/使用说明.txt。

本研究的连续日龄回归用 1,522 条开发记录按饲养队列做三折验证，比较 81 个候选。入选的 SNV 加岭回归（ENET_008，α = 0，λ = 0.01）合并折外 RMSE 为 14.613 天，用于内部选择。后续一个批次的 194 条光谱中，174 条计分，20 条仅预测。计分集中的 13 个负值均按原值计分。岭回归和开发均值的 RMSE 分别为 12.975 和 18.975 天。一个批次的评价与同机隔离回放不足以推断新种群的预测精度。

其余四项 RC1 研究中，一项完成预测，未优于均值基线。三项因分组依据不足，在拟合前停止。DPT 和 MZZ 转换在应用之外完成。

## 用自己的数据可以做什么

1. 用 doctor 核对环境，用 prepare 整理带谱轴和元数据的吸光度矩阵。软件还保留有限的 OMNIC SPA 读取能力。技术重复按观测归并。历时可以用小时或天表示，并可与时间戳核对。相对采样日单独定义，不能直接当作自羽化起的日龄。缺少可信分组依据时，先审查质控与时间覆盖，避免作跨来源推断。
2. 用 train 配置分组嵌套交叉验证，或预先锁定留出组、仅在开发组内选择。按组划分可使同源观测留在同一分区。可选原谱、标准正态变量变换（SNV）或 11 点、21 点 Savitzky–Golay 二阶导数后接 SNV。按配置比较 PLSR、ENET、SVR、RF、XGB 和浅层 ANN，训练均值作参照。主例的 81 个候选来自特定有限网格，示例只覆盖其中部分功能。
3. 核对拟合日志、折外预测、选择记录、评价表以及保存的模型与谱轴。predict 对无标签输入检查谱轴和单位，保留带符号预测并标出训练目标范围外的结果。独立的 result_check 可复核预测及标记。新队列需要相应的训练和验证证据。

## 1. 校验文件和原始评价表

从可信来源获取对应版本。若另外提供了压缩包的校验值，先核对 SHA-256。解压到短路径，在 src 文件夹打开 PowerShell。保持包内文件原样，以下命令均在该目录执行。路径前缀 ..\..\ 指向整个仓库外，每次输出使用新目录。避免启用 Python 优化模式。包内校验表只能检查一致性。

验收采用 Python 3.12.16 和 NumPy 2.3.5。已有版本一致的环境也可直接指定解释器。前两项核对仅使用 Python 标准库。

```powershell
py -3.12 -m venv ..\..\calc
$py = '..\..\calc\Scripts\python.exe'
& $py -m pip install -r v1\requirements.txt
& $py -B -X utf8 reproduce.py verify
& $py -B -X utf8 reproduce.py evaluation --out ..\..\audit
```

verify 核对 SHA256.json 并执行 27 项配套工具测试。evaluation 核对原评价表、final_lock.json 和模型元数据。1,392 行包含 174 条观测的六个模型家族、均值基线与 SELECTOR。后者和 ENET 指向同一预测。主模型的 13 条负值仅计一次。evaluation_check/checks.csv 保留全部原字段。嵌套评价示例和折内范围见[配套说明](result_check/README.zh-CN.md)。

## 2. 模拟例准备、训练及预测

demo 和 replay 使用 R 4.6.0 及其推荐包。按 v1/versions.json 匹配 28 项 R 包。另装的 14 项见 dependencies.csv，可用 [CRAN](https://cran.r-project.org/) 或核准的本地快照安装到独立目录。源码安装可能另需编译依赖及 Rtools。包内未附解释器、第三方安装包或字体。不要把依赖安装到仓库内。示例假定可从 PATH 找到 Rscript.exe，并已在仓库根目录旁的 rlib 文件夹中准备额外的 R 包。若位置不同，请按实设置两项环境变量。程序先运行 doctor，版本不符时查阅 doctor.json，处理差异后再继续。

```powershell
$env:SPECTRA_RSCRIPT = (Get-Command Rscript.exe).Source
$env:SPECTRA_R_LIBS = (Resolve-Path ..\..\rlib).Path
$env:OPENBLAS_NUM_THREADS = '1'
$env:MKL_NUM_THREADS = '1'
$env:OMP_NUM_THREADS = '1'
& $py -B -X utf8 test_entry.py
& $py -B -X utf8 reproduce.py demo --out ..\..\demo
```

按 v1/demo/train.json 执行。汇总字段 `fits` 统计 165 条成功日志，其中 162 条为模型拟合任务，3 条为均值基线计算。27 条 ANN 任务共使用 81 次初始化。每个观测有 8 个输出标签，含均值基线与 SELECTOR，共 96 个观测、768 行评价记录。另对 3 条无标签光谱预测。核对输出目录下的 v1/demo-trained/fit 和 v1/demo-predictions。诊断图的颜色渲染可能不同，以数值对照为准。模拟数据仅用于检验功能。

## 3. 公开主例重建与模型回放

使用已取得的 [Glasgow 2318](https://doi.org/10.5525/gla.researchdata.2318) 原始压缩包 MIRS_Cx_pipiens_age.zip（CC BY 4.0），将其放在整个仓库根目录旁。本例仅从本地读取原件，署名及加工说明见 CITATION.md。

原始文件 SHA-256  
91d903a8d6d4cedf378b612639302337b5d2184acfc0f2a9d15d8b881bbe1164

```powershell
& $py -B -X utf8 reproduce.py replay --archive ..\..\MIRS_Cx_pipiens_age.zip --out ..\..\replay
```

离线命令核对 ZIP 和两个 CSV 成员，执行 case/convert_culex.py。导入时波数从降序改为升序，吸光度列随之反转。R1–R3 按原文龄窗与来源的时间偏移重建日龄。后续批次取记录日龄并核对龄窗。BR2 第 100–119 行的 016D 与 AC2 冲突。20 条在模型输入中不带参考日龄，不进入选模或误差计算。

两个分支分别准备后，由 case/refreeze_case.py 重建冻结划分。模板已使用相对路径，执行时仅重新关联本次准备记录的摘要。按 expected.json 核对 public/identity.csv 和 public/frozen。共 1,716 条谱，1,800 个输入点，保留 449 点。开发集有 3 组共 1,522 条。后续批次 174 条计分、20 条仅预测。候选表含 81 个非基线配置及一个均值基线。已保存模型采用 SNV 和岭回归 ENET_008。保留模型文件原摘要，副本清空本机库路径列表并更新对应校验项。

两次预测均只传入光谱、波数轴和模型所需信息，无参考日龄。程序按 ID 核对原始数值、符号、范围标记和历史评价，再对 174 条计算 RMSE。输出见 scored、separate、check_scored、check_separate 和 summary.json。固定环境下允许的最大预测绝对差为 1e-10 天。预期 RMSE 为 12.975 天，开发均值基线为 18.975 天。13 条负值全部保留，不可解释为有效个体日龄。V1.0 的 outside_training_target_range 按开发范围 1–79 天判断。配套工具的 check_negative_elapsed 只用于历时。0.5 天低于训练范围，仍为非负数。两个标记均不修改预测值和评分。

### 可选的独立重训

完成上面的回放后，在同一个 src 目录、同一环境中，可单独调用下列命令。它读取重建后的配置，重新拟合六类模型。使用全新输出目录。重训不会替换包内模型。核对 frozen 下的划分与候选、fit 下的拟合日志和选择记录。原设计在三折中评价 81 个配置，共 243 个配置与内折的组合。该数不含最终重拟合，ANN 任务不按初始化次数展开。请把新运行与存档回放分开报告。

```powershell
& $py -B -X utf8 ..\..\replay\v1\insect_spectra.py train --config ..\..\replay\public\route_A.rebound.json --out ..\..\fresh_fit
```

### 岭回归求解精度与适用边界

主例入选 ENET_008，对 449 个波数点逐谱作 SNV。每次拟合的特征列与响应均按训练部分中心化，再按中心化后均方根缩放。使用 glmnet 5.0 高斯坐标下降（naive），保留截距，关闭内部标准化。α = 0，λ 路径为 100、10、1、0.1、0.01，取末项。原停止阈值为 1e-7，整条 λ 路径的迭代预算为 maxit = 100000。程序检查返回码和目标 λ 是否可用。通过检查仍不能保证每条预测与直接解之间的差值上限。

独立的事后数值核验固定 1,522 条开发记录和三折划分，重算 6 个纯岭候选，其余 75 项沿用已核对的折外记录，按原规则重做选择。四种设置均选出 ENET_008。依次采用阈值 1e-7、1e-9、1e-11 和同一目标函数的奇异值分解（SVD）直接解时，该配置的合并折外 RMSE 分别为 14.613、14.799、14.817 和 14.813 天，有效候选配置依次为 81、81、80 和 81 个。R3 单折中，阈值 1e-9 及 SVD 下 ENET_007 的 RMSE 低于 ENET_008。阈值 1e-11 时 ENET_007 在三折的目标 λ = 0.01 处均未收敛，各折均报告 jerr = −5、npasses = 100001。该设置下排除这一配置，未用其他 λ 的解替代。

开发集选择锁定后，对后续 174 条记录比较存档预测与 SVD 预测。绝对差中位数为 0.661 天，最大为 4.182 天，54 条超过 1 天，12 条超过 2 天，3 条跨零。两种解分别有 13 个与 12 个负值。负值保留计分，不能解释为有效日龄。原模型在 9 个参考日龄组中有 5 组 RMSE 低于均值参照。正式计分仍使用存档模型。以上数值对照仅分析求解敏感性，未据此调参。回放命令不执行这项对照，V1.0 未提供 SVD 求解选项。

## 4. 重建 V1.0 存档示例图表

以下命令按原样重建早期示例。题注、引文编号、标签及表格选取均沿用存档时的版本。论文修订版单独制作了插图和表格。

- 流程图概述同一应用程序。论文将逐外折评价与全部开发组上的重新选模和拟合分开绘制。
- 日龄图读取 display/Fig2_scored174.csv 和 display/Fig2_days.csv。论文沿用九个重建参考日龄组的原始带符号预测及偏差。散点水平错位、配色、标签和布局可以不同。两版图均不含 20 条仅预测记录。
- 存档表 2 与表 S3 分列各模型误差和分龄误差，存档表 S4 逐条列出 13 个负预测，论文按日龄组汇总。核对时请依据观测标识或模型家族和指标名称。
- 制表程序使用存档汇总及说明文字，不执行论文修订版补件中独立的系数复算与求解核验。上文岭回归对照只概述该项独立分析。

第一条命令仅需 Python。其余命令使用独立图形环境和有合法使用权限的 Arial 常规及粗体字体。非默认路径请设置 FIG_FONT_DIR。字节核对所用字体摘要见 font_sha256.json。

```powershell
& $py -B -X utf8 reproduce.py tables --out ..\..\tables
py -3.12 -m venv ..\..\art
$art = '..\..\art\Scripts\python.exe'
& $art -m pip install -r figure-requirements.txt
& $art -B -X utf8 reproduce.py display --out ..\..\paper
```

输出目录的 display/rebuilt_tables 下含 16 份双语表格 CSV、captions.csv（35 条双语说明）与 HTML 预览。完整 display 还会在 display/rebuilt 下生成两幅英文图的 PDF、PNG、SVG。程序将六份主图文件、16 份表和图表说明与核准的摘要比较。有差异应先核环境和渲染。历史表项依据原审核汇总重建，未重跑其他研究。

## 边界与异常

带输出目录的任务完成后会生成 summary.json。异常时先查对应日志，再换空目录重试。不得以更新摘要掩盖差异。本地日志可能包含机器路径，留在包外。主例为矩阵输入。保留有限的 SPA 读取功能，未附公开 SPA 样谱。结果不能证明跨机器一致性或独立个体日龄预测精度。仅加载来源可信的模型。使用条款见[说明](NOTICE.md)。
