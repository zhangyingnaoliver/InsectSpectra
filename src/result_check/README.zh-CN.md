# 预测结果检查工具 · 0.1.0

[English](README.md)

这是配合 V1.0 输出使用的独立工具。它读取已有结果，在**新建**的 CSV 中追加两类标记。工具不拟合、选择、加载或运行模型，不修改预测、不删除记录、不计算评分。支持离线运行，只需 Python 标准库。本地测试环境为 Windows 11、Python 3.12.16。

## 先试模拟示例

随整包使用时，在本目录打开终端。示例向上三级将输出保存在仓库外。若单独使用工具，请改为有写入权限的新路径。每次运行包括复测都要指定尚不存在的输出目录。以下示例全部为模拟数据。

~~~sh
python -B test_result_check.py
python -B result_check.py unlabelled --input examples/elapsed.csv --metadata examples/metadata.json --out ../../../out_elapsed
python -B result_check.py unlabelled --input examples/relative.csv --metadata examples/relative.json --out ../../../out_relative
python -B result_check.py evaluation --input examples/holdout.csv --metadata examples/metadata.json --out ../../../out_holdout
python -B result_check.py evaluation --input examples/nested.csv --metadata examples/metadata.json --fold-ranges examples/fold_ranges.csv --out ../../../out_nested
~~~

| 示例 | 预期结果 |
| --- | --- |
| elapsed | 共 6 行。低于 1 天的有 3 行，高于 79 天的有 1 行。仅 −0.125 为负历时。1 和 79 均在范围内。 |
| relative | 3 行中有 2 行超范围。3 行的负历时均标为 NA。 |
| holdout | 两行对应同一预测，分别记在模型家族和 SELECTOR 名下。两行均命中两类标记。 |
| nested | 同一个 1.5 在第一组划分内，在后两组划分外。每组均含家族和对应的 SELECTOR。 |

## 使用实际输出

CSV 和 JSON 采用 UTF-8，可含字节顺序标记。提供对应模型保存的 `metadata.json`，须包含 `selected_family`、`selected_config`、`minimum_training_time`、`maximum_training_time`。请对照研究记录确认 `time_kind`、`time_unit`、`time_origin`。工具不换算单位，也无法发现表面合理但实际错误的时间起点。

* **evaluation** 读取原始评价表。唯一键为 `scope,repeat_id,outer_fold,object,observation_id`。另需 `family_id,config_id,predicted,status,scheme`。成功记录应有 `status=ok`。每个划分须保留 SELECTOR 和对应模型家族，确保预测值、配置及各对象覆盖的 ID 一致。若存在 `observed` 等列，保留原内容，两类标记均不使用参考值。另对照原清单确认预期对象和成员齐全。
* `group_holdout` 使用实际开发集上下限和 V1.0 的 `HOLDOUT,1,holdout`。对 `group_nested`，按[折次示例](examples/fold_ranges.csv)用 `--fold-ranges` 传入每个划分一行的范围表。上下限**仅取对应外层训练集的目标值**。工具核对折次是否完整对应，不代算上下限，也无法证明上下限取值来源正确。
* **unlabelled** 需要 `spectrum_id,prediction,time_kind,time_unit,time_origin,outside_training_target_range`，可额外含 `model_organism,organism_provided`。只接收上述列，勿提供参考标签。光谱 ID 在同一文件内须唯一。原表的训练范围标记完整保留，可判定时逐行核对。

## 如何解读输出

必须同时具备两个文件。`checks.csv` 保留原字段文本和行序，CSV 引号与换行形式可能变化。导入表格时请将 ID 列设为文本。新增字段以 `check_` 开头，记录模型、时间定义、上下限、对应家族及中英文提示。

* `check_outside_range` 按未舍入的原始预测文本作十进制比较，训练目标区间含两端。该标记无法判断光谱相似性或预测不确定性。
* `check_negative_elapsed` 仅在已确认的非负历时 `elapsed`、单位为天 `d` 或小时 `h` 且预测值小于零时为 TRUE。负历时不可作为有效个体日龄。0.5 天虽在 1–79 天区间外，仍为非负值。相对采样日序 `relative_sampling_day` 配 `day_index` 时，该项为 NA。时间定义、起点或单位不明时，两项可同时显示 REVIEW，须待核，不可视为 FALSE。通过范围检查不能保证个体预测准确。
* `summary.json` 记录 Python 及工具版本、SHA-256 校验值、文件关联方式和分对象计数。SELECTOR 与其所选家族不得相加。不同重复划分可能包含同一观测。另对照原清单核实成员。

如有同目录文件，`SHA256.json` 用于核对元数据摘要。结合该清单，`final_lock.json` 可核对评价锁定记录中的模型摘要和所选配置，不能据此证明整份评价表未变。无标签结果旁如有 `receipt.json`，则模型清单、预测文件摘要及行数必须一致。遇到 `caller_supplied_pair` 须自行核实配对来源。摘要本身不能证明文件由谁提供。

遇重复键、非有限预测、单位冲突、原范围标记不符或缺失折次上下限等校验错误，命令以退出码 2 停止。按报错中的键或行号查证输入，再指定新目录。输出不完整时不可采用。个体结果和研究文件须与分发示例分开保存。

## 测试边界

本工具已在当前环境通过 27 项自动测试，覆盖异常输入和顺序变化。模拟例只验证功能。本次核查无法证明模型预测效度或第二环境的复现情况。
