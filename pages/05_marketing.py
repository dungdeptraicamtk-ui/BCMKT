import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from data_loader import load_all_data, load_ads_data, get_completed, get_order_revenue
from config import ADS_ACCOUNT_COLORS, YEAR_COLORS, ALL_CHANNELS, ALL_CATEGORIES
from utils import fmt_vnd, fmt_number, pct_change_label

st.set_page_config(page_title="Marketing 2026", layout="wide")
st.title("📣 Phân tích Marketing — Facebook Ads 2026")

# ── Load data ──────────────────────────────────────────────────────────────────
ads = load_ads_data()
data = st.session_state.get('data') or load_all_data()
combined = data.get('combined', pd.DataFrame())

if ads.empty:
    st.error("Không tìm thấy dữ liệu ads. Vui lòng đặt file `data/2026_ads.csv`.")
    st.stop()

# Lấy đơn Facebook 2026 đã hoàn thành
fb_completed = get_completed(
    combined[(combined['year'] == 2026) & (combined['channel'] == 'Facebook')]
)
fb_orders = get_order_revenue(fb_completed)

# ── Bộ lọc trang ─────────────────────────────────────────────────────────────
all_accounts = sorted(ads['account'].unique().tolist())
all_months = sorted(ads['month_str'].unique().tolist())

col_f1, col_f2 = st.columns(2)
with col_f1:
    sel_accounts = st.multiselect("Tài khoản quảng cáo", all_accounts, default=all_accounts)
with col_f2:
    sel_months = st.multiselect("Tháng", all_months, default=all_months)

ads_f = ads[ads['account'].isin(sel_accounts) & ads['month_str'].isin(sel_months)] if sel_accounts and sel_months else ads

if ads_f.empty:
    st.warning("Không có dữ liệu phù hợp với bộ lọc.")
    st.stop()

st.markdown("---")

# ── KPI tổng hợp ──────────────────────────────────────────────────────────────
st.subheader("📌 KPI tổng hợp")

total_spend    = ads_f['spend'].sum()
total_imp      = ads_f['impressions'].sum()
total_reach    = ads_f['reach'].sum()
total_purch    = ads_f['purchases'].sum()
total_conv     = ads_f['conversations'].sum()

# Doanh thu Facebook tương ứng các tháng đã lọc
fb_filtered = fb_orders[fb_orders['month_str'].isin(sel_months)] if sel_months else fb_orders
fb_revenue  = fb_filtered['order_revenue'].sum()

roas        = fb_revenue / total_spend if total_spend > 0 else 0
cpp_avg     = total_spend / total_purch if total_purch > 0 else 0
cpm         = total_spend / total_imp * 1000 if total_imp > 0 else 0
conv_rate   = total_purch / total_conv * 100 if total_conv > 0 else 0

k1, k2, k3, k4, k5, k6 = st.columns(6)
k1.metric("💸 Tổng chi phí",       fmt_vnd(total_spend) + " VND")
k2.metric("💰 Doanh thu FB",       fmt_vnd(fb_revenue) + " VND",
          help="Đơn hoàn thành kênh Facebook cùng kỳ")
k3.metric("📈 ROAS",               f"{roas:.2f}x",
          help="Doanh thu Facebook / Chi phí quảng cáo")
k4.metric("🛒 CPP",                fmt_vnd(cpp_avg) + " VND",
          help="Chi phí trên mỗi đơn mua được ghi nhận bởi Facebook")
k5.metric("📢 CPM",                fmt_vnd(cpm) + " VND",
          help="Chi phí / 1,000 lần hiển thị")
k6.metric("💬 Conv→Mua (%)",       f"{conv_rate:.1f}%",
          help="Tỷ lệ chuyển đổi từ hội thoại sang mua hàng")

st.markdown("---")

# ── Section 1: Chi phí theo tháng ─────────────────────────────────────────────
st.subheader("📅 Chi phí quảng cáo theo tháng")

monthly_spend = (
    ads_f.groupby(['month_str', 'account'])
    .agg(spend=('spend', 'sum'), impressions=('impressions', 'sum'),
         reach=('reach', 'sum'), purchases=('purchases', 'sum'),
         conversations=('conversations', 'sum'))
    .reset_index()
)
monthly_spend['spend_m'] = monthly_spend['spend'] / 1e6

