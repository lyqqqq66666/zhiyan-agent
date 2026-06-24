# regression_analysis_service.py
# 修复记录：
# - 2026-03-14: 使用线程池执行CPU密集型操作，解决阻塞问题
import json
import pandas as pd
from datetime import datetime
from sqlalchemy.orm import Session
from models.models import RegressionAnalysis, KnowledgeBase, KnowledgeItem as KnowledgeItemModel
from regression_analysis.regression_engine import SocialScienceRegression
from regression_analysis.chart_generator import SocialScienceVisualizerPro
import statsmodels.api as sm

# 导入异步执行器
from utils.async_executor import run_in_cpu_thread

async def perform_regression_analysis(
    user_id: int,
    knowledge_base_id: int,
    y_var: str,
    x_vars: list,
    algorithm: str,
    db: Session
) -> RegressionAnalysis:
    """
    执行回归分析
    
    Args:
        user_id: 用户ID
        knowledge_base_id: 知识库ID
        y_var: 因变量
        x_vars: 自变量列表
        algorithm: 回归算法
        db: 数据库会话
    
    Returns:
        RegressionAnalysis: 回归分析结果对象
    """
    # 验证知识库是否存在且属于用户
    knowledge_base = db.query(KnowledgeBase).filter(
        KnowledgeBase.knowledge_base_id == knowledge_base_id,
        KnowledgeBase.user_id == user_id
    ).first()
    
    if not knowledge_base:
        raise ValueError(f"知识库 {knowledge_base_id} 不存在或不属于用户 {user_id}")
    
    # 获取知识库中的所有条目
    knowledge_items = db.query(KnowledgeItemModel).filter(
        KnowledgeItemModel.knowledge_base_id == knowledge_base_id
    ).all()
    
    if not knowledge_items:
        raise ValueError(f"知识库 {knowledge_base_id} 中没有条目")
    
    # 构建数据集
    data = []
    for item in knowledge_items:
        # 从条目中提取特征
        item_data = {
            'item_id': item.item_id,
            'title': item.title,
            'content': item.content,
            'clean_content': item.clean_content,
            'source_type': item.source_type,
            'source_url': item.source_url,
            'source_title': item.source_title,
            'source_publisher': item.source_publisher,
            'source_date': item.source_date,
            'file_name': item.file_name,
            'file_size': item.file_size,
            'file_type': item.file_type,
            'news_id': item.news_id,
            'external_content_id': item.external_content_id,
            'created_at': item.created_at,
            'updated_at': item.updated_at
        }
        
        # 计算文本特征
        content = item.clean_content or item.content or ""
        item_data['content_length'] = len(content)
        item_data['word_count'] = len(content.split())
        
        data.append(item_data)
    
    # 创建DataFrame
    df = pd.DataFrame(data)
    
    # 定义在线程池中执行的CPU密集型函数
    def do_regression_analysis():
        """在线程池中执行的同步回归分析"""
        # 初始化回归引擎
        regression_engine = SocialScienceRegression(df)
        
        # 执行回归分析
        analysis_results = regression_engine.run_hierarchical_analysis(
            y_var=y_var,
            step1_vars=x_vars,
            algorithm=algorithm
        )
        
        if not analysis_results:
            raise ValueError("回归分析失败: 没有生成任何模型结果")
        
        # 获取最终模型结果
        final_model = analysis_results[-1]
        
        # 检查是否有错误
        if "error" in final_model:
            raise ValueError(f"回归分析失败: {final_model['error']}")
        
        # 初始化可视化器
        visualizer = SocialScienceVisualizerPro(df)
        
        # 生成各种图表数据
        coefficient_chart_data = regression_engine.get_echarts_options(analysis_results)
        
        # 生成稳健性对比图数据
        robustness_chart_data = {}
        try:
            if x_vars:
                simple_model, _, _, _ = visualizer.fit_model(y_var, [x_vars[0]])
                complex_model, _, _, _ = visualizer.fit_model(y_var, x_vars)
                robustness_chart_data = generate_robustness_chart_data(simple_model, complex_model, x_vars[0])
        except Exception as e:
            print(f"生成稳健性对比图失败: {e}")
        
        # 生成边际效应图数据
        marginal_chart_data = {}
        try:
            if x_vars:
                model, _, _, _ = visualizer.fit_model(y_var, x_vars)
                marginal_chart_data = generate_marginal_chart_data(model, x_vars[0], df)
        except Exception as e:
            print(f"生成边际效应图失败: {e}")
        
        # 生成Cook's Distance图数据
        cooks_chart_data = {}
        try:
            model, _, _, _ = visualizer.fit_model(y_var, x_vars)
            cooks_chart_data = generate_cooks_chart_data(model)
        except Exception as e:
            print(f"生成Cook's Distance图失败: {e}")
        
        # 生成残差诊断图数据
        residual_chart_data = {}
        try:
            model, _, _, _ = visualizer.fit_model(y_var, x_vars)
            residual_chart_data = generate_residual_chart_data(model)
        except Exception as e:
            print(f"生成残差诊断图失败: {e}")
        
        return final_model, coefficient_chart_data, robustness_chart_data, marginal_chart_data, cooks_chart_data, residual_chart_data
    
    # 在线程池中执行CPU密集型分析，不阻塞主事件循环
    final_model, coefficient_chart_data, robustness_chart_data, marginal_chart_data, cooks_chart_data, residual_chart_data = await run_in_cpu_thread(
        do_regression_analysis
    )
    
    # 创建回归分析结果记录
    regression_analysis = RegressionAnalysis(
        user_id=user_id,
        knowledge_base_id=knowledge_base_id,
        y_var=y_var,
        x_vars=json.dumps(x_vars),
        algorithm=algorithm,
        model_type=final_model['model_type'],
        r2=final_model['r2'],
        n_obs=final_model['n_obs'],
        interpretations=json.dumps(final_model['interpretations']),
        coefficient_chart_data=json.dumps(coefficient_chart_data) if coefficient_chart_data else None,
        robustness_chart_data=json.dumps(robustness_chart_data) if robustness_chart_data else None,
        marginal_chart_data=json.dumps(marginal_chart_data) if marginal_chart_data else None,
        cooks_chart_data=json.dumps(cooks_chart_data) if cooks_chart_data else None,
        residual_chart_data=json.dumps(residual_chart_data) if residual_chart_data else None,
        status="completed",
        completed_at=datetime.now()
    )
    
    # 保存到数据库
    db.add(regression_analysis)
    db.commit()
    db.refresh(regression_analysis)
    
    return regression_analysis

