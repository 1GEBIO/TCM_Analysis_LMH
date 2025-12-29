import streamlit as st
import pandas as pd
import plotly.express as px
import platform

# --- 1. 页面配置 ---
st.set_page_config(
    page_title="中医证素规律挖掘平台 Ultimate",
    page_icon="📚",
    layout="wide",
    initial_sidebar_state="expanded"
)


# --- 2. 增强版 AI 分析引擎 (加入文献分析) ---
def get_treatment_suggestion(nature):
    mapping = {
        '痰': '化痰/豁痰', '动风': '息风/平肝', '火（热）': '清热/泻火',
        '气滞': '理气/疏肝', '血瘀': '活血化瘀', '湿': '祛湿/化浊',
        '寒': '温阳/散寒', '气虚': '补气/健脾', '阴虚': '滋阴/养阴',
        '阳虚': '温阳/补肾', '闭': '开窍/醒神'
    }
    return mapping.get(nature, f'针对{nature}调理')


def generate_advanced_report(df, loc_counts, nature_counts, matrix):
    total_cases = df['例数'].sum() if '例数' in df.columns else len(df)
    top_loc = loc_counts.head(3)
    top_nature = nature_counts.head(3)

    # 寻找最强关联
    max_val = -1
    max_pair = ("未知", "未知")
    for loc in matrix.index:
        for nat in matrix.columns:
            if matrix.loc[loc, nat] > max_val:
                max_val = matrix.loc[loc, nat]
                max_pair = (loc, nat)

    # --- 文献来源分析逻辑 ---
    source_text = ""
    if 'Author' in df.columns and 'Year' in df.columns:
        try:
            # 统计最高产的作者
            top_author = df.groupby('Author')['例数'].sum().idxmax()
            author_cases = df.groupby('Author')['例数'].sum().max()

            # 统计高峰年份
            peak_year = df.groupby('Year')['例数'].sum().idxmax()

            source_text = f"""
            **5. 文献证据溯源**
            本次数据覆盖了从 **{df['Year'].min()}** 到 **{df['Year'].max()}** 年的研究。
            其中，贡献病例数最多的学者是 **{top_author}**（贡献 {int(author_cases)} 例），研究高峰出现在 **{int(peak_year)}年**。
            """
        except:
            source_text = "**5. 文献证据溯源**\n数据中缺少标准的 Author 或 Year 字段，无法进行溯源分析。"

    # 生成报告
    report = f"""
    ### 🧠 AI 深度智能诊断报告

    **1. 总体概况**
    共纳入 **{int(total_cases)}** 例样本。

    **2. 病位（脏腑）画像**
    核心病位锁定在 **{top_loc.index[0]}**（占比 {top_loc.values[0] / total_cases:.1%}），其次是 **{top_loc.index[1]}**。

    **3. 病性与治法**
    主要致病因素为 **{top_nature.index[0]}** 和 **{top_nature.index[1]}**。
    * 针对 **“{top_nature.index[0]}”**：建议 **【{get_treatment_suggestion(top_nature.index[0])}】**。
    * 针对 **“{top_nature.index[1]}”**：建议 **【{get_treatment_suggestion(top_nature.index[1])}】**。

    **4. 核心病机**
    典型病机组合为：**{max_pair[0]}{max_pair[1]}阻滞**（共现 {int(max_val)} 例）。

    {source_text}
    """
    return report


# --- 3. 数据处理 ---
def process_data(df):
    # 确保有 Author 和 Year 列，如果没有则补全，防止报错
    if 'Author' not in df.columns: df['Author'] = 'Unknown'
    if 'Year' not in df.columns: df['Year'] = 0
    if 'Title' not in df.columns: df['Title'] = 'Untitled'

    # 简单清洗
    df['Author'] = df['Author'].astype(str)
    df['Year'] = pd.to_numeric(df['Year'], errors='coerce').fillna(0).astype(int)

    # 字段定义
    loc_cols = ['心神（脑）', '肝', '脾', '胃', '肾', '心', '大肠', '经络']
    nat_cols = ['动风', '痰', '火（热）', '气滞', '闭', '血瘀', '气虚', '阳虚', '血虚', '阴虚', '湿', '气脱', '寒', '饮',
                '(外）风']

    loc_w = [c + '*' for c in loc_cols]
    nat_w = [c + '*' for c in nat_cols]

    missing = [c for c in loc_w + nat_w if c not in df.columns]
    if missing:
        return None, None, None, None, f"缺失列: {missing}"

    # 1. 统计
    l_counts = df[loc_w].sum().sort_values(ascending=False)
    l_counts.index = [i.replace('*', '') for i in l_counts.index]

    n_counts = df[nat_w].sum().sort_values(ascending=False)
    n_counts.index = [i.replace('*', '') for i in n_counts.index]

    # 2. 矩阵
    matrix = pd.DataFrame(0, index=loc_cols, columns=nat_cols)
    for idx, row in df.iterrows():
        w = row.get('例数', 1)
        active_l = [l for l in loc_cols if row.get(l) == 1]
        active_n = [n for n in nat_cols if row.get(n) == 1]
        for l in active_l:
            for n in active_n:
                matrix.loc[l, n] += w

    # 3. 旭日图数据
    sunburst_data = []
    for l in loc_cols:
        for n in nat_cols:
            val = matrix.loc[l, n]
            if val > 0:
                sunburst_data.append({'病位': l, '病性': n, '病例数': val})
    df_sun = pd.DataFrame(sunburst_data)

    return l_counts, n_counts, matrix, df_sun, None


