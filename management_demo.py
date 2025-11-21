import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import requests
import urllib3

# --- 0. 基础配置 ---
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

st.set_page_config(
    page_title="My Wealth Dashboard", 
    page_icon="🦁", 
    layout="wide",
    initial_sidebar_state="expanded"
)

# 引入高级 CSS：优化字体、卡片阴影、隐藏无关元素
st.markdown("""
    <style>
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;600&display=swap');
        html, body, [class*="css"] {font-family: 'Inter', sans-serif;}
        .block-container {padding-top: 1.5rem;}
        
        /* 指标卡样式 */
        div[data-testid="stMetricValue"] {font-size: 28px; font-weight: 700; color: #0e1117;}
        div[data-testid="stMetricLabel"] {font-size: 14px; color: #555;}
        
        /* 隐藏 Streamlit 默认头尾 */
        header {visibility: hidden;}
        footer {visibility: hidden;}
    </style>
""", unsafe_allow_html=True)

# --- 1. 数据初始化 ---
if 'cash_flow' not in st.session_state:
    st.session_state.cash_flow = [
        {"来源": "工资收入", "去向": "现金池", "金额": 50000, "类型": "收入"},
        {"来源": "股票分红", "去向": "现金池", "金额": 2000, "类型": "收入"},
        {"来源": "现金池", "去向": "房贷房租", "金额": 15000, "类型": "支出"},
        {"来源": "现金池", "去向": "餐饮消费", "金额": 5000, "类型": "支出"},
        {"来源": "现金池", "去向": "交通出行", "金额": 2000, "类型": "支出"},
    ]

if 'portfolio' not in st.session_state:
    st.session_state.portfolio = [
        {"代码": "NVDA", "名称": "英伟达", "数量": 10, "成本": 150.0, "类型": "美股"},
        {"代码": "0700.HK", "名称": "腾讯控股", "数量": 500, "成本": 300.0, "类型": "港股"},
        {"代码": "BTC-USD", "名称": "比特币", "数量": 0.1, "成本": 60000.0, "类型": "加密货币"},
        {"代码": "CASH", "名称": "余利宝", "数量": 1, "成本": 50000.0, "类型": "现金"},
        {"代码": "TLT", "名称": "20年美债", "数量": 50, "成本": 90.0, "类型": "债券"},
    ]

# --- 2. 侧边栏设置 ---
with st.sidebar:
    st.header("🦁 财富控制台")
    
    with st.expander("🌐 网络配置 (内网穿透)", expanded=False):
        use_proxy = st.checkbox("启用代理", value=True)
        proxy_host = st.text_input("代理地址", value="proxysg.huawei.com:8080")
        col_u, col_p = st.columns(2)
        with col_u: proxy_user = st.text_input("账号", placeholder="工号")
        with col_p: proxy_pass = st.text_input("密码", type="password")

    # 统一录入入口
    tab1, tab2 = st.tabs(["📝 资产录入", "💸 流水录入"])
    
    with tab1:
        with st.form("add_asset"):
            c1, c2 = st.columns(2)
            ticker = c1.text_input("代码", value="AAPL", help="现金类填 CASH")
            name = c2.text_input("名称", value="苹果")
            c3, c4 = st.columns(2)
            asset_type = c3.selectbox("类别", ["美股", "港股", "A股", "债券", "基金", "加密货币", "现金", "房产"])
            shares = c4.number_input("数量", min_value=0.0, value=10.0)
            cost = st.number_input("成本单价 (原币)", min_value=0.0, value=0.0)
            
            if st.form_submit_button("➕ 添加资产"):
                st.session_state.portfolio.append({
                    "代码": ticker, "名称": name, "数量": shares, 
                    "成本": cost, "类型": asset_type
                })
                st.rerun()
                
    with tab2:
        with st.form("add_flow"):
            source = st.text_input("来源", value="现金池")
            target = st.text_input("去向", value="购物")
            amount = st.number_input("金额", min_value=0.0, value=1000.0)
            ftype = st.selectbox("类型", ["支出", "收入", "转账"])
            if st.form_submit_button("➕ 添加流水"):
                st.session_state.cash_flow.append({"来源": source, "去向": target, "金额": amount, "类型": ftype})
                st.rerun() 
                
    st.divider()
    if st.button("🗑️ 重置所有数据"):
        st.session_state.cash_flow = []
        st.session_state.portfolio = []
        st.rerun()

