# Citation and provenance / 引用与来源

## Software / 软件

Zhang, Yingna (2026). *InsectSpectra* (V1.0) [Computer software]. When citing a particular copy, include its actual repository address and commit identifier or release tag. The independent result_check companion is version 0.1.0.

软件中文名称为昆虫发育光谱分析与时间预测软件 V1.0。引用时请同时注明实际仓库地址与对应提交标识或发布标签。独立检查工具 result_check 的版本为 0.1.0。

[Version record / 版本记录](../CHANGELOG.md) · [Use and scope / 使用范围](NOTICE.md)

## Associated manuscript / 相关稿件

InsectSpectra (insect_spectra.py) for predicting insect age from mid-infrared spectra with source-grouped validation  
InsectSpectra（insect_spectra.py）——基于中红外光谱预测昆虫日龄并按样本来源分组验证

## Public source for the worked example / 主例公开数据

Ryan Carmichael and Emilie Pondeville (2026). *Mid-infrared spectroscopy and supervised machine learning can determine age class of arboviral vector Culex pipiens.* University of Glasgow. [Dataset](https://doi.org/10.5525/gla.researchdata.2318) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) · [Research article by Carmichael et al.](https://doi.org/10.1186/s13071-026-07776-5).

Changes for this study include selecting the two female 8AC matrices, assigning reproducible row identifiers, ordering wavenumbers with their signals, reconstructing reference days and excluding 20 inconsistent labels from scoring. The model, predictions, checks and figures were derived for this study. The original study reported age classes. No endorsement is implied. The raw archive and article illustrations are not bundled.

本项目取两张雌蚊 8AC 表，按文件名和行号生成标识，波数和信号同步调整方向，重建参考日龄。20 条冲突记录不计分。模型、预测、核验和图件为本研究派生结果。原研究报告龄档分类，未附原始压缩包和原论文插图，引用不表示原作者背书。

## Other sources / 其他资料

See sources.csv for five study records. Only B02 has a complete replay path here. Historical RC1 findings in the paper are retained as evidence summaries. No RC1 executable or other studies’ raw data are supplied.
The bounded SPA reader in v1/app/insect_spectra/omnic_primary.py credits SpectroChemPy's public OMNIC format documentation. No vendor certification or public SPA validation is claimed.

五套研究的论文、数据入口、版本及用途列于 sources.csv。仅 B02 提供完整的输入重建和已保存模型回放入口。其余四套为 RC1 历史证据，未附 RC1 程序或原始数据。SPA 读取器保留格式参考说明，不宣称仪器厂家认证或公开的 SPA 验证。