fig1 = px.bar(
    monthly_spend, x='month_str', y='spend_m', color='account',
    barmode='stack',
    color_discrete_map=ADS_ACCOUNT_COLORS,
    labels={'spend_m': 'Chi phí (triệu VND)', 'month_str': 'Tháng', 'account': 'Tài khoản'},
    text_auto='.1f',
)
fig1.update_layout(height=380, margin=dict(t=20, b=20), xaxis_title='Tháng')
st.plotly_chart(fig1, use_container_width=True)

st.markdown("---")

# ── Section 2: ROAS theo tháng ────────────────────────────────────────────────
st.subheader("📊 So sánh Chi phí vs Doanh thu Facebook theo tháng")
st.caption("ROAS = Doanh thu kênh Facebook (đơn hoàn thành) / Chi phí quảng cáo Facebook")

monthly_total_spend = ads_f.groupby('month_str')['spend'].sum().reset_index()
monthly_total_spend.columns = ['month_str', 'spend']

fb_monthly_rev = fb_orders.groupby('month_str')['order_revenue'].sum().reset_index()
fb_monthly_rev.columns = ['month_str', 'revenue']

roas_df = monthly_total_spend.merge(fb_monthly_rev, on='month_str', how='left').fillna(0)
roas_df['roas'] = roas_df.apply(
    lambda r: r['revenue'] / r['spend'] if r['spend'] > 0 else 0, axis=1
)
roas_df['spend_m']   = roas_df['spend'] / 1e6
roas_df['revenue_m'] = roas_df['revenue'] / 1e6
roas_df = roas_df.sort_values('month_str')

fig2 = go.Figure()
fig2.add_trace(go.Bar(
    x=roas_df['month_str'], y=roas_df['spend_m'],
    name='Chi phí QC', marker_color='#EF4444',
    text=roas_df['spend_m'].apply(lambda x: f"{x:.1f}M"),
    textposition='inside',
))
fig2.add_trace(go.Bar(
    x=roas_df['month_str'], y=roas_df['revenue_m'],
    name='Doanh thu FB', marker_color='#4267B2',
    text=roas_df['revenue_m'].apply(lambda x: f"{x:.1f}M"),
    textposition='inside',
))
fig2.add_trace(go.Scatter(
    x=roas_df['month_str'], y=roas_df['roas'],
    name='ROAS', mode='lines+markers+text',
    yaxis='y2', line=dict(color='#F59E0B', width=2),
    marker=dict(size=8),
    text=roas_df['roas'].apply(lambda x: f"{x:.1f}x"),
    textposition='top center',
))
fig2.update_layout(
    barmode='group', height=420,
    yaxis=dict(title='Triệu VND'),
    yaxis2=dict(title='ROAS (x)', overlaying='y', side='right', showgrid=False),
    legend=dict(orientation='h', yanchor='bottom', y=1.02, xanchor='right', x=1),
    margin=dict(t=40, b=20),
    hovermode='x unified',
)
st.plotly_chart(fig2, use_container_width=True)

st.markdown("---")

# ── Section 3: Hiệu quả quảng cáo theo ngày ───────────────────────────────────
st.subheader("📉 Xu hướng CPP & CPC hội thoại theo ngày")

daily = (
    ads_f.groupby('date')
    .agg(spend=('spend', 'sum'), purchases=('purchases', 'sum'),
         conversations=('conversations', 'sum'), impressions=('impressions', 'sum'))
    .reset_index()
)
daily['cpp_daily']  = daily.apply(lambda r: r['spend'] / r['purchases'] if r['purchases'] > 0 else None, axis=1)
daily['cpc_daily']  = daily.apply(lambda r: r['spend'] / r['conversations'] if r['conversations'] > 0 else None, axis=1)
daily = daily.sort_values('date')

metric_sel = st.radio("Metric:", ["CPP (Chi phí/đơn)", "CPC hội thoại", "Chi phí theo ngày"], horizontal=True)

fig3 = go.Figure()
if metric_sel == "CPP (Chi phí/đơn)":
    fig3.add_trace(go.Scatter(
        x=daily['date'], y=daily['cpp_daily'],
        mode='lines+markers', name='CPP',
        line=dict(color='#EF4444', width=1.5),
        connectgaps=False,
    ))
    fig3.update_yaxes(title_text='VND')
elif metric_sel == "CPC hội thoại":
    fig3.add_trace(go.Scatter(
        x=daily['date'], y=daily['cpc_daily'],
        mode='lines+markers', name='CPC hội thoại',
        line=dict(color='#6366F1', width=1.5),
        connectgaps=False,
    ))
    fig3.update_yaxes(title_text='VND')
