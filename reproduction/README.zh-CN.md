# InsectSpectra（insect_spectra.py）——基于中红外光谱预测昆虫日龄并按样本来源分组验证
**InsectSpectra V1.0 · Windows x64**  
昆虫发育光谱分析与时间预测软件 V1.0 · 独立配套工具 result_check 0.1.0  
[英文说明](README.md) · [引用与来源](CITATION.md) · [使用范围](NOTICE.md) · [MIT](../Licence.txt)

主例复现覆盖输入准备、重建划分和已保存模型预测。模拟小例包含训练。主例不重新训练。其他四项研究采用 RC1，来源和验证范围见 sources.csv。

主要入口为 v1/insect_spectra.py。旧命令 v1/insect_time.py 调用同一实现。单独使用时请先复制工作目录，详见 v1/使用说明.txt。

本研究的连续日龄回归用 1,522 条开发记录按饲养队列做三折验证，比较 81 个候选。入选的 SNV 加岭回归（ENET_008，α = 0，λ = 0.01）合并折外 RMSE 为 14.613 天，用于内部选择。后续一个批次的 194 条光谱中，174 条计分，20 条仅预测。计分集中的 13 个负值均按原值计分。岭回归和开发均值的 RMSE 分别为 12.975 和 18.975 天。一个批次的评价与同机隔离回放不足以推断新种群的预测精度。

其余四项 RC1 研究中，一项完成预测，未优于均值基线。三项因分组依据不足，在拟合前停止。DPT 和 MZZ 转换在应用之外完成。

## 1. 校验文件和原始评价表

从可信来源获取对应版本。若另外提供了压缩包的校验值，先核对 SHA-256。解压到短路径，在 reproduction 文件夹打开 PowerShell。保持包内文件原样，以下命令均在该目录执行。路径前缀 ..\..\ 指向整个仓库外，每次输出使用新目录。避免启用 Python 优化模式。包内校验表只能检查一致性。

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

按 v1/demo/train.json 执行。预计 165 次拟合成功、768 行评价结果和 3 条无标签预测。核对输出目录下的 v1/demo-trained/fit 和 v1/demo-predictions。诊断图的颜色渲染可能不同，以数值对照为准。模拟数据仅用于检验功能。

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

## 4. 重建表格或全部图表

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
