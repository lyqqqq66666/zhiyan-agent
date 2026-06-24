# Social Science Regression Engine 

> **新闻数据社会科学量化分析中间件** | 专为文科/社科研究设计的动态分层回归分析引擎

## 1. 项目简介 

本模块 (`analysis_module`) 是一个封装了复杂统计学逻辑的后端中间件。它旨在为上层应用提供标准化的**动态分层回归分析**服务，支持自动化的模型选择、变量清洗及学术级结果输出。

**核心特性：**
* **全场景模型支持**：涵盖 **OLS (线性回归)**、**Logit/Probit (二元选择)**、**Poisson (计数模型)** 及 **Negative Binomial (负二项回归)**，满足连续、二元及计数数据的分析需求。
* **智能算法路由**：
    * `Auto` 模式：自动根据因变量分布特征（如是否连续、是否二元、是否计数）匹配最佳算法。
    * `Manual` 模式：支持专家强制指定特定算法（如针对过度离散数据指定负二项回归）。
* **自动化变量清洗**：内置类型推断，自动将分类变量（如“主题”）转换为 **虚拟变量 (Dummy Variables)**。
* **可视化配置生成**：原生输出 ECharts JSON 配置，支持显著性颜色标记（蓝/红/灰），实现前端“零代码”渲染。
---

## 2. 快速部署

### 2.1 环境依赖
请确保 Python 环境满足 `requirements.txt` 中的版本要求：
```bash
pip install -r requirements.txt
```
### 2.2 目录结构
```text
analysis_module/
├── regression_engine.py     # [Core] 核心回归引擎类
├── chart_generator.py       # [Tool] 本地静态图表生成工具 (调试/报告用)
├── main_test.py             # [Test] 接口调用测试脚本
├── requirements.txt         # [Env] 依赖库列表
└── README.md                # [Doc] 接口文档
```
## 3. API 调用指南
### 3.1 初始化引擎
```python
from regression_engine import SocialScienceRegression
import pandas as pd

# 1. 准备数据 DataFrame (需包含所有待分析字段)
# 建议：传入前进行基础清洗（如去除空值、异常值、单位换算）
df_master = pd.read_csv("your_data.csv")

# 2. 实例化引擎
engine = SocialScienceRegression(df_master)
```
### 3.2 执行回归分析
调用 run_hierarchical_analysis 方法执行计算。
```text
参数名,类型,必填,说明,示例
y_var,str,是,因变量列名,"""DataCount"""
step1_vars,list,是,第一步模型的核心变量,"[""ArticleLength""]"
step2_vars,list,否,第二步加入的控制变量,"[""SentimentScore"", ""Topic""]"
algorithm,str,否,"指定算法 (默认为 'auto')可选值：'auto', 'ols', 'logit', 'probit', 'poisson', 'nb' (负二项)",'nb'
use_robust_se,bool,否,是否启用稳健标准误 (N<100 建议 False),False
```
代码示例：
```python
# 示例 1：自动判断 (Auto)
results = engine.run_hierarchical_analysis(
    y_var='IsHighQuality',  # 二元变量
    step1_vars=['ArticleLength'],
    algorithm='auto'        # 引擎将自动选择 Logit
)

# 示例 2：强制指定负二项回归 (处理高方差计数数据)
results = engine.run_hierarchical_analysis(
    y_var='DataCount',      # 计数变量
    step1_vars=['ArticleLength'],
    step2_vars=['Topic'],
    algorithm='nb'          # 强制使用 Negative Binomial
)
```

### 3.3 生成图表配置
调用 get_echarts_options 方法，将回归结果转换为前端可用的 ECharts 配置。
```python
# 传入 run_hierarchical_analysis 的返回结果
chart_json = engine.get_echarts_options(results)
```
前端渲染逻辑：
```text
// 前端直接使用 echarts 实例渲染
myChart.setOption(chart_json);
```
## 4. 数据字典 
### 4.1 分析结果 
返回一个包含每一步模型结果的列表。
```json
[
  {
    "model_name": "Model 1",
    "model_type": "NegativeBinomial (负二项回归)", // 可能值: OLS, Logit, Probit, Poisson, NegativeBinomial
    "r2": 0.1107,                  // 拟合优度 (OLS为R², 其他模型为伪R²)
    "n_obs": 55,                   // 样本量
    "coefficients": [
      {
        "name": "ArticleLength",
        "coef": 0.0017,            // 回归系数
        "std_err": 0.0007,         // 标准误
        "p_value": 0.013,          // P值
        "significance": "**"       // 显著性星号 (* p<0.1, ** p<0.05, *** p<0.01)
      }
    ],
    "interpretations": [           // [AI解读] 根据模型类型智能生成结论
      "在控制其他变量后，【ArticleLength】每增加1个单位，【DataCount】的预期数量 (Count) 提高 0.17% (显著)。"
    ],
    "diagnostics": {               // 模型诊断信息
       "VIF": [{"var": "ArticleLength", "vif": 1.0}]
    },
    "reference_groups": {          // 分类变量的基准组
      "Topic": "交通出行"
    }
  }
]
```

### 4.2 错误处理
若分析失败（如矩阵奇异、数据不足），对应模型的 JSON 将包含 error 字段：
```json
{
  "model_name": "Model 2",
  "error": "LinAlgError: Singular matrix"
}
```
## 5. 开发注意事项 
数值溢出防护 (Numerical Overflow)现象：负二项/泊松回归中出现 overflow encountered in exp 警告，且结果异常。原因：计数模型涉及指数运算，若自变量数值过大（如字数=5000），会导致 $e^{5000}$ 溢出。解决方案：请在传入数据前进行单位换算。例如，将“字数”除以 1000，单位改为“千字”。关于样本量 (Sample Size)若样本量 $N < 100$ 且变量较多，务必设置 use_robust_se=False。否则可能导致标准误计算为 Infinity。分类变量处理前端无需进行 One-Hot 编码，只需传入原始中文列名（如 "Topic"），引擎会自动处理并识别基准组。