# --- 3. 核心逻辑: 获取数据 ---
@st.cache_data(ttl=300)
def get_market_data(portfolio_list, use_proxy, host, user, pwd):
    fx_rates = {"USD": 7.24, "HKD": 0.93, "CNY": 1.00, "EUR": 7.65, "GBP": 9.15}
    symbols = {"USD": "$", "HKD": "HK$", "CNY": "¥", "EUR": "€", "GBP": "£"}
    
    headers = {"User-Agent": "Mozilla/5.0"}
    proxies = {}
    if use_proxy and host:
        clean_host = host.replace("http://", "").replace("https://", "")
        if user and pwd:
            import urllib.parse
            safe_user = urllib.parse.quote(user)
            safe_pwd = urllib.parse.quote(pwd)
            proxy_url = f"http://{safe_user}:{safe_pwd}@{clean_host}"
        else:
            proxy_url = f"http://{clean_host}"
        proxies = {"http": proxy_url, "https": proxy_url}

    results = {}
    for item in portfolio_list:
        t = item["代码"]
        if "CASH" in t or t == "房产" or "现金" in item["类型"]:
            results[t] = {"price": item["成本"], "currency": "CNY"} 
            continue

        try:
            url = f"https://query1.finance.yahoo.com/v8/finance/chart/{t}?range=1d&interval=1d"
            response = requests.get(url, headers=headers, proxies=proxies, verify=False, timeout=5)
            data = response.json()
            meta = data['chart']['result'][0]['meta']
            price = meta.get('regularMarketPrice') or meta.get('previousClose') or 0
            currency = meta.get('currency', 'USD')
            results[t] = {"price": price, "currency": currency}
        except:
            results[t] = {"price": item["成本"], "currency": "USD"} 
            
    return results, fx_rates, symbols

# --- 4. 数据处理 ---
market_data, fx_rates, symbols = get_market_data(st.session_state.portfolio, use_proxy, proxy_host, proxy_user, proxy_pass)

details = []
total_net_worth_cny = 0
total_cost_cny = 0

for item in st.session_state.portfolio:
    code = item['代码']
    data = market_data.get(code, {"price": 0, "currency": "CNY"})
    curr_price = data['price']
    currency = data['currency']
    rate = fx_rates.get(currency, 1.0)
    
    market_val_cny = curr_price * item['数量'] * rate
    cost_val_cny = item['成本'] * item['数量'] * rate
    
    total_net_worth_cny += market_val_cny
    total_cost_cny += cost_val_cny
    
    details.append({
        "资产名称": item['名称'],
        "类别": item['类型'],
        "人民币市值": market_val_cny,
        "原币价格": curr_price,
        "币种": currency,
        "数量": item['数量'],
        "盈亏": market_val_cny - cost_val_cny
    })

df = pd.DataFrame(details)

# --- 5. 界面展示 ---

st.title("💎 个人财富全景图")

# KPI 卡片
k1, k2, k3, k4 = st.columns(4)
pnl = total_net_worth_cny - total_cost_cny
income_sum = sum([x['金额'] for x in st.session_state.cash_flow if x['类型']=='收入'])
expense_sum = sum([x['金额'] for x in st.session_state.cash_flow if x['类型']=='支出'])

with k1: st.metric("💰 总净值", f"¥ {total_net_worth_cny:,.0f}")
with k2: st.metric("📈 总浮盈", f"¥ {pnl:+,.0f}", f"{(pnl/total_cost_cny*100 if total_cost_cny else 0):.2f}%")
with k3: st.metric("📥 本月收入", f"¥ {income_sum:,.0f}")
with k4: st.metric("📤 本月支出", f"¥ {expense_sum:,.0f}", delta_color="inverse")

st.markdown("---")

# ==========================================
# 🎨 核心图表区：仿 Tableau 高级桑基图
# ==========================================

st.subheader("🌊 资金与资产流向 (Sankey Flow)")

# 1. 准备桑基图数据
# 逻辑：把“收支流水”和“资产分布”合并成一张大图
# 收支部分：来源 -> 去向
sankey_links = []
for item in st.session_state.cash_flow:
    sankey_links.append({
        "source": item['来源'], 
        "target": item['去向'], 
        "value": item['金额'], 
        "type": item['类型'] # 标记类型，用于上色
    })

# 资产部分：现金池 -> 具体资产 (假设投资款都从现金池出)
for _, row in df.iterrows():
    if row['人民币市值'] > 0 and row['类别'] != "现金": # 现金不流向现金，避免回环
        sankey_links.append({
            "source": "现金池", 
            "target": row['资产名称'], 
            "value": row['人民币市值'],
            "type": "投资" 
        })