def generate_robustness_chart_data(model1, model2, focus_var):
    """
    生成稳健性对比图的ECharts数据
    
    Args:
        model1: 简单模型
        model2: 复杂模型
        focus_var: 关注的变量
    
    Returns:
        dict: ECharts配置数据
    """
    try:
        coef1, err1 = model1.params[focus_var], model1.bse[focus_var]
        coef2, err2 = model2.params[focus_var], model2.bse[focus_var]
        r2_1, n_1 = model1.rsquared, int(model1.nobs)
        r2_2, n_2 = model2.rsquared, int(model2.nobs)
    except:
        return {}
    
    return {
        "title": {
            "text": "稳健性对比",
            "left": "center"
        },
        "tooltip": {
            "trigger": "axis",
            "axisPointer": {
                "type": "shadow"
            },
            "formatter": "function(params) {\n                let result = params[0].name + '<br/>';\n                params.forEach(function(item) {\n                    result += item.marker + item.seriesName + ': ' + item.value.toFixed(4) + '<br/>';\n                });\n                return result;\n            }"
        },
        "legend": {
            "data": ["系数值"],
            "bottom": 0
        },
        "grid": {
            "left": "3%",
            "right": "4%",
            "bottom": "15%",
            "containLabel": True
        },
        "xAxis": {
            "type": "category",
            "data": [f"模型1<br/>R²: {r2_1:.3f}<br/>N: {n_1}", f"模型2<br/>R²: {r2_2:.3f}<br/>N: {n_2}"],
            "axisLabel": {
                "interval": 0,
                "rotate": 0
            }
        },
        "yAxis": {
            "type": "value",
            "name": "系数值"
        },
        "series": [
            {
                "name": "系数值",
                "type": "bar",
                "data": [
                    {
                        "value": coef1,
                        "itemStyle": {
                            "color": "#5470C6"
                        }
                    },
                    {
                        "value": coef2,
                        "itemStyle": {
                            "color": "#91CC75"
                        }
                    }
                ],
                "errorBar": {
                    "show": True,
                    "data": [
                        {
                            "value": err1 * 1.96
                        },
                        {
                            "value": err2 * 1.96
                        }
                    ],
                    "itemStyle": {
                        "color": "#999"
                    }
                }
            }
        ]
    }

