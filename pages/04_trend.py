import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from data_loader import load_all_data, get_completed, get_order_revenue
from config import CHANNEL_COLORS, YEAR_COLORS, ALL_CHANNELS, ALL_CATEGORIES
from utils import fmt_vnd

st.set_page_config(page_title="Xu hướng doanh thu", layout="wide")
st.title("📈 Xu hướng doanh thu")

# ── Filters ────────────────────────────────────────────────────────────────────
filters = st.session_state.get('filters', {
    'years': [2025, 2026], 'channels': ALL_CHANNELS,
    'categories': ALL_CATEGORIES, 'status': 'Đã hoàn thành'
})
data = st.session_state.get('data') or load_all_data()
combined = data.get('combined', pd.DataFrame())

if combined.empty:
    st.error("Không có dữ liệu.")
    st.stop()

years = filters.get('years', [2025, 2026])
channels = filters.get('channels', ALL_CHANNELS)
categories = filters.get('categories', ALL_CATEGORIES)

all_filtered = combined[combined['year'].isin(years)] if years else combined
all_filtered = all_filtered[all_filtered['channel'].isin(channels)] if channels else all_filtered
all_filtered = all_filtered[all_filtered['category'].isin(categories)] if categories else all_filtered

completed_all = get_completed(all_filtered)

if completed_all.empty:
    st.warning("Không có dữ liệu phù hợp với bộ lọc hiện tại.")
    st.stop()

order_rev_all = get_order_revenue(completed_all)

# ── Page-level filters ─────────────────────────────────────────────────────────
col_f1, col_f2, col_f3 = st.columns(3)
with col_f1:
    granularity = st.selectbox("Granularity", ["Theo tháng", "Theo tuần"])
with col_f2:
    show_ma = st.checkbox("Hiển thị Moving Average (3 kỳ)", value=False)
with col_f3:
    metric_choice = st.selectbox("Metric", ["Doanh thu", "Số đơn", "Số lượng sản phẩm", "AOV"])

st.markdown("---")

# ── Build time-series ─────────────────────────────────────────────────────────
def build_ts(yr, granularity, metric):
    df_y = completed_all[completed_all['year'] == yr]
    ord_y = get_order_revenue(df_y)

    if granularity == "Theo tuần":
        ord_y['period'] = ord_y['order_date'].dt.to_period('W').dt.start_time
    else:
        ord_y['period'] = ord_y['order_date'].dt.to_period('M').dt.to_timestamp()

    if metric == "Doanh thu":
        ts = ord_y.groupby('period')['order_revenue'].sum().reset_index()
        ts.columns = ['period', 'value']
        ts['value'] = ts['value'] / 1e6
        ylabel = "Doanh thu (triệu VND)"

    elif metric == "Số đơn":
        ts = ord_y.groupby('period')['order_id'].nunique().reset_index()
        ts.columns = ['period', 'value']
        ylabel = "Số đơn"

    elif metric == "Số lượng sản phẩm":
        qty_df = df_y.copy()
        if granularity == "Theo tuần":
            qty_df['period'] = qty_df['order_date'].dt.to_period('W').dt.start_time
        else:
            qty_df['period'] = qty_df['order_date'].dt.to_period('M').dt.to_timestamp()
        ts = qty_df.groupby('period')['qty'].sum().reset_index()
        ts.columns = ['period', 'value']
        ylabel = "Số lượng"

    elif metric == "AOV":
        rev_ts = ord_y.groupby('period')['order_revenue'].sum()
        cnt_ts = ord_y.groupby('period')['order_id'].nunique()
        ts = (rev_ts / cnt_ts).reset_index()
        ts.columns = ['period', 'value']
        ts['value'] = ts['value'] / 1e3
        ylabel = "AOV (nghìn VND)"

    ts['year'] = yr
    return ts, ylabel


# ── Section 1: Main trend line ────────────────────────────────────────────────
st.subheader(f"📉 Xu hướng {metric_choice}")

all_ts = []
ylabel = metric_choice
for yr in [2025, 2026]:
    if yr in years:
        ts, ylabel = build_ts(yr, granularity, metric_choice)
        all_ts.append(ts)

if all_ts:
    ts_combined = pd.concat(all_ts, ignore_index=True)
    ts_combined['year_str'] = ts_combined['year'].astype(str)

    fig1 = go.Figure()
    for yr in [2025, 2026]:
        if yr in years:
            sub = ts_combined[ts_combined['year'] == yr].sort_values('period')
            color = YEAR_COLORS[yr]
            fig1.add_trace(go.Scatter(
                x=sub['period'], y=sub['value'],
                mode='lines+markers', name=str(yr),
                line=dict(color=color, width=2),
                marker=dict(size=6),
                hovertemplate='%{x|%b %Y}<br>' + ylabel + ': %{y:.2f}<extra>' + str(yr) + '</extra>',
            ))
            if show_ma and len(sub) >= 3:
                ma = sub['value'].rolling(3, min_periods=1).mean()
                fig1.add_trace(go.Scatter(
                    x=sub['period'], y=ma,
                    mode='lines', name=f"MA-3 {yr}",
                    line=dict(color=color, width=1.5, dash='dot'),
                    opacity=0.6,
                ))

    fig1.update_layout(
        height=420, xaxis_title='Thời gian', yaxis_title=ylabel,
        legend_title='Năm', hovermode='x unified', margin=dict(t=20, b=20)
    )
    st.plotly_chart(fig1, use_container_width=True)