# --- 4. 主程序 ---
st.title("📚 中医证素规律挖掘平台 (含文献投射)")

uploaded_file = st.file_uploader("📂 上传 Excel 数据", type=["xlsx"])

if uploaded_file:
    try:
        df = pd.read_excel(uploaded_file)

        # 侧边栏
        with st.sidebar:
            st.header("🛠️ 筛选工具")
            if 'Year' in df.columns:
                years = sorted(df['Year'].unique())
                # 排除0或错误年份
                years = [y for y in years if y > 1900]
                sel_years = st.multiselect("年份筛选", years, default=years)
                if sel_years:
                    df = df[df['Year'].isin(sel_years)]

            # 作者筛选
            if 'Author' in df.columns:
                authors = sorted(df['Author'].unique())
                search_author = st.multiselect("作者筛选 (可选)", authors)
                if search_author:
                    df = df[df['Author'].isin(search_author)]

        l_cnt, n_cnt, mtx, df_sun, err = process_data(df)

        if err:
            st.error(err)
        else:
            # AI 报告
            report = generate_advanced_report(df, l_cnt, n_cnt, mtx)
            st.success(report)

            # --- 分页显示 ---
            tab1, tab2, tab3, tab4 = st.tabs(["📊 统计图表", "🕸 关联网络", "☀️ 层级透视", "📑 文献来源投射"])

            with tab1:
                col1, col2 = st.columns(2)
                with col1:
                    st.subheader("病位分布")
                    fig_l = px.bar(x=l_cnt.index, y=l_cnt.values, color=l_cnt.values, color_continuous_scale='Viridis')
                    st.plotly_chart(fig_l, use_container_width=True)
                with col2:
                    st.subheader("病性分布")
                    fig_n = px.bar(x=n_cnt.index, y=n_cnt.values, color=n_cnt.values, color_continuous_scale='Magma')
                    st.plotly_chart(fig_n, use_container_width=True)

            with tab2:
                col3, col4 = st.columns(2)
                with col3:
                    st.subheader("关联矩阵")
                    fig_h = px.imshow(mtx, text_auto=True, color_continuous_scale='Reds')
                    st.plotly_chart(fig_h, use_container_width=True)
                with col4:
                    st.subheader("气泡关联图")
                    bubble_df = mtx.stack().reset_index()
                    bubble_df.columns = ['病位', '病性', '病例数']
                    bubble_df = bubble_df[bubble_df['病例数'] > 0]
                    fig_b = px.scatter(bubble_df, x="病位", y="病性", size="病例数", color="病性", size_max=60)
                    st.plotly_chart(fig_b, use_container_width=True)

            with tab3:
                st.subheader("病位-病性 旭日图")
                if not df_sun.empty:
                    fig_sun = px.sunburst(df_sun, path=['病位', '病性'], values='病例数', color='病例数')
                    st.plotly_chart(fig_sun, use_container_width=True)

            with tab4:
                st.markdown("### 🗺️ 文献证据图谱")
                st.info("💡 **矩形树图 (Treemap)**：方块越大，代表该文献贡献的病例数越多。层级顺序为：年份 -> 作者 -> 标题。")

                # 矩形树图 (Treemap)
                if 'Author' in df.columns and 'Title' in df.columns:
                    # 准备数据，过滤掉例数为0的
                    tree_df = df[df['例数'] > 0].copy()
                    # 为了显示好看，把 Year 转为字符串
                    tree_df['Year_Str'] = tree_df['Year'].astype(str) + "年"

                    fig_tree = px.treemap(
                        tree_df,
                        path=[px.Constant("所有文献"), 'Year_Str', 'Author', 'Title'],
                        values='例数',
                        color='例数',
                        color_continuous_scale='Blues',
                        hover_data=['Title']
                    )
                    fig_tree.update_layout(margin=dict(t=0, l=0, r=0, b=0))
                    st.plotly_chart(fig_tree, use_container_width=True)

                st.markdown("### 📜 证据溯源明细表")
                st.dataframe(df[['Year', 'Author', 'Title', '例数', '规范证候名称']], use_container_width=True)

    except Exception as e:
        st.error(f"出错: {e}")
else:
    st.info("请上传 Excel 文件")