def generate_marginal_chart_data(model, focus_var, df):
    """
    生成边际效应图的ECharts数据
    
    Args:
        model: 回归模型
        focus_var: 关注的变量
        df: 数据集
    
    Returns:
        dict: ECharts配置数据
    """
    try:
        # 计算边际效应
        x_range = pd.Series(range(int(df[focus_var].min()), int(df[focus_var].max()) + 1))
        design_cols = model.model.exog_names
        X_design = pd.DataFrame(0, index=range(len(x_range)), columns=design_cols)
        
        if 'const' in design_cols:
            X_design['const'] = 1.0
        train_X_data = pd.DataFrame(model.model.exog, columns=design_cols)
        mean_series = train_X_data.mean()
        for col in design_cols:
            X_design[col] = mean_series[col]
        if focus_var in X_design.columns:
            X_design[focus_var] = x_range
        
        predictions = model.get_prediction(X_design)
        pred_summary = predictions.summary_frame(alpha=0.05)
        
        return {
            "title": {
                "text": f"边际效应: {focus_var}",
                "left": "center"
            },
            "tooltip": {
                "trigger": "axis"
            },
            "legend": {
                "data": ["预测值", "95%置信区间"],
                "bottom": 0
            },
            "grid": {
                "left": "3%",
                "right": "4%",
                "bottom": "15%",
                "containLabel": True
            },
            "xAxis": {
                "type": "value",
                "name": focus_var
            },
            "yAxis": {
                "type": "value",
                "name": "预测值"
            },
            "series": [
                {
                    "name": "预测值",
                    "type": "line",
                    "data": list(zip(x_range.tolist(), pred_summary['mean'].tolist())),
                    "itemStyle": {
                        "color": "#409EFF"
                    },
                    "lineStyle": {
                        "width": 2
                    }
                },
                {
                    "name": "95%置信区间上限",
                    "type": "line",
                    "data": list(zip(x_range.tolist(), pred_summary['mean_ci_upper'].tolist())),
                    "itemStyle": {
                        "color": "#409EFF"
                    },
                    "lineStyle": {
                        "width": 1,
                        "type": "dashed"
                    },
                    "symbol": "none"
                },
                {
                    "name": "95%置信区间下限",
                    "type": "line",
                    "data": list(zip(x_range.tolist(), pred_summary['mean_ci_lower'].tolist())),
                    "itemStyle": {
                        "color": "#409EFF"
                    },
                    "lineStyle": {
                        "width": 1,
                        "type": "dashed"
                    },
                    "symbol": "none",
                    "areaStyle": {
                        "color": {
                            "type": "linear",
                            "x": 0,
                            "y": 0,
                            "x2": 0,
                            "y2": 1,
                            "colorStops": [{
                                "offset": 0,
                                "color": "rgba(64, 158, 255, 0.3)"
                            }, {
                                "offset": 1,
                                "color": "rgba(64, 158, 255, 0.1)"
                            }]
                        }
                    }
                }
            ]
        }
    except:
        return {}

def generate_cooks_chart_data(model):
    """
    生成Cook's Distance图的ECharts数据
    
    Args:
        model: 回归模型
    
    Returns:
        dict: ECharts配置数据
    """
    try:
        from statsmodels.stats.outliers_influence import OLSInfluence
        influence = OLSInfluence(model)
        c, _ = influence.cooks_distance
        threshold = 4 / len(c)
        
        return {
            "title": {
                "text": "Cook's Distance异常值检测",
                "left": "center"
            },
            "tooltip": {
                "trigger": "axis",
                "formatter": "function(params) {\n                    return \"观测值 \" + params[0].name + \"<br/>Cook's Distance: \" + params[0].value.toFixed(4);\n                }"
            },
            "legend": {
                "data": ["Cook's Distance", "阈值"],
                "bottom": 0
            },
            "grid": {
                "left": "3%",
                "right": "4%",
                "bottom": "15%",
                "containLabel": True
            },
            "xAxis": {
                "type": "category",
                "name": "观测值索引",
                "data": list(range(len(c))),
                "axisLabel": {
                    "interval": len(c) // 20
                }
            },
            "yAxis": {
                "type": "value",
                "name": "Cook's Distance"
            },
            "series": [
                {
                    "name": "Cook's Distance",
                    "type": "scatter",
                    "data": c.tolist(),
                    "itemStyle": {
                        "color": "#5470C6"
                    }
                },
                {
                    "name": "阈值",
                    "type": "line",
                    "data": [threshold] * len(c),
                    "itemStyle": {
                        "color": "#F56C6C"
                    },
                    "lineStyle": {
                        "type": "dashed"
                    },
                    "symbol": "none"
                }
            ]
        }
    except:
        return {}

def generate_residual_chart_data(model):
    """
    生成残差诊断图的ECharts数据
    
    Args:
        model: 回归模型
    
    Returns:
        dict: ECharts配置数据
    """
    try:
        fitted_vals = model.fittedvalues
        residuals = model.resid
        
        return {
            "title": {
                "text": "残差诊断",
                "left": "center"
            },
            "tooltip": {
                "trigger": "axis",
                "formatter": "function(params) {\n                    return \"拟合值: \" + params[0].value[0].toFixed(4) + \"<br/>残差: \" + params[0].value[1].toFixed(4);\n                }"
            },
            "legend": {
                "data": ["残差"],
                "bottom": 0
            },
            "grid": {
                "left": "3%",
                "right": "4%",
                "bottom": "15%",
                "containLabel": True
            },
            "xAxis": {
                "type": "value",
                "name": "拟合值"
            },
            "yAxis": {
                "type": "value",
                "name": "残差"
            },
            "series": [
                {
                    "name": "残差",
                    "type": "scatter",
                    "data": list(zip(fitted_vals.tolist(), residuals.tolist())),
                    "itemStyle": {
                        "color": "#909399"
                    }
                },
                {
                    "name": "参考线",
                    "type": "line",
                    "data": [[fitted_vals.min(), 0], [fitted_vals.max(), 0]],
                    "itemStyle": {
                        "color": "#F56C6C"
                    },
                    "lineStyle": {
                        "type": "dashed"
                    },
                    "symbol": "none"
                }
            ]
        }
    except:
        return {}
