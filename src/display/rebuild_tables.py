"""Rebuild the manuscript table cells from approved source tables, plus titles, captions and notes.
Input consists of four archived records under data/. No original case directories are required.
The narrative rows and layout in tableitems are approved manuscript text, not regenerated study results.
"""
from pathlib import Path
import csv,html
from html import escape
D=Path(__file__).resolve().parent
folder=D/'data'
tb=st=D/'rebuilt_tables'
tb.mkdir(exist_ok=False)
pa={'neg':folder/'06_Negative13.csv'}
def gridwrite(f,items):
 with f.open('x',encoding='utf-8-sig',newline='')as g:csv.writer(g).writerows(items)
def rows(f):
 with f.open(encoding='utf-8-sig',newline='') as g:return list(csv.DictReader(g))
def dec(v,k=3,signed=False):
 n=float(v)
 return (('+' if signed and n>0 else '')+f'{n:.{k}f}').replace('-','−')
overall={r['object']:r for r in rows(folder/'03_Heldout_metrics.csv')}
byday={(r['object'],int(r['reference_day'])):r for r in rows(folder/'04_By_age.csv')}
days=sorted(d for p1,d in byday if p1=='SELECTOR')
families=['PLSR','ENET','SVR','RF','XGB','ANN']
sel={r['family']:r for r in rows(folder/'02_Family_minima.csv')}

figcap={
'Fig1':(
('Figure 1. From spectral measurements to a reusable regression model.', '图 1\u3000从光谱测量到可复用的回归模型。'),
('Python checks the inputs and records group assignments. R selects preprocessing and regression settings within training groups. The two validation designs are alternatives. If an accepted grouping basis or required group IDs are missing, fitting stops and the quality report remains available. The saved model can predict separately for unlabelled spectra. DPT and MZZ conversion takes place outside V1.0.', 'Python 核对输入并记录分组。R 在训练组内部选择预处理和回归设置。两种验证设计择一使用。若缺少可接受的分组依据或必要的组标识，保留质控报告并停止拟合。保存的模型可单独处理无标签光谱。DPT 与 MZZ 文件的转换在 V1.0 之外完成。'),
('The doctor command runs step 1, prepare runs steps 2–3, train runs steps 4–6 and predict runs step 7.', '图中第 1 步由 doctor 执行，第 2–3 步由 prepare 执行，第 4–6 步由 train 执行，第 7 步由 predict 执行。'),
),
'Fig2':(
('Figure 2. Age predictions from the selected ridge model for one later rearing batch.', '图 2\u3000获选岭回归模型对同一后续饲养批次的日龄预测。'),
('A. Each point represents one of 174 scored spectra. Age groups are equally spaced for display. Horizontal offsets separate overlapping points within groups. Point heights preserve the original predictions. Short lines mark reference ages and the dashed line marks the development mean (38.931 days). The solid line at zero marks the lower bound on elapsed time since emergence. Predictions were not truncated. Counts below the plot give group sizes and numbers of negative predictions. All 13 negative predictions contributed to the scores.', 'A. 每个点表示一条计分光谱，共 174 条。各日龄组等距显示，组内水平错开仅用于区分重叠点，纵坐标保留原值。短横线表示各组参考日龄，虚线表示开发集均值（38.931 天）。零值实线标示羽化后历时的下限，模型预测未截断。图下逐组列出样本数和负预测数。13 条负值全部参与计分。'),
('B. Positive mean errors indicate overestimation. Both panels exclude the 20 spectra with unresolved reference ages. We reconstructed ages from public records [1,11].', 'B. 平均误差为正表示高估。两个分图均不含参考日龄未决的 20 条光谱。日龄由公开记录重建 [1,10]。'),
('The plotting script generated both panels from stored predictions and age-specific summaries.', '绘图脚本根据已存预测及分日统计表生成两个分图。'),
),
}

