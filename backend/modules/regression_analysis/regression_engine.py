import pandas as pd
import numpy as np
import statsmodels.api as sm
from statsmodels.stats.outliers_influence import variance_inflation_factor
from statsmodels.tools.tools import add_constant
from functools import lru_cache
import hashlib


class SocialScienceRegression:
    """
    社会科学回归分析引擎（优化版）
    
    优化内容：
    - 使用缓存避免重复数据处理
    - 减少不必要的DataFrame拷贝
    - 优化分类变量处理逻辑
    """
    
    def __init__(self, df_master):
        # 使用视图而非拷贝，减少内存开销
        self.df = df_master
        # 缓存处理后的变量
        self._processed_vars_cache = {}
        self._cache_key = self._generate_cache_key(df_master)

    def _generate_cache_key(self, df):
        """生成数据帧的缓存键"""
        try:
            # 使用形状和列名作为简单缓存键
            return f"{df.shape[0]}_{df.shape[1]}_{'_'.join(str(c) for c in df.columns[:5])}"
        except:
            return str(id(df))

    def _process_categorical_vars(self, df, x_vars):
        """
        【变量构建】处理分类变量 (Dummy Variables)
        优化：使用缓存避免重复处理
        """
        # 检查缓存
        cache_key = f"{self._cache_key}_{'_'.join(x_vars)}"
        if cache_key in self._processed_vars_cache:
            return self._processed_vars_cache[cache_key]
        
        temp_df = df[x_vars].copy()
        final_x_cols = []
        reference_groups = {}
        processed_columns = []

        for col in x_vars:
            # 判断逻辑：对象类型 或 唯一值少于15个的 -> 视为分类变量
            is_categorical = (temp_df[col].dtype == 'object') or (temp_df[col].nunique() < 15)

            if is_categorical:
                col_data = temp_df[col].astype(str)
                # 生成虚拟变量
                dummies = pd.get_dummies(col_data, prefix=col, drop_first=True, dtype=int)

                # 记录基准组
                try:
                    ref_val = sorted(col_data.unique())[0]
                except:
                    ref_val = "Unknown"
                reference_groups[col] = str(ref_val)

                processed_columns.append(dummies)
                final_x_cols.extend(dummies.columns.tolist())
            else:
                # 连续变量
                numeric_col = pd.to_numeric(temp_df[col], errors='coerce').fillna(0)
                processed_columns.append(pd.DataFrame({col: numeric_col}))
                final_x_cols.append(col)

        if processed_columns:
            X = pd.concat(processed_columns, axis=1)
        else:
            X = pd.DataFrame()

        X = X.apply(pd.to_numeric, errors='coerce').fillna(0)
        
        # 缓存结果
        result = (X, final_x_cols, reference_groups)
        self._processed_vars_cache[cache_key] = result
        
        return result

    def _diagnose_model(self, model_res, X):
        """模型诊断：VIF等"""
        diagnostics = {}
        if hasattr(model_res, 'rsquared') and X.shape[1] > 1:
            vif_data = []
            try:
                X_const = add_constant(X)
                if X_const.shape[1] < 50:
                    for i in range(X_const.shape[1]):
                        val = variance_inflation_factor(X_const.values, i)
                        if not np.isinf(val):
                            vif_data.append({"var": X_const.columns[i], "vif": round(val, 2)})
            except:
                pass
            diagnostics['VIF'] = [item for item in vif_data if item['var'] != 'const']
        return diagnostics

    def _generate_interpretation(self, var_name, coef, p_val, model_type, y_name):
        """
        【结果解释】根据不同算法生成学术化解释
        """
        if p_val >= 0.1: return None  # 不显著不解释

        sig_str = "极显著" if p_val < 0.01 else "显著" if p_val < 0.05 else "边缘显著"
        direction = "提高" if coef > 0 else "降低"

        # 1. 线性回归 (OLS)
        if model_type == 'OLS':
            return f"在控制其他变量后，【{var_name}】每增加1个单位，【{y_name}】平均{direction} {abs(coef):.4f} 个单位 ({sig_str})。"

        # 2. 二元选择模型 (Logit / Probit)
        elif model_type in ['Logit', 'Probit']:
            # Logit 解释几率比 (Odds Ratio)
            odds_ratio = np.exp(coef)
            pct_change = (odds_ratio - 1) * 100
            return f"在控制其他变量后，【{var_name}】每增加1个单位，【{y_name}】发生的几率 (Odds) {direction} {abs(pct_change):.2f}% ({sig_str})。"

        # 3. 计数模型 (Poisson / NegativeBinomial)
        elif model_type in ['Poisson', 'NegativeBinomial']:
            # 解释发生率比 (Incidence Rate Ratio, IRR)
            irr = np.exp(coef)
            pct_change = (irr - 1) * 100
            return f"在控制其他变量后，【{var_name}】每增加1个单位，【{y_name}】的预期数量 (Count) {direction} {abs(pct_change):.2f}% ({sig_str})。"

        return None

    def run_hierarchical_analysis(self, y_var, step1_vars, step2_vars=None, use_robust_se=True, algorithm='auto'):
        """
        【核心入口】执行回归分析
        :param algorithm: 指定算法 'auto', 'ols', 'logit', 'probit', 'poisson', 'nb' (负二项)
        """
        results = []
        steps = [step1_vars]
        if step2_vars: steps.append(step1_vars + step2_vars)

        # 准备 Y 数据
        y_data = pd.to_numeric(self.df[y_var], errors='coerce').fillna(0)

        # --- 智能算法选择逻辑 ---
        # 判断数据特征
        unique_vals = y_data.unique()
        is_binary = (len(unique_vals) <= 2) and (set(unique_vals).issubset({0, 1}))
        is_count = (y_data % 1 == 0).all() and (y_data >= 0).all() and (not is_binary)  # 非负整数

        # 确定最终使用的算法
        final_algo = algorithm.lower()
        if final_algo == 'auto':
            if is_binary:
                final_algo = 'logit'
            elif is_count:
                # 简单 heuristic: 如果是计数数据，且均值较小，优先Poisson；如果不想太复杂，默认OLS也行，但这里我们推荐Poisson
                final_algo = 'poisson'
            else:
                final_algo = 'ols'

        # 记录模型类型用于显示
        model_display_name = {
            'ols': 'OLS (线性回归)',
            'logit': 'Logit (逻辑回归)',
            'probit': 'Probit (概率单位回归)',
            'poisson': 'Poisson (泊松回归)',
            'nb': 'NegativeBinomial (负二项回归)'
        }.get(final_algo, final_algo.upper())

        for idx, current_x_vars in enumerate(steps):
            model_name = f"Model {idx + 1}"

            # 1. 构建 X
            try:
                X, final_x_names, ref_groups = self._process_categorical_vars(self.df, current_x_vars)
                Y = y_data.loc[X.index]
                X = add_constant(X)

                # 2. 模型拟合
                if final_algo == 'ols':
                    cov_type = 'HC3' if use_robust_se else 'nonrobust'
                    model = sm.OLS(Y, X).fit(cov_type=cov_type)

                elif final_algo == 'logit':
                    model = sm.Logit(Y, X).fit(disp=0)

                elif final_algo == 'probit':
                    model = sm.Probit(Y, X).fit(disp=0)

                elif final_algo == 'poisson':
                    # 泊松回归
                    model = sm.Poisson(Y, X).fit(disp=0)

                elif final_algo == 'nb':
                    # 负二项回归 (处理过度离散)
                    model = sm.NegativeBinomial(Y, X).fit(disp=0)

                else:
                    raise ValueError(f"不支持的算法: {final_algo}")

            except Exception as e:
                results.append({"model_name": model_name, "error": f"拟合失败: {str(e)}"})
                continue

            # 3. 结果提取
            coefs = []
            interpretations = []

            # 确定 R2 (不同模型R2定义不同)
            r2 = getattr(model, 'rsquared', getattr(model, 'prsquared', 0))  # OLS用rsquared, 离散模型用prsquared (伪R方)

            for var in final_x_names:
                if var in model.params:
                    c = model.params[var]
                    p = model.pvalues[var]
                    se = model.bse[var]
                    stars = "***" if p < 0.01 else "**" if p < 0.05 else "*" if p < 0.1 else ""

                    # 生成解释 (传入 model_display_name 的 key 方便判断)
                    interp_type = 'OLS' if final_algo == 'ols' else \
                        'Logit' if final_algo in ['logit', 'probit'] else \
                            'Poisson'  # Poisson和NB解释逻辑类似

                    interp = self._generate_interpretation(var, c, p, interp_type, y_var)
                    if interp: interpretations.append(interp)

                    coefs.append({
                        "name": var,
                        "coef": round(c, 4),
                        "std_err": round(se, 4),
                        "p_value": round(p, 4),
                        "significance": stars
                    })

            diagnostics = self._diagnose_model(model, X)

            results.append({
                "model_name": model_name,
                "model_type": model_display_name,
                "r2": round(r2, 4),
                "n_obs": int(model.nobs),
                "coefficients": coefs,
                "interpretations": interpretations,
                "diagnostics": diagnostics,
                "reference_groups": ref_groups
            })

        return results

    def get_echarts_options(self, analysis_results):
        """生成前端图表配置 (同前)"""
        if not analysis_results or "error" in analysis_results[-1]:
            return None

        final_model = analysis_results[-1]
        model_name = final_model['model_name']
        r2 = final_model['r2']
        coefs = final_model['coefficients']
        ref_groups = final_model.get('reference_groups', {})

        y_data = []
        series_data = []

        for item in coefs:
            var_name = item['name']
            if var_name == 'const': continue

            y_data.append(var_name)
            is_significant = item['significance'] != ""
            val = item['coef']
            color = "#A0A0A0" if not is_significant else ("#5470C6" if val > 0 else "#EE6666")

            series_data.append({
                "value": val,
                "itemStyle": {"color": color},
                "tooltip": {
                    "formatter": f"{var_name}<br/>系数: {val}<br/>P值: {item['p_value']} ({item['significance']})<br/>标准误: {item['std_err']}"
                }
            })

        subtext_str = f"R²(或伪R²) = {r2} | 灰色不显著"
        if ref_groups:
            ref_info = " ".join([f"{k}基准:{v}" for k, v in ref_groups.items()])
            subtext_str += f"\n({ref_info})"

        option = {
            "title": {"text": f"影响因子分析 ({model_name})", "subtext": subtext_str, "left": "center"},
            "tooltip": {"trigger": "axis", "axisPointer": {"type": "shadow"}},
            "grid": {"left": "3%", "right": "4%", "bottom": "3%", "containLabel": True},
            "xAxis": {"type": "value", "name": "回归系数", "splitLine": {"lineStyle": {"type": "dashed"}}},
            "yAxis": {"type": "category", "data": y_data, "axisLabel": {"interval": 0}},
            "series": [{"name": "影响程度", "type": "bar", "data": series_data,
                        "label": {"show": True, "position": "right", "formatter": "{c}"}}]
        }
        return option