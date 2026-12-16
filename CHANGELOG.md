# Version record / 版本记录

## InsectSpectra V1.0

- The original application name is 昆虫发育光谱分析与时间预测软件. The primary command insect_spectra.py retains the original implementation. The earlier insect_time.py command forwards to the same application.
- The companion result_check has its own version, 0.1.0. RC1 denotes earlier testing. No RC1 executable is distributed.
- The src directory contains the application, the synthetic demo and a saved-model replay. Packaging changes cover paths, documentation, notices, checksums and an explanatory Python docstring. They leave the algorithms, model, scientific inputs and reference values unchanged.
- See [citation](src/CITATION.md) and [scope](src/NOTICE.md).

软件原名为昆虫发育光谱分析与时间预测软件。主入口 insect_spectra.py 沿用原实现，兼容命令 insect_time.py 转入同一应用。配套工具 result_check 单独编号 0.1.0。RC1 对应历史测试，未提供旧版程序。

src 目录包含软件、模拟训练和保存模型回放。封装调整涉及路径、文档、许可说明、校验清单与一处 Python 说明文字。算法、模型、科研输入和参考值均保持原样。参见[引用](src/CITATION.md)和[适用范围](src/NOTICE.md)。

### Package layout / 文件布局

The current layout groups the application, examples and replay under src/ and uses LICENSE.txt at the root. The guides now separate saved-model replay, optional training and an independent numerical comparison. Only documentation and the affected file manifests changed in this layout revision. The V1.0 programs, saved model, example inputs and reference predictions retain their original bytes.

现将应用、示例和回放程序集中在 src/ 下，许可文件位于根目录 LICENSE.txt。指南分别说明已保存模型回放、可选训练与独立数值对照。本次布局调整仅更新说明及受影响的校验清单。V1.0 程序、保存模型、示例输入和参考预测的文件内容均与原版一致。

### Documentation update / 说明更新

The guides distinguish model fitting tasks from baseline calculations, report all four solver settings and relate the original display examples to the revised paper. The application, model, archived displays and their expected outputs remain unchanged.

指南区分拟合任务与基线计算，列明四种求解设置，并说明存档展示与论文修订版的关系。应用程序、模型、原有图表程序及其预期输出均保持不变。