def tableitems(L):
 def b(en,cn):return cn if L else en
 def tr(en,cn):return b(en,cn).split('|')
 tables={}
 def t(ID,cap,wdth,headers,body,foot,num=(),first=(),size=9.5,sub=None):
  assert all(len(s)==len(headers)==len(wdth)for s in body)
  data=[headers]+body
  assert abs(sum(wdth)-100)<0.001,(ID,sum(wdth))
  tables[ID]=dict(caption=cap,widths=wdth,rows=data,notes=foot,num=list(num),em=list(first),size=size,sub=sub)
 t('Table1',b('Table 1. How three workflows handle repeated spectra and grouped evaluation','表 1　三种工作流程对重复光谱和分组评价的处理'),
 [17,27,27,29],tr('Operation|chemotools with scikit-learn|nirs4all 0.6.1|InsectSpectra V1.0','环节|chemotools 配合 scikit-learn|nirs4all 0.6.1|InsectSpectra V1.0'),[
 tr('Define a group|The analyst can supply group IDs to a scikit-learn splitter [18].|The user can assign groups from a metadata column [9].|The user identifies the group and declares whether its basis is a source record or a verified code.','确定分组|分析者可向 scikit-learn 划分器传入组标识 [20]。|用户可根据元数据列指定组别 [9]。|用户提供组标识，并声明其依据是来源记录还是经核验的编码。'),
 tr('Missing evidence|An automatic stop for an unknown rearing source was not verified.|A check on the biological basis of group IDs was not verified.|Fitting stops without an accepted grouping basis or required group IDs. Preparation records remain available.','缺少依据|未核实能否在饲养来源不明时自动停训。|未核实是否检查组标识的生物学依据。|缺少认可的分组依据或必要的组标识时停止训练，保留准备记录。'),
 tr('Technical replicates|The pipeline example does not establish how replicate membership is checked [8].|The documented option fits individual spectra and aggregates predictions by sample [19].|The program verifies membership metadata and averages accepted spectra before fitting.','技术重复|所查流程示例未明确如何核对重复成员关系 [8]。|文档展示的选项以单条光谱训练，按样本汇总预测值 [22]。|核对重复成员的元数据，在拟合前对纳入的光谱取平均。'),
 tr('Validation|A pipeline fits its transformations on training data when used inside cross-validation [8,20].|The training guide shows grouped splitting. The user specifies the splitter and model [9].|Grouped holdout or nested validation. Each training split estimates its own transformation parameters.','验证|将处理流程放入交叉验证后，在各训练折内拟合变换 [8,21]。|训练指南展示了分组划分，用户指定划分器及模型 [9]。|支持按组留出或分组嵌套验证，在每个训练子集内估计所需变换参数。'),
 tr('Model reuse|A fitted pipeline can be saved and reloaded with joblib [21].|An exported .n4a bundle stores the processing chain and fitted objects [22].|The saved model includes the original grid and time definition. Prediction checks units and axis compatibility.','模型重用|可用 joblib 保存和重载拟合完成的流程 [19]。|导出的 .n4a 文件包含处理流程和拟合对象 [23]。|保存原始网格和时间定义。预测时检查单位与波数轴兼容性。')
 ],[b('We reviewed the documentation on 14 December 2026. The release record identifies chemotools 0.5.0 [23]. Its online examples [8,21] carry no version stamp. We compared documented features without benchmarking predictive performance on a common dataset or testing feature parity across releases.','文档核查日期为 2026 年 12 月 14 日。发行记录可定位到 chemotools 0.5.0 [18]。在线示例 [8,19] 未标版本。本表依据文档比较功能，未用同一数据集比较三种工作流程的预测性能，也未检验各版本的功能是否相同。'),
 b('Unverified means the cited material did not resolve the question. Averaging inputs before fitting and averaging predictions after fitting can give different results. For V1.0, see Table S1.','“未核实”表示所查资料不足以判断。拟合前平均光谱和拟合后平均预测值可能得到不同结果。V1.0 的证据见表 S1。')],size=10)
 main=[]
 for key in ['ENET','MEAN','PLSR','SVR','RF','XGB','ANN']:
  rr=overall[key];main.append([b('Ridge*','岭回归*') if key=='ENET' else b('Mean','均值')if key=='MEAN' else key]+[dec(rr[met],3,met=='bias') for met in ('rmse','mae','bias','r2','equal_time_rmse')]+[rr['negative']])
 t('Table2',b('Table 2. Prediction errors and the scope of the public tests','表 2　预测误差与公开数据的验证范围'),
 [17,13,13,14,13,17,13],tr('Model|RMSE|MAE|Bias|R²|Equal-age RMSE|Below zero, n','模型|RMSE|MAE|偏差|R²|日龄等权 RMSE|负值数'),main,[
 b('* SNV with ridge regression was selected in development. ENET_008 and SELECTOR refer to the same predictions. Each row uses the same 174 records from one later batch. Of 194 spectra, 20 with unresolved ages were predicted separately and excluded from scoring. All 13 negative ridge predictions (7.5%) were scored unchanged.','* 开发阶段选中 SNV 加岭回归。ENET_008 与 SELECTOR 对应同一组预测。各行使用同一后续批次的 174 条记录。194 条中另有 20 条日龄未决，仅单独预测。岭回归的 13 条负值（7.5%）全部按原值计分。'),
 b('Errors are in days. Bias is prediction minus reference, averaged over records. Equal-age RMSE is the square root of the mean of the nine age-specific mean squared errors. R² uses the mean reference age in the scored subset. The comparator predicts the development mean of 38.931 days. Family names and parameters are defined in Table S2.','误差单位为天。偏差为预测值减参考值后的平均值。日龄等权 RMSE 为九个日龄的均方误差等权平均后开平方。R² 以计分子集均值为参照。基线固定预测为开发集均值 38.931 天。家族名称与参数见表 S2。')],range(1,7),[1],size=9.4,sub=b('A. V1.0 on Culex pipiens, with one later batch held out [1,11]','A. V1.0 尖音库蚊案例，整批留出后续数据 [1,10]'))
 t('Table2B','',[22,30,48],tr('Test|Unit and input|Evidence and limit','验证项目|单位与输入|证据与限制'),[
 tr('V1.0 by age|9 ages, 6–38 scored observations per age|Ridge had lower RMSE than the mean at 5 of 9 ages. The second age class retained BR1 only (Table S3).','V1.0 逐日评价|9 个日龄，各 6–38 条计分记录|岭回归在 9 个日龄中有 5 个 RMSE 低于均值。第二龄档仅保留 BR1（表 S3）。'),
 tr('RC1 site test|40 spectra at 2 sites for development, 20 at 1 site held out [3,13]|RMSE in days was 4.24354 for SVR, 4.88476 for PLSR and 4.24264 for the mean. Neither model improved on the mean.','RC1 站点留出|2 站 40 条开发，另 1 站 20 条留出 [3,12]|SVR、PLSR、均值的 RMSE 分别为 4.24354、4.88476、4.24264 天。两种模型均未优于均值。'),
 tr('RC1 preparation|We included 40, 2,084 and 703 spectra from three archives (Table S1).|Source evidence was insufficient for grouped fitting. No predictive scores were obtained (Table S1).','RC1 数据准备|三套资料本次分别纳入 40、2,084 和 703 条光谱|来源依据不足以开展分组拟合，未产生预测成绩（表 S1）。'),
 tr('Synthetic tests|Constructed inputs and invalid interface calls|Tests covered time conversion, repeats, nested splits and rejection of incompatible inputs (Table S5).','模拟测试|构造输入与不合规接口调用|核查时间换算、重复汇总、嵌套划分与异常输入拒收（表 S5）。')],[],size=9.45,sub=b('B. What the individual tests establish','B. 各项测试可支持的结论'))
 t('TableS1',b('Table S1. Software functions and the evidence supporting them','表 S1　软件功能与验证证据'),[17,24,25,34],tr('Function and version|Input and output|Test or data|Evidence location and limit','功能及版本|输入与输出|数据或用例|证据位置与限制'),[
 tr('Environment and input (V1.0)|Dependency list, matrix and axis to version report and checked spectra|Culex [1,11]. All 3,088,800 absorbances matched after reversing the grid.|doctor and prepare. The SPA reader is limited to a primary-spectrum layout. No public SPA measurement was tested.','环境与输入（V1.0）|依赖清单、矩阵与波数轴生成环境报告和核对后的光谱|尖音库蚊 [1,10]。反转谱轴后 3,088,800 个吸光度值均对应。|doctor、prepare。SPA 限定为特定主谱结构，缺少公开 SPA 实测。'),
 tr('Identity and quality (RC1)|Matrices to aligned observations and status records. DPT conversion was external.|40 An. arabiensis [2,10], 2,084 An. funestus [14,15], 703 Ae. albopictus [16,17]|Preparation logs. DPT conversion was external. We retained original row IDs and existing partitions. Shared rearing sources remained unclear, so fitting stopped.','身份与质控（RC1）|由矩阵输入生成对齐的观测及状态记录（DPT 先在外部转换）|阿拉伯按蚊 40 条 [2,13]，An. funestus 2,084 条 [14,15]，白纹伊蚊 703 条 [16,17]|准备日志。DPT 在外部转换。保留原行标识及已有分区，但本次评价所需的共同饲养来源未明确，均未拟合。'),
 tr('Time and repeats (RC1)|Times and member IDs to elapsed time and one mean spectrum per observation|10 irregularly spaced ages [2,10] and 6 ages one week apart [16,17]. Synthetic tests used 1–4 spectra per observation.|Time and membership records. Constructed tests verified conversion between hours and days and preservation of existing means.','时间与重复（RC1）|时间与成员标识转换为历时及每次观测的均值谱|10 个不等间隔日龄 [2,13]，6 个相隔一周的日龄 [16,17]。模拟测试中，每个观测含 1–4 条光谱。|时间与成员记录。模拟输入验证小时和天的换算及原有均值保留。'),
 tr('Grouping (V1.0 and RC1)|Group IDs to separate development and assessment indices|Three Culex cohorts and one later batch [1,11]. RC1 held out one site [3,13].|Group indices and Table 2. The nested design has synthetic evidence. Group checks cannot detect undocumented links.','分组验证（V1.0 和 RC1）|组标识生成开发与评价索引|库蚊三个开发队列和一个后续批次 [1,10]。RC1 整站留出 [3,12]。|分组索引与表 2。嵌套设计为模拟验证。未记录的同源关系无法由分组检查识别。'),
 tr('Spectral processing (V1.0)|Original absorbance and grid to 449 spectral features|Raw, SNV or an 11-point second derivative followed by SNV|Table S2 and spectra.R. The 21-point option was available but unused in this example.','预处理（V1.0）|原始吸光度与网格转换为 449 个光谱特征|原谱、SNV 或 11 点二阶导数后接 SNV|表 S2 及 spectra.R。可用的 21 点方案未在本例启用。'),
 tr('Training and scoring (V1.0)|81 candidates to one selected model and a separate mean baseline|243 inner fits (81 configurations × 3 folds). Of 7 entries for the full development set, 6 are model refits and 1 is the mean baseline.|Tables 2 and S2–S3. The selection score is internal. Only 174 records contributed to the later scores.','训练与评价（V1.0）|81 个候选中选出一个模型，均值单列为基线|内折拟合记录共 243 条（81 个配置 × 3 折）。全开发集的 7 条记录包括 6 个入选配置的重拟合和 1 次均值基线计算。|表 2、S2–S3。选模分数为内部结果，后续计分限 174 条。'),
 tr('Save and predict (V1.0)|Saved model and unlabelled spectra to raw predictions and range flags|174 scored and 20 prediction-only records in separate runs|Tables S4–S5. V1.0 flags values outside the training range and retains the raw predictions.','保存与预测（V1.0）|模型与无标签谱生成原始预测及范围标记|174 条计分与 20 条仅预测分别回放|表 S4–S5。V1.0 标记超出训练范围的数值，保留原始预测。')
 ],[b('RC1 is an earlier release candidate. Its 17 application modules match V1.0. The 48 Culex spectra used in an earlier pilot are part of the development set. The tests across studies assess functionality. We did not pool estimates of predictive accuracy.','RC1 为较早的候选发布版，17 个应用模块与 V1.0 相同。早期试用的 48 条尖音库蚊光谱已包含在开发集中。跨研究证据用于评价功能，不合并计算预测精度。'),
 b('The dataset-specific conversion and reconstruction of reference ages took place outside the application. The 20 disputed labels were set aside before fitting. For source data and citations, see the article references.','不同数据的格式转换和参考日龄重建在软件外完成。20 条有争议的标签已在拟合前分离。数据出处及引文编号沿用正文。'),b('The independent result_check 0.1.0 utility adds a negative-duration flag for elapsed time only. It leaves V1.0 predictions and scores unchanged.','独立工具 result_check 0.1.0 仅对历时目标另标负值，不改变 V1.0 的预测或评分。')],size=9.5)
 parchoices=[
 ('Components 1, 3, 5','成分数 1、3、5','5'),
 ('α ∈ {0, 0.75}, λ ∈ {0.1, 0.01}','α 取 0 或 0.75，λ 取 0.1 或 0.01','α = 0, λ = 0.01'),
 ('C ∈ {1, 10}, γ ∈ {0.1/p, 1/p}, ε ∈ {0.3, 0.1} d','C 取 1 或 10，γ 取 0.1/p 或 1/p，ε 取 0.3 或 0.1 天','C = 10, γ = 1/p, ε = 0.1 d'),
 ('500 trees, mtry 21 or 42, node size 12 or 5','500 棵树，mtry 取 21 或 42，节点最小样本数 12 或 5','500, 42, 12'),
 ('Depth 2 or 4, rounds 50 or 150, η = 0.1','树深 2 或 4，轮数 50 或 150，η = 0.1','4, 150, 0.1'),
 ('3 or 5 PCs, 3 hidden units, decay 0.1 or 0.01','3 或 5 个主成分，3 个隐层单元，衰减 0.1 或 0.01','3, 3, 0.1')]
 ps=[]
 for rank,key in enumerate(families):
  row=sel[key];g1,g2,val=parchoices[rank]
  ps.append([key,b(g1,g2),row['eligible_n'],row['winner']+'\n'+('D2 + SNV'if row['prep']=='D2_11_SNV' else row['prep']),val.replace(' d',' 天') if L else val,dec(row['OOF_RMSE'])])
 t('TableS2',b('Table S2. Development grid and within-family choices in V1.0','表 S2　V1.0 开发阶段的候选网格与各家族入选配置'),[11,27,7,19,20,16],tr('Family|Values tested|n|ID and input|Selected values|OOF RMSE (days)','家族|候选参数|数目|编号与输入|入选参数|折外 RMSE（天）'),ps,[
 b('The six rows follow the prespecified family order. PLSR denotes partial least squares regression, ENET elastic net, SVR support vector regression with a radial kernel, RF random forest, XGB gradient-boosted trees and ANN a shallow neural network. The selected values follow the same order as the tested values.','六行依照预设家族顺序排列。PLSR、ENET、SVR、RF、XGB 和 ANN 依次为偏最小二乘回归、弹性网络、径向基核支持向量回归、随机森林、梯度提升树和浅层神经网络。入选参数按候选参数的列示顺序给出。'),
 b('We tested each parameter combination with three input representations. RAW retained the original absorbances in the chosen interval. SNV standardised each spectrum after cropping. D2 + SNV applied an 11-point cubic Savitzky–Golay second derivative across the full 1,800-point axis, then cropped and standardised each spectrum. All three retained p = 449 points (902–1,798 cm⁻¹). Derivatives at the interval edges use adjacent points outside the interval. For ANN, principal components were fitted within the training fold. All three prespecified initialisations had to succeed.','每个参数组合分别搭配三种输入。RAW 直接截取原始吸光度，SNV 在截取后逐谱标准化，D2 + SNV 先在完整的 1,800 点谱轴上用 11 点窗口和三阶多项式计算 Savitzky–Golay 二阶导数，再截取并逐谱标准化。三种输入均保留 p = 449 个点（902–1,798 cm⁻¹）。区间边缘的导数计算会用到区间外的相邻谱点。ANN 在训练折内拟合主成分，三次预设初始化均须成功。'),
 b('The three validation folds held out cohorts R3, R1 and R2 in turn (509, 511 and 502 records). Each candidate generated one out-of-fold (OOF) prediction per development record. We pooled all 1,522 predictions and weighted observations equally for RMSE. The 81 configurations produced 123,282 OOF predictions. The separate mean baseline was ineligible for selection.','三折验证依次留出 R3、R1 和 R2 三个完整队列，分别含 509、511 和 502 条记录。每个候选配置对每条开发记录产生一次折外（OOF）预测。合并三折的 1,522 条预测后，按观测等权计算 RMSE。81 个候选配置共产生 123,282 条折外预测。均值基线单列，不参与选模。'),
 b('Within each family, candidates differing from the minimum RMSE by at most 10⁻¹² × max(1, |minimum family RMSE|) were treated as tied. The lowest prespecified priority rank broke ties. Multiplying the lowest unrounded RMSE among the six winners by 1.01 gave a threshold of 14.759 days. The first family in priority order at or below this threshold was selected. Only ENET_008 qualified. With α = 0 this is ridge regression [12]. We prespecified the 1% tolerance and excluded the later batch from selection.','各家族内，RMSE 与族内最低值之差不超过 10⁻¹² × max(1, |族内最低 RMSE|) 的候选视为数值并列，取预设优先序号最小者。将六个入选配置中最低的未舍入 RMSE 乘以 1.01，得到家族间选择上限 14.759 天。按预设家族顺序选择首个不超过该上限的配置。本例仅 ENET_008 满足条件，α = 0 对应岭回归 [11]。1% 为预设决策容差，后续批次未参与选择。')],num=[2,5],first=[2],size=9.25)
 sd=[]
 for day0 in days:
  y=byday['SELECTOR',day0];m=byday['MEAN',day0]
  assert y['n']==m['n'] and not y['r2']and not m['r2']
  sd.append([str(day0),y['n']]+[dec(line[v],signed=v=='bias') for line in (y,m)for v in ('rmse','mae','bias')]+[y['negative']])
 assert sum(int(x[1]) for x in sd)==174
 assert [int(x[0]) for x in sd if float(x[2])<float(x[5])]==[2,11,22,57,66]
 t('TableS3',b('Table S3. Errors by reference age in the later batch','表 S3　后续批次按参考日龄分列的预测误差'),[9,6,12,11,11,12,12,11,16],tr('Age|n|Ridge RMSE|Ridge MAE|Ridge bias|Mean RMSE|Mean MAE|Mean bias|Negative ridge, n','日龄|n|岭回归 RMSE|岭回归 MAE|岭回归 偏差|均值 RMSE|均值 MAE|均值 偏差|岭回归 负值数'),sd,[
 b('Ages and errors are in days. V1.0 scored 98 BR1 and 76 BR2 records from the same later batch. Only age 33 days occurred under both source codes. Both predictors used the same records, retaining negative predictions. The 20 BR2 records labelled 016D lacked usable reference ages and are excluded here.','日龄及误差以天为单位。V1.0 计分记录来自同一后续批次，来源码为 BR1 的有 98 条，BR2 的有 76 条。两个来源码的计分日龄仅在 33 日龄重叠。两种预测使用同一批记录，保留负预测。BR2 中标为 016D 的 20 条记录没有可采信的参考日龄，未列入本表。'),
 b('RMSE is the root mean squared error. MAE is the mean absolute error. Bias is the average of predicted minus reference age. For a constant predictor at a single age, RMSE and MAE both equal the magnitude of bias. Within-age R² is undefined because reference ages do not vary within a row.','RMSE 为均方根误差，MAE 为平均绝对误差，偏差为预测值减参考日龄的平均值。对同一日龄给出常数预测时，RMSE 和 MAE 均等于偏差的绝对值。每行参考日龄相同，因此组内 R² 无定义。'),
 b('Ridge had lower RMSE than the development mean at ages 2, 11, 22, 57 and 66 days. The overall RMSE in Table 2 weights observations equally. The equal-age result gives the nine age groups the same weight before taking the square root. These rows describe a single batch.','在 2、11、22、57、66 日龄，岭回归的 RMSE 低于开发集均值基线。表 2 总体 RMSE 对每条观测等权。日龄等权结果在开平方前对九个日龄组等权。各行均描述同一个批次。')],range(9),size=9.3)
 neg=[]
 for r in sorted(rows(pa['neg']),key=lambda x:int(x['csv_line'])):
  assert r['source']=='BR1' and all(r[x]=='True' for x in ['sign_same','negative','outside_training_range','score_as_is'])
  mag=max(abs(float(r[t]))for t in ['batch_delta','reverse_delta','single_delta'])
  neg.append(['BR1',r['csv_line'],r['reference_day'],dec(r['prediction_raw']),dec(float(r['prediction_raw'])-float(r['reference_day'])),format(mag,'.2e').replace('e-','e−') if mag else '0'])
 t('TableS4',b('Table S4. Negative predictions retained in the analysis','表 S4　纳入计分的负日龄预测'),[12,14,16,18,16,24],tr('Source|CSV line|Age|Prediction|Error|Max. reload difference','来源|CSV 行号|参考日龄|预测值|有符号误差|最大重载差值'),neg,[
 b('The source identifier and line number in Unseen_8AC.csv identify each record, counting the header as line 1. Reference age, prediction, signed error (prediction minus reference) and maximum reload difference are in days. The last column gives the largest absolute difference from the stored prediction across batch, reversed and single-record input. All 13 predictions remained negative in all three replays. Scoring used unrounded values.','来源码与 Unseen_8AC.csv 的行号共同定位每条记录，表头计为第 1 行。参考日龄、预测值、有符号误差和最大重载差值均以天为单位。有符号误差为预测值减参考日龄。对每条记录，分别计算整批、反序和单条预测与存档值的绝对差，将三者中的最大值列入末列。三种回放中，这 13 条预测均为负值。计分使用未舍入的原值。'),
 b('There were 9 negative estimates among 18 records at age 2 and 4 among 21 at age 23. These 13 of 174 predictions (7.5%) were the only predictions from the selected model outside the 1–79 day training range in the scored sample. The model has no lower bound. Negative values have no biological interpretation as ages.','2 日龄 18 条中有 9 条负值，23 日龄 21 条中有 4 条。计分样本中，获选模型超出 1–79 天训练范围的只有这 13 条（13/174，7.5%）。模型未设下限，负值不能解释为生物学日龄。'),
 b('Among the 174 scored predictions from the selected ridge model, these 13 accounted for 24.81% of the sum of squared errors and 13.46% of the sum of absolute errors. These post hoc shares cannot establish how a lower bound would affect performance in a new batch. The same configuration produced 17 negative OOF predictions among the 1,522 development records. These 17 are excluded here.','在获选岭回归模型的 174 条计分记录中，这 13 条记录占平方误差总和的 24.81% 和绝对误差总和的 13.46%。该事后统计不能用于推断设置预测下限后模型在新批次中的表现。同一配置在开发集 1,522 条折外预测中产生的 17 条负值不计入本表。')],range(1,6),size=9.7)
 t('TableS5',b('Table S5. Numerical checks and tests of input handling','表 S5　数值核对与输入处理测试'),[25,39,36],tr('Check|Material and comparison|Observed result','核查项目|材料与比较方法|核查结果'),[
 tr('Grid and values|Reversed the source grid for 1,716 spectra with 1,800 points each.|All 3,088,800 absorbances matched.','网格与数值|按反向网格核对 1,716 条原始光谱，每条 1,800 点。|3,088,800 个吸光度值全部吻合。'),
 tr('Model selection|Checked the three group splits and 123,282 stored predictions across 81 candidates.|One out-of-fold value per observation and candidate. The same rule recovered ENET_008.','模型选择|核对三折分组与 81 个候选的 123,282 条存档预测。|每个候选对每条观测各有一个折外值。按原规则选中 ENET_008。'),
 tr('Held-out scores|For 8 outputs including SELECTOR, we checked 8 overall values and 5 per age for 9 ages, totalling 424 values including counts. All 72 age-specific R² values were undefined.|Maximum absolute difference for numeric entries < 6.8 × 10⁻¹⁴.','留出指标|核对 8 个输出项（含选择器），每项含 8 个总体数值和 9 组逐日数值（每组 5 个），共 424 个（含计数）。另核实 72 个逐日 R² 均无定义。|数值条目的最大绝对差小于 6.8 × 10⁻¹⁴。'),
 tr('Ridge coefficients|In Python, we retained 449 points and applied SNV per spectrum. With fixed ridge coefficients, we computed 174 predictions using stored means and scales and again using those recomputed from development data.|Maximum absolute difference < 4.34 × 10⁻¹³ days in both checks.','岭回归系数|在 Python 中截取 449 个谱点并逐谱执行 SNV。固定岭回归系数，分别用存档和从开发集复算的均值及尺度计算 174 条预测。|两种核对方式的最大绝对差均小于 4.34 × 10⁻¹³ 天。'),
 tr('Model reload|Matched 174 predictions by ID after batch, reversed and single-record calls.|Maximum absolute difference < 5 × 10⁻¹⁴ days. All 13 negative signs were retained.','模型重载|整批、反序、单条预测后按标识匹配 174 条结果。|最大绝对差小于 5 × 10⁻¹⁴ 天，13 条负值的符号均保留。'),
 tr('Prediction only|BR2 records labelled 016D in Unseen_8AC.csv, lines 100–119 (header = line 1), were supplied separately without labels.|All 20 matched the stored values exactly. No reference ages or errors were assigned.','仅预测|Unseen_8AC.csv 第 100–119 行（表头计作第 1 行）的 BR2 记录标为 016D，单独作无标签输入。|20 条预测与存档值完全相同。未指定参考日龄或计算误差。'),
 tr('PLSR control|Refitted PLSR_001 (RAW, one component) in fold 1 with the same R package (pls).|Across 509 predictions, maximum absolute difference < 5 × 10⁻¹⁴ days.','PLSR 对照|在第一折用同一 R 包（pls）重拟合 PLSR_001（RAW，1 个成分）。|509 条预测的最大绝对差小于 5 × 10⁻¹⁴ 天。'),
 tr('Site test (RC1)|Reloaded the selected model for 20 held-out site records.|Maximum absolute difference < 6 × 10⁻¹⁵ days. Neither model beat the mean on RMSE.','站点测试（RC1）|重载获选模型，对留出站点 20 条记录预测。|最大绝对差小于 6 × 10⁻¹⁵ 天。两种模型的 RMSE 均未低于基线。'),
 tr('Constructed inputs|RC1 tested hours to days, 1–4 spectra per observation and nested grouping. V1.0 tested a target column and a 0.5 cm⁻¹ grid shift.|The example completed the specified operations. Both invalid prediction inputs were rejected.','构造输入|RC1 检查小时换算至天、每个观测 1–4 条光谱及嵌套分组。V1.0 检查目标列和 0.5 cm⁻¹ 网格偏移。|示例完成指定操作。两类不合规预测输入均被拒收。'),
 tr('Isolated replay|Rebuilt both input tables on the same computer and reloaded the saved ridge model.|All 174 scored and 20 unscored predictions matched the earlier batch replay exactly.','隔离环境回放|在同一台计算机重建两张输入表，重载岭回归模型。|174 条计分预测及 20 条仅预测结果均与先前整批回放完全一致。')
 ],[b('The first seven checks used the original environment. In the isolated environment we retrained only the synthetic example. For the Culex example, we reused the fitted coefficients without repeating the search. Agreement supports computational reproducibility. Accuracy in a new population remains unknown.','前七项核对使用原环境。隔离环境仅重训模拟示例。库蚊主例沿用已拟合系数，未重复搜索。结果一致支持计算可复现，不能证明在新种群中的预测精度。'),b('The companion utility passed 27 tests and retained all 13 negative predictions. Colour rendering differed in the synthetic diagnostic plot. At the time of the test, both regenerated manuscript figures matched the original files byte for byte.','配套工具通过 27 项测试，保留全部 13 条负预测。模拟诊断图的颜色渲染有差异，两幅论文图均与原文件逐字节一致。')],size=9.45)
 return tables