# 2. 提取所有节点并编号
df_links = pd.DataFrame(sankey_links)
if not df_links.empty:
    all_nodes = list(set(df_links['source']).union(set(df_links['target'])))
    # 确保 "现金池" 在比较中间的位置 (可选，纯视觉优化)
    if "现金池" in all_nodes:
        all_nodes.remove("现金池")
        all_nodes.insert(len(all_nodes)//2, "现金池")
        
    node_map = {node: i for i, node in enumerate(all_nodes)}

    # 3. 定义高级配色 (Tableau Style)
    # 颜色库：Hex 格式
    COLOR_INCOME = "#2E8B57"  # SeaGreen (收入-绿)
    COLOR_EXPENSE = "#E74C3C" # Red (支出-红)
    COLOR_INVEST = "#3498DB"  # Blue (投资-蓝)
    COLOR_CASH = "#95A5A6"    # Grey (现金池-灰)
    COLOR_CRYPTO = "#F1C40F"  # Gold (币圈-金)

    # 节点颜色映射
    node_colors = []
    for node in all_nodes:
        if node in [x['来源'] for x in st.session_state.cash_flow if x['类型']=='收入']: 
            node_colors.append(COLOR_INCOME)
        elif node in [x['去向'] for x in st.session_state.cash_flow if x['类型']=='支出']:
            node_colors.append(COLOR_EXPENSE)
        elif "现金" in node:
            node_colors.append(COLOR_CASH)
        elif "比特币" in node or "BTC" in node:
            node_colors.append(COLOR_CRYPTO)
        else:
            node_colors.append(COLOR_INVEST) # 默认投资品为蓝

    # 4. 连线颜色逻辑 (核心美化点)
    # 让连线的颜色 = 目标节点的颜色 (或者根据流向类型定义)
    # 这样能看出：流向红色的线是支出，流向蓝色的是投资
    link_colors = []
    for _, row in df_links.iterrows():
        if row['type'] == '收入':
            link_colors.append("rgba(46, 139, 87, 0.4)") # 绿色半透明
        elif row['type'] == '支出':
            link_colors.append("rgba(231, 76, 60, 0.4)") # 红色半透明
        elif row['type'] == '投资':
            # 如果是加密货币，用金色流向
            if "BTC" in row['target'] or "比特币" in row['target']:
                link_colors.append("rgba(241, 196, 15, 0.4)") 
            else:
                link_colors.append("rgba(52, 152, 219, 0.4)") # 蓝色半透明
        else:
            link_colors.append("rgba(200, 200, 200, 0.4)")

    # 5. 绘图
    fig_sankey = go.Figure(data=[go.Sankey(
        node=dict(
            pad=20,            # 节点间距加大，不拥挤
            thickness=25,      # 节点更厚实，像 Tableau
            line=dict(color="black", width=0.5),
            label=all_nodes,
            color=node_colors,
            # 节点上的文字样式
            hovertemplate='节点: %{label}<br>总额: ¥%{value:,.0f}<extra></extra>'
        ),
        link=dict(
            source=[node_map[s] for s in df_links['source']],
            target=[node_map[t] for t in df_links['target']],
            value=df_links['value'],
            color=link_colors, # 应用我们自定义的流向色
            hovertemplate='从 %{source.label} 流向 %{target.label}<br>金额: ¥%{value:,.0f}<extra></extra>'
        )
    )])
    
    fig_sankey.update_layout(
        height=500, 
        font=dict(size=14, family="Arial"), # 字体调大
        plot_bgcolor='rgba(0,0,0,0)',
        paper_bgcolor='rgba(0,0,0,0)',
        margin=dict(t=20, l=10, r=10, b=20)
    )
    
    st.plotly_chart(fig_sankey, use_container_width=True)

else:
    st.info("👈 请在侧边栏添加数据以生成图表")

# --- 6. 资产旭日图 (右侧辅助) ---
c1, c2 = st.columns([3, 2]) # 左边看表格，右边看分布

with c1:
    st.subheader("📋 资产持仓表")
    if not df.empty:
        # 美化表格
        show_df = df.copy()
        show_df['人民币市值'] = show_df['人民币市值'].apply(lambda x: f"¥ {x:,.0f}")
        show_df['原币价格'] = show_df.apply(lambda x: f"{symbols.get(x['币种'],'')} {x['原币价格']:,.2f}", axis=1)
        show_df['盈亏'] = show_df['盈亏'].apply(lambda x: f"{x:+,.0f}")
        
        # 分类 Tab
        cats = ["全部"] + list(df['类别'].unique())
        sub_tabs = st.tabs(cats)
        for i, cat in enumerate(cats):
            with sub_tabs[i]:
                if cat == "全部":
                    st.dataframe(show_df, use_container_width=True, hide_index=True)
                else:
                    st.dataframe(show_df[show_df['类别'] == cat], use_container_width=True, hide_index=True)

with c2:
    st.subheader("🎨 资产占比")
    if not df.empty:
        # 使用 Pastel 配色，更显高级
        fig_sun = px.sunburst(
            df, 
            path=['类别', '资产名称'], 
            values='人民币市值',
            color='类别',
            color_discrete_sequence=px.colors.qualitative.Prism # 使用 Prism 色板，色彩更鲜明
        )
        fig_sun.update_layout(height=400, margin=dict(t=0, l=0, r=0, b=0))
        st.plotly_chart(fig_sun, use_container_width=True)

if st.button("🔄 刷新实时行情"):
    st.cache_data.clear()
    st.rerun()
