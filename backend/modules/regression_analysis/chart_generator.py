import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import statsmodels.api as sm
from statsmodels.stats.outliers_influence import OLSInfluence
import os

# ==========================================
# 配置区域
# ==========================================
plt.rcParams['font.sans-serif'] = ['SimHei']
plt.rcParams['axes.unicode_minus'] = False

OUTPUT_DIR = "static_charts_pro"
if not os.path.exists(OUTPUT_DIR):
    os.makedirs(OUTPUT_DIR)


class SocialScienceVisualizerPro:
    def __init__(self, df):
        self.df = df.copy()

    def fit_model(self, y_var, x_vars):
        """辅助函数：拟合 OLS 模型"""
        temp_df = self.df[[y_var] + x_vars].copy()
        # 强制数值化
        temp_df = pd.get_dummies(temp_df, drop_first=True, dtype=int)
        temp_df = temp_df.apply(pd.to_numeric, errors='coerce').fillna(0).astype(float)

        X = temp_df.drop(columns=[y_var])
        y = temp_df[y_var]
        X = sm.add_constant(X)
        model = sm.OLS(y, X).fit()
        return model, X, y, temp_df

    def plot_scatter_fit(self, x_col, y_col, use_log=False):
        """
        图1 (升级版): 支持对数坐标，解决异方差和右偏问题
        """
        plt.figure(figsize=(10, 6))

        x_data = self.df[x_col]
        y_data = self.df[y_col]

        # 如果启用 Log 模式
        if use_log:
            # log1p 避免 log(0)
            x_plot = np.log1p(x_data)
            y_plot = np.log1p(y_data)
            xlabel = f"Log({x_col})"
            ylabel = f"Log({y_col})"
            title = f"1b. 散点图 (对数变换): {xlabel} vs {ylabel}"
            # 重新拟合 Log 模型
            X_const = sm.add_constant(x_plot)
            model_log = sm.OLS(y_plot, X_const).fit()
            y_pred = model_log.predict(X_const)

            # 排序以便画线
            sort_idx = np.argsort(x_plot)
            x_line = x_plot.iloc[sort_idx]
            y_line = y_pred.iloc[sort_idx]
        else:
            x_plot = x_data
            y_plot = y_data
            xlabel = x_col
            ylabel = y_col
            title = f"1a. 散点图 (原始): {x_col} vs {y_col}"

            model, _, _, _ = self.fit_model(y_col, [x_col])
            # 生成平滑线
            x_line = np.linspace(x_plot.min(), x_plot.max(), 100)
            y_line = model.predict(sm.add_constant(x_line))

        # 绘图
        plt.scatter(x_plot, y_plot, alpha=0.6, color='#409EFF', label='观测值')
        plt.plot(x_line, y_line, color='#F56C6C', linewidth=3, label='线性拟合')

        plt.title(title, fontsize=14)
        plt.xlabel(xlabel)
        plt.ylabel(ylabel)
        plt.legend()
        plt.grid(True, linestyle=':', alpha=0.6)

        suffix = "_log" if use_log else "_linear"
        path = os.path.join(OUTPUT_DIR, f"1_scatter{suffix}.png")
        plt.savefig(path, dpi=300)
        print(f"生成图表: {path}")
        plt.close()

    def plot_coefficients_with_ref(self, model, ref_group_name="Unknown"):
        """
        图2 (升级版): 自动标注基准组 (Reference Group)
        """
        plt.figure(figsize=(12, 7))  # 稍微宽一点

        coefs = model.params.drop('const', errors='ignore')
        errors = model.bse.drop('const', errors='ignore')
        pvals = model.pvalues.drop('const', errors='ignore')
        vars_name = coefs.index.tolist()
        colors = ['#5470C6' if p < 0.05 else '#CCCCCC' for p in pvals]

        plt.axvline(0, color='black', linestyle='--', linewidth=1)

        for i, (coef, err, color, name, p) in enumerate(zip(coefs, errors, colors, vars_name, pvals)):
            plt.errorbar(coef, i, xerr=err * 1.96, fmt='o',
                         color=color, ecolor=color, capsize=5, elinewidth=2, markersize=8)

            # 显著性标注
            star = "***" if p < 0.01 else "**" if p < 0.05 else "*" if p < 0.1 else ""
            if star:
                plt.text(coef, i + 0.2, star, ha='center', color='red', fontsize=12)

        plt.yticks(range(len(vars_name)), vars_name)
        plt.xlabel("回归系数 (95% CI)")
        plt.title("2. 回归系数图 (Coefficient Plot)", fontsize=14)

        # --- 升级点：添加基准组说明 ---
        plt.text(0.95, 0.05, f"注：Topic 基准组为 [{ref_group_name}]\n灰色代表不显著, 蓝色代表显著",
                 transform=plt.gca().transAxes, ha='right', va='bottom',
                 bbox=dict(boxstyle="round,pad=0.5", fc="white", ec="gray", alpha=0.8))

        plt.tight_layout()
        path = os.path.join(OUTPUT_DIR, "2_coefficient_plot.png")
        plt.savefig(path, dpi=300)
        print(f"生成图表: {path}")
        plt.close()

    def plot_cooks_distance(self, model):
        """
        图3+ (新增): Cook's Distance 异常值检测
        """
        plt.figure(figsize=(10, 6))

        # 计算 Cook's Distance
        influence = OLSInfluence(model)
        (c, p) = influence.cooks_distance

        # 绘制
        plt.stem(np.arange(len(c)), c, markerfmt=",")

        # 标注阈值 (通常 4/N)
        threshold = 4 / len(c)
        plt.axhline(threshold, color='red', linestyle='--', label=f'阈值 (4/N={threshold:.3f})')

        # 找出异常点索引
        outliers = np.where(c > threshold)[0]
        # 标注前3个最大的异常点
        top_3_idx = np.argsort(c)[-3:][::-1]
        for idx in top_3_idx:
            if c[idx] > threshold:
                plt.text(idx, c[idx], f"ID:{idx}", fontsize=9, ha='right')

        plt.title("3b. 异常值检测 (Cook's Distance)", fontsize=14)
        plt.xlabel("样本编号 (Observation Index)")
        plt.ylabel("Cook's Distance")
        plt.legend()
        plt.grid(True, linestyle=':', alpha=0.6)

        path = os.path.join(OUTPUT_DIR, "3b_cooks_distance.png")
        plt.savefig(path, dpi=300)
        print(f"生成图表: {path}")
        plt.close()

    def plot_residuals(self, model):
        """图3a: 残差图"""
        plt.figure(figsize=(10, 6))
        fitted_vals = model.fittedvalues
        residuals = model.resid
        plt.scatter(fitted_vals, residuals, alpha=0.6, color='#909399')
        plt.axhline(0, color='#F56C6C', linestyle='--', linewidth=2)
        plt.title("3a. 残差诊断 (Residuals vs Fitted)", fontsize=14)
        plt.xlabel("拟合值")
        plt.ylabel("残差")
        path = os.path.join(OUTPUT_DIR, "3a_residual_diag.png")
        plt.savefig(path, dpi=300)
        print(f"生成图表: {path}")
        plt.close()

    def plot_marginal_effects(self, model, focus_var, df_train):
        """图4: 边际效应"""
        plt.figure(figsize=(10, 6))

        x_range = np.linspace(df_train[focus_var].min(), df_train[focus_var].max(), 100)
        design_cols = model.model.exog_names
        X_design = pd.DataFrame(0, index=range(len(x_range)), columns=design_cols)

        if 'const' in design_cols: X_design['const'] = 1.0
        train_X_data = pd.DataFrame(model.model.exog, columns=design_cols)
        mean_series = train_X_data.mean()
        for col in design_cols: X_design[col] = mean_series[col]
        if focus_var in X_design.columns: X_design[focus_var] = x_range

        predictions = model.get_prediction(X_design)
        pred_summary = predictions.summary_frame(alpha=0.05)

        plt.plot(x_range, pred_summary['mean'], color='#409EFF', linewidth=2)
        plt.fill_between(x_range, pred_summary['mean_ci_lower'], pred_summary['mean_ci_upper'], color='#409EFF',
                         alpha=0.2)

        plt.title(f"4. 边际效应: {focus_var}", fontsize=14)
        plt.xlabel(f"{focus_var}")
        plt.ylabel("预测值")

        # --- 升级点：增加不确定性提示 ---
        plt.text(0.05, 0.9, "注：阴影区域为95%置信区间\n高值区间变宽表示不确定性增加",
                 transform=plt.gca().transAxes, bbox=dict(fc="white", alpha=0.8))

        path = os.path.join(OUTPUT_DIR, "4_marginal_effect.png")
        plt.savefig(path, dpi=300)
        print(f"生成图表: {path}")
        plt.close()

    def plot_robustness_pro(self, model1, model2, focus_var):
        """
        图5 (升级版): 标注 R2 和 样本量
        """
        plt.figure(figsize=(8, 6))

        try:
            coef1, err1 = model1.params[focus_var], model1.bse[focus_var]
            coef2, err2 = model2.params[focus_var], model2.bse[focus_var]
            r2_1, n_1 = model1.rsquared, int(model1.nobs)
            r2_2, n_2 = model2.rsquared, int(model2.nobs)
        except:
            return

        models = ['Model 1\n(单变量)', 'Model 2\n(+控制变量)']
        coefs = [coef1, coef2]
        errs = [err1, err2]

        plt.errorbar(models, coefs, yerr=[e * 1.96 for e in errs], fmt='o',
                     capsize=10, elinewidth=2, color='#67C23A', markersize=10)
        plt.plot(models, coefs, color='gray', linestyle='--', alpha=0.5)

        # --- 升级点：标注 R2 和 N ---
        info_text1 = f"Coef: {coef1:.4f}\n$R^2$: {r2_1:.3f}\nN: {n_1}"
        info_text2 = f"Coef: {coef2:.4f}\n$R^2$: {r2_2:.3f}\nN: {n_2}"

        plt.text(0.1, coef1, info_text1, ha='left', va='center', fontsize=10, color='#333')
        plt.text(1.1, coef2, info_text2, ha='left', va='center', fontsize=10, color='#333')

        plt.ylabel("核心变量系数")
        plt.title("5. 稳健性对比 (Robustness Check)", fontsize=14)
        plt.grid(axis='y', linestyle=':', alpha=0.6)

        path = os.path.join(OUTPUT_DIR, "5_robustness_check.png")
        plt.savefig(path, dpi=300)
        print(f"生成图表: {path}")
        plt.close()