tables=[tableitems(0),tableitems(1)]
def tf(id1,lang):return (st if id1.startswith('TableS')else tb)/(id1+('_ZH.csv'if lang else '_EN.csv'))
if __name__=='__main__':
 for lang,dt in enumerate(tables):
  for id1,info in dt.items():
   gridwrite(tf(id1,lang),info['rows'])
 print([(k,len(t['rows']))for k,t in tables[0].items()])
 print('days',days, 'n',sum(int(byday['SELECTOR',x]['n']) for x in days))


def notes(L):
 dt={}
 for k,g in figcap.items():
  for i,s in enumerate(g,1):dt['Fig2-Source' if (k,i)==('Fig2',4) else k+'-'+str(i)]=s[L]
 for k,x in tables[L].items():
  if x['caption']:dt[k+'-caption']=x['caption']
  if x['sub']:dt[k+'-sub']=x['sub']
  for j,note in enumerate(x['notes'],1):dt[k+'-N'+str(j)]=note
 return dt
en=notes(0);cn=notes(1)
assert list(en)==list(cn)
gridwrite(tb/'captions.csv',[['ID','中文核稿','English manuscript']]+[[k,cn[k],en[k]]for k in en])
for L,d in enumerate(tables):
 title=['InsectSpectra · Figures and tables','InsectSpectra · 图表与说明'][L]
 markup=['<!doctype html><html lang="'+['en','zh-CN'][L]+'"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>'+title+'</title><style>body{margin:2em auto;max-width:1150px;padding:0 4%;font:16px/1.55 Georgia,"Microsoft YaHei",serif;color:#173448}h1,h2,h3{font-family:Arial,"Microsoft YaHei",sans-serif}h2{font-size:1.3rem;margin-top:2em}h3{font-size:1.03rem}table{border-collapse:collapse;border-top:2px solid #152d40;border-bottom:2px solid #152d40;width:100%;font-size:0.93em}th{border-bottom:1px solid #152d40;text-align:left}td,th{padding:6px 9px;vertical-align:top;white-space:pre-line}div{overflow:auto}p{font-size:.92em;margin:.55em 0}img{display:block;width:84%;max-width:795px;margin:auto}section{break-before:page}tr{break-inside:avoid}</style><body><h1>'+title+'</h1>']
 for k,fig in enumerate(['Fig1_Workflow','Fig2_Age_predictions'],1):
  g=figcap['Fig'+str(k)]
  if not (D/"rebuilt"/(fig+".png")).is_file():
   markup+=["<section><p>"+["Run display to include images.","执行 display 可同时生成图件。"][L]+"</p>"]+["<p>"+escape(line[L])+"</p>"for line in g]+["</section>"]
   continue
  markup+=['<section><img alt="'+escape(g[0][L])+'" src="../rebuilt/'+fig+'.png">']+['<p>'+escape(line[L])+'</p>'for line in g]+['</section>']
 for key,t in d.items():
  if t['caption']:markup+=['<h2>'+escape(t['caption'])+'</h2>']
  if t['sub']:markup+=['<h3>'+escape(t['sub'])+'</h3>']
  markup+=['<div><table><thead><tr>'+''.join('<th>'+escape(str(c))+'</th>'for c in t['rows'][0])+'</tr></thead><tbody>']
  markup+=['<tr>'+''.join('<td>'+escape(str(c))+'</td>'for c in r)+'</tr>'for r in t['rows'][1:]]
  markup+=['</tbody></table></div>']+['<p>'+escape(s)+'</p>'for s in t['notes']]
 (tb/('Tables_'+['EN','ZH'][L]+'.html')).write_text('\n'.join(markup+['</body></html>']),encoding='utf-8')