else:
    fig3.add_trace(go.Bar(
        x=daily['date'], y=daily['spend'] / 1e3,
        name='Chi phí (K VND)', marker_color='#4267B2',
    ))
    fig3.update_yaxes(title_text='Nghìn VND')

fig3.update_layout(height=350, margin=dict(t=20, b=20), hovermode='x unified')
st.plotly_chart(fig3, use_container_width=True)

st.markdown("---")

# ── Section 4: Phễu chuyển đổi ────────────────────────────────────────────────
st.subheader("🔽 Phễu chuyển đổi")

col_l, col_r = st.columns([1, 1])

with col_l:
    funnel_vals = [
        int(total_reach),
        int(total_imp),
        int(total_conv),
        int(total_purch),
    ]
    funnel_labels = ['Reach', 'Impressions', 'Conversations', 'Purchases']
    fig4 = go.Figure(go.Funnel(
        y=funnel_labels, x=funnel_vals,
        textinfo='value+percent initial',
        marker=dict(color=['#93C5FD', '#60A5FA', '#3B82F6', '#1D4ED8']),
    ))
    fig4.update_layout(height=320, margin=dict(t=20, b=20))
    st.plotly_chart(fig4, use_container_width=True)

with col_r:
    st.markdown("**Tỷ lệ chuyển đổi từng bước:**")
    steps = [
        ("Reach → Impressions",    total_imp,   total_reach, "lần/người"),
        ("Impressions → Conv",     total_conv,  total_imp,   "%"),
        ("Conv → Purchases (ads)", total_purch, total_conv,  "%"),
    ]
    for label, num, den, unit in steps:
        if den > 0:
            ratio = num / den * (1 if unit == "lần/người" else 100)
            st.metric(label, f"{ratio:.2f}{unit}")
    st.markdown("")
    st.markdown("**Chi phí trên từng bước:**")
    if total_reach > 0:
        st.metric("Chi phí/Reach",        f"{total_spend/total_reach:.0f} VND")
    if total_conv > 0:
        st.metric("Chi phí/Conversation", fmt_vnd(total_spend/total_conv) + " VND")
    if total_purch > 0:
        st.metric("Chi phí/Purchase",     fmt_vnd(total_spend/total_purch) + " VND")

st.markdown("---")

# ── Section 5: Bảng chi tiết theo tài khoản × tháng ──────────────────────────
st.subheader("📋 Chi tiết theo tài khoản & tháng")

detail = (
    ads_f.groupby(['account', 'month_str'])
    .agg(
        spend=('spend', 'sum'),
        impressions=('impressions', 'sum'),
        reach=('reach', 'sum'),
        purchases=('purchases', 'sum'),
        conversations=('conversations', 'sum'),
        comments=('comments', 'sum'),
    )
    .reset_index()
)
detail['CPP']       = detail.apply(lambda r: r['spend']/r['purchases'] if r['purchases'] > 0 else 0, axis=1)
detail['CPC conv']  = detail.apply(lambda r: r['spend']/r['conversations'] if r['conversations'] > 0 else 0, axis=1)
detail['CTR conv']  = detail.apply(lambda r: r['conversations']/r['impressions']*100 if r['impressions'] > 0 else 0, axis=1)

display = detail.rename(columns={
    'account': 'Tài khoản', 'month_str': 'Tháng',
    'spend': 'Chi phí (VND)', 'impressions': 'Impressions',
    'reach': 'Reach', 'purchases': 'Đơn mua (ads)',
    'conversations': 'Hội thoại', 'comments': 'Comments',
}).sort_values(['Tháng', 'Tài khoản'])

display['Chi phí (VND)']    = display['Chi phí (VND)'].apply(lambda x: fmt_vnd(x) + ' VND')
display['CPP']              = display['CPP'].apply(lambda x: fmt_vnd(x) + ' VND')
display['CPC conv']         = display['CPC conv'].apply(lambda x: fmt_vnd(x) + ' VND')
display['CTR conv']         = display['CTR conv'].apply(lambda x: f"{x:.2f}%")
display['Impressions']      = display['Impressions'].apply(fmt_number)
display['Reach']            = display['Reach'].apply(fmt_number)
display['Hội thoại']        = display['Hội thoại'].apply(fmt_number)

st.dataframe(display, use_container_width=True, hide_index=True)

# Footnote
st.caption(
    "⚠️ **Lưu ý:** Doanh thu Facebook lấy từ đơn hoàn thành kênh Facebook trong file orders. "
    "'Purchases' và 'Conversations' là số liệu do Facebook tự ghi nhận (có thể khác với đơn thực tế)."
)