st.markdown("---")

# ── Section 2: Stacked area by channel ────────────────────────────────────────
st.subheader("📊 Đóng góp theo kênh theo thời gian (Stacked Area)")

ch_rows = []
for yr in [2025, 2026]:
    if yr in years:
        df_y = get_order_revenue(completed_all[completed_all['year'] == yr])
        if granularity == "Theo tuần":
            df_y['period'] = df_y['order_date'].dt.to_period('W').dt.start_time
        else:
            df_y['period'] = df_y['order_date'].dt.to_period('M').dt.to_timestamp()

        for ch in ALL_CHANNELS:
            ch_sub = df_y[df_y['channel'] == ch].groupby('period')['order_revenue'].sum().reset_index()
            ch_sub.columns = ['period', 'revenue']
            ch_sub['channel'] = ch
            ch_sub['year'] = yr
            ch_rows.append(ch_sub)

if ch_rows:
    ch_ts = pd.concat(ch_rows, ignore_index=True)
    ch_ts['revenue_m'] = ch_ts['revenue'] / 1e6

    fig2 = px.area(
        ch_ts.sort_values('period'), x='period', y='revenue_m', color='channel',
        color_discrete_map=CHANNEL_COLORS,
        labels={'revenue_m': 'Doanh thu (triệu VND)', 'period': 'Thời gian', 'channel': 'Kênh'},
        facet_col='year' if len(years) == 2 else None,
    )
    fig2.update_layout(height=380, hovermode='x unified', margin=dict(t=40, b=20))
    st.plotly_chart(fig2, use_container_width=True)

st.markdown("---")

# ── Section 3: Heatmap — hour × day of week ───────────────────────────────────
st.subheader("🔥 Heatmap — Giờ trong ngày × Ngày trong tuần")
st.caption("Xác định giờ cao điểm để tối ưu lịch trực / đăng bài.")

dow_labels = ['Thứ 2', 'Thứ 3', 'Thứ 4', 'Thứ 5', 'Thứ 6', 'Thứ 7', 'CN']

heatmap_data = all_filtered.copy()
heatmap_data['dow'] = heatmap_data['order_date'].dt.dayofweek
heatmap_data['hour'] = heatmap_data['order_date'].dt.hour
heatmap_grp = heatmap_data.groupby(['dow', 'hour'])['order_id'].nunique().reset_index()
heatmap_grp.columns = ['dow', 'hour', 'orders']

# Pivot to matrix
pivot = heatmap_grp.pivot(index='dow', columns='hour', values='orders').fillna(0)
pivot.index = [dow_labels[i] for i in pivot.index if i < len(dow_labels)]

# Fill missing hours
for h in range(24):
    if h not in pivot.columns:
        pivot[h] = 0
pivot = pivot.sort_index(axis=1)

fig3 = go.Figure(go.Heatmap(
    z=pivot.values,
    x=[f"{h:02d}:00" for h in range(24)],
    y=pivot.index.tolist(),
    colorscale='YlOrRd',
    hoverongaps=False,
    hovertemplate='%{y}<br>%{x}<br>Đơn: %{z}<extra></extra>',
))
fig3.update_layout(
    height=300, xaxis_title='Giờ trong ngày', yaxis_title='',
    margin=dict(t=20, b=20),
)
st.plotly_chart(fig3, use_container_width=True)

st.markdown("---")

# ── Section 4: Monthly peak ───────────────────────────────────────────────────
st.subheader("📅 Tháng cao điểm (Seasonality)")

order_rev_all['month_num'] = order_rev_all['order_date'].dt.month
order_rev_all['month_name'] = order_rev_all['order_date'].dt.strftime('%b')

monthly_total = order_rev_all.groupby(['month_num', 'month_name'])['order_revenue'].sum().reset_index()
monthly_total = monthly_total.sort_values('month_num')
monthly_total['revenue_m'] = monthly_total['order_revenue'] / 1e6

if not monthly_total.empty:
    fig4 = px.bar(
        monthly_total, x='month_name', y='revenue_m',
        text=monthly_total['revenue_m'].apply(lambda x: f"{x:.1f}M"),
        labels={'revenue_m': 'Doanh thu (triệu VND)', 'month_name': 'Tháng'},
        color='revenue_m',
        color_continuous_scale='Blues',
    )
    fig4.update_traces(textposition='outside')
    fig4.update_layout(
        height=360, margin=dict(t=20, b=20),
        coloraxis_showscale=False,
        xaxis=dict(categoryorder='array', categoryarray=monthly_total['month_name'].tolist()),
    )
    st.plotly_chart(fig4, use_container_width=True)
    st.caption("Tổng hợp doanh thu tất cả các năm theo từng tháng để nhận ra mùa vụ.")