# ==========================================
# 主程序
# ==========================================
if __name__ == "__main__":

    BASE_DIR = os.path.dirname(os.path.abspath(__file__))
    CSV_PATH = os.path.join(BASE_DIR, 'data', 'Final_Analysis_Report.csv')
    TXT_DIR = os.path.join(BASE_DIR, 'data', 'news_articles')

    import re


    def load_data(csv_path, txt_dir):
        print(">>> 正在加载数据...")
        try:
            df = pd.read_csv(csv_path, encoding='utf-8')
        except:
            df = pd.read_csv(csv_path, encoding='gbk')
        df.columns = [c.strip() for c in df.columns]
        word_counts, data_densities = [], []
        for _, row in df.iterrows():
            filename = row.get('文件名', '')
            file_path = os.path.join(txt_dir, filename)
            w_c, d_c = 0, 0
            if os.path.exists(file_path):
                try:
                    with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                        content = f.read()
                    w_c = len(re.sub(r'\s+', '', content))
                    d_c = len(re.findall(r'\d+', content))
                except:
                    pass
            word_counts.append(w_c)
            data_densities.append(d_c)
        df['ArticleLength'] = word_counts
        df['DataCount'] = data_densities
        df['SentimentScore'] = df['情感得分']
        df['Topic'] = df['所属主题']
        return df[df['ArticleLength'] > 10].copy()


    try:
        df = load_data(CSV_PATH, TXT_DIR)
        print(f">>> 数据加载成功，N={len(df)}")
    except Exception as e:
        print(f"!!! 数据加载失败: {e}")
        exit()

    # 初始化绘图器
    viz = SocialScienceVisualizerPro(df)

    # 设定变量
    Y_VAR = 'DataCount'
    X_MAIN = 'ArticleLength'

    # 1. 散点图 (普通版)
    viz.plot_scatter_fit(X_MAIN, Y_VAR, use_log=False)
    # 1b. 散点图 (Log版 - 应对异方差)
    viz.plot_scatter_fit(X_MAIN, Y_VAR, use_log=True)

    # 准备 Model 2
    df_model = df.copy()
    ref_group = "Unknown"
    if 'Topic' in df_model.columns:
        # 获取基准组名称 (排序第一个)
        ref_group = sorted(df_model['Topic'].unique().astype(str))[0]

        df_model = pd.get_dummies(df_model, columns=['Topic'], drop_first=True, dtype=int)
        topic_cols = [c for c in df_model.columns if c.startswith('Topic_')]
        X_CONTROLS_ACTUAL = ['SentimentScore'] + topic_cols
    else:
        X_CONTROLS_ACTUAL = ['SentimentScore']

    viz_advanced = SocialScienceVisualizerPro(df_model)

    # 拟合
    model1, _, _, _ = viz_advanced.fit_model(Y_VAR, [X_MAIN])
    model2, _, _, _ = viz_advanced.fit_model(Y_VAR, [X_MAIN] + X_CONTROLS_ACTUAL)

    # 生成图表
    viz_advanced.plot_coefficients_with_ref(model2, ref_group_name=ref_group)  # 带基准组标注
    viz_advanced.plot_residuals(model2)
    viz_advanced.plot_cooks_distance(model2)  # 新增：异常值检测
    viz_advanced.plot_marginal_effects(model2, X_MAIN, df_model[[X_MAIN] + X_CONTROLS_ACTUAL])
    viz_advanced.plot_robustness_pro(model1, model2, X_MAIN)  # 带R2标注

    print(f"\n>>> V2.0 图表已生成至 {OUTPUT_DIR} 文件夹！")