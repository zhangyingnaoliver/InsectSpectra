# Version record / 版本记录

## InsectSpectra V1.0

- The original application name is 昆虫发育光谱分析与时间预测软件. The primary command insect_spectra.py retains the original implementation. The earlier insect_time.py command forwards to the same application.
- The companion result_check has its own version, 0.1.0. RC1 denotes earlier testing. No RC1 executable is distributed.
- The reproduction directory contains the application, the synthetic demo and a saved-model replay. Packaging changes cover paths, documentation, notices, checksums and an explanatory Python docstring. They leave the algorithms, model, scientific inputs and reference values unchanged.
- See [citation](reproduction/CITATION.md) and [scope](reproduction/NOTICE.md).

软件原名为昆虫发育光谱分析与时间预测软件。主入口 insect_spectra.py 沿用原实现，兼容命令 insect_time.py 转入同一应用。配套工具 result_check 单独编号 0.1.0。RC1 对应历史测试，未提供旧版程序。

reproduction 目录包含软件、模拟训练和保存模型回放。封装调整涉及路径、文档、许可说明、校验清单与一处 Python 说明文字。算法、模型、科研输入和参考值均保持原样。参见[引用](reproduction/CITATION.md)和[适用范围](reproduction/NOTICE.md)。
