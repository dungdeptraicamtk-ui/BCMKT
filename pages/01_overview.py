import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from data_loader import load_all_data, get_completed, get_order_revenue, apply_filters
from config import CHANNEL_COLORS, CATEGORY_COLORS, YEAR_COLORS, MONTHS_IN_DATA, ALL_CHANNELS, ALL_CATEGORIES
from utils import fmt_vnd, fmt_number, pct_change_label

st.set_page_config(page_title="Tổng quan", layout="wide")
st.title("📋 Tổng quan kinh doanh")

# ── Filters ────────────────────────────────────────────────────────────────────
filters = st.session_state.get('filters', {
    'years': [2025, 2026],
    'channels': ALL_CHANNELS,
    'categories': ALL_CATEGORIES,
    'status': 'Đã hoàn thành',
})
data = st.session_state.get('data') or load_all_data()
combined = data.get('combined', pd.DataFrame())

if combined.empty:
    st.error("Không có dữ liệu.")
    st.stop()

years = filters.get('years', [2025, 2026])
channels = filters.get('channels', ALL_CHANNELS)
categories = filters.get('categories', ALL_CATEGORIES)

# All orders for cancel rate
all_filtered = combined[combined['year'].isin(years)] if years else combined
all_filtered = all_filtered[all_filtered['channel'].isin(channels)] if channels else all_filtered
all_filtered = all_filtered[all_filtered['category'].isin(categories)] if categories else all_filtered

completed_all = get_completed(all_filtered)
if completed_all.empty:
    st.warning("Không có dữ liệu phù hợp với bộ lọc hiện tại.")
    st.stop()

order_rev_all = get_order_revenue(completed_all)

# ── KPI helpers ────────────────────────────────────────────────────────────────
def year_kpis(year):
    df_y = all_filtered[all_filtered['year'] == year]
    comp_y = get_completed(df_y)
    ord_rev_y = get_order_revenue(comp_y)
    rev = ord_rev_y['order_revenue'].sum()
    n_orders = ord_rev_y['order_id'].nunique()
    aov = rev / n_orders if n_orders > 0 else 0
    months = MONTHS_IN_DATA.get(year, 12)
    rev_per_month = rev / months if months > 0 else 0

    # Cancel rate
    all_orders_y = df_y.drop_duplicates('order_id')
    total_y = len(all_orders_y)
    cancelled_y = all_orders_y[all_orders_y['status'] == 'Đã hủy'].shape[0]
    cancel_rate = cancelled_y / total_y * 100 if total_y > 0 else 0

    return {
        'rev': rev, 'n_orders': n_orders, 'aov': aov,
        'rev_per_month': rev_per_month, 'cancel_rate': cancel_rate
    }

kpi = {y: year_kpis(y) for y in [2025, 2026]}

total_rev = order_rev_all['order_revenue'].sum()
total_orders = order_rev_all['order_id'].nunique()
total_aov = total_rev / total_orders if total_orders > 0 else 0
all_dedup = all_filtered.drop_duplicates('order_id')
total_cancelled = all_dedup[all_dedup['status'] == 'Đã hủy'].shape[0]
total_cancel_rate = total_cancelled / len(all_dedup) * 100 if len(all_dedup) > 0 else 0

# ── Row 1: KPI cards ───────────────────────────────────────────────────────────
st.subheader("📌 Chỉ số tổng hợp")
c1, c2, c3, c4 = st.columns(4)

# Delta: rev/tháng 2026 vs 2025
rev_pm_25 = kpi[2025]['rev_per_month']
rev_pm_26 = kpi[2026]['rev_per_month']
delta_rev = pct_change_label(rev_pm_25, rev_pm_26) if (2025 in years and 2026 in years) else None

orders_25 = kpi[2025]['n_orders'] / MONTHS_IN_DATA.get(2025, 12)
orders_26 = kpi[2026]['n_orders'] / MONTHS_IN_DATA.get(2026, 12)
delta_orders = pct_change_label(orders_25, orders_26) if (2025 in years and 2026 in years) else None

delta_aov = pct_change_label(kpi[2025]['aov'], kpi[2026]['aov']) if (2025 in years and 2026 in years) else None
delta_cancel = pct_change_label(kpi[2025]['cancel_rate'], kpi[2026]['cancel_rate']) if (2025 in years and 2026 in years) else None

with c1:
    st.metric(
        "💰 Tổng doanh thu",
        fmt_vnd(total_rev) + " VND",
        delta=delta_rev,
        help="Rev/tháng: 2026 vs 2025"
    )
with c2:
    st.metric(
        "📦 Đơn hoàn thành",
        fmt_number(total_orders),
        delta=delta_orders,
        help="Đơn/tháng: 2026 vs 2025"
    )
with c3:
    st.metric(
        "🧾 AOV",
        fmt_vnd(total_aov) + " VND",
        delta=delta_aov,
        help="Giá trị đơn TB: 2026 vs 2025"
    )
with c4:
    st.metric(
        "❌ Tỷ lệ hủy",
        f"{total_cancel_rate:.1f}%",
        delta=delta_cancel,
        delta_color="inverse",
        help="Tỷ lệ hủy: 2026 vs 2025"
    )

st.markdown("---")

# ── Row 2: Donut charts ────────────────────────────────────────────────────────
st.subheader("🥧 Tỷ trọng doanh thu")
col_left, col_right = st.columns(2)

with col_left:
    ch_rev = order_rev_all.groupby('channel')['order_revenue'].sum().reset_index()
    ch_rev.columns = ['channel', 'revenue']
    ch_rev = ch_rev[ch_rev['revenue'] > 0]
    if not ch_rev.empty:
        fig_ch = px.pie(
            ch_rev, values='revenue', names='channel',
            title='Theo kênh bán hàng',
            color='channel', color_discrete_map=CHANNEL_COLORS,
            hole=0.45,
        )
        fig_ch.update_traces(textposition='outside', textinfo='percent+label')
        fig_ch.update_layout(height=380, showlegend=True, margin=dict(t=40, b=20))
        st.plotly_chart(fig_ch, use_container_width=True)

with col_right:
    cat_rev = order_rev_all.groupby('category')['order_revenue'].sum().reset_index()
    cat_rev.columns = ['category', 'revenue']
    cat_rev = cat_rev[cat_rev['revenue'] > 0]
    if not cat_rev.empty:
        fig_cat = px.pie(
            cat_rev, values='revenue', names='category',
            title='Theo danh mục sản phẩm',
            color='category', color_discrete_map=CATEGORY_COLORS,
            hole=0.45,
        )
        fig_cat.update_traces(textposition='outside', textinfo='percent+label')
        fig_cat.update_layout(height=380, showlegend=True, margin=dict(t=40, b=20))
        st.plotly_chart(fig_cat, use_container_width=True)

st.markdown("---")

# ── Row 3: Monthly grouped bar ─────────────────────────────────────────────────
st.subheader("📅 Doanh thu theo tháng (2025 vs 2026)")

monthly_rev = order_rev_all.groupby(['year', 'month_str'])['order_revenue'].sum().reset_index()
monthly_rev['month_num'] = monthly_rev['month_str'].str[-2:].astype(int)
monthly_rev['month_label'] = pd.to_datetime(monthly_rev['month_str']).dt.strftime('%b')

# Only show months with data in both years if both selected
if len(years) == 2:
    months_25 = set(monthly_rev[monthly_rev['year'] == 2025]['month_num'])
    months_26 = set(monthly_rev[monthly_rev['year'] == 2026]['month_num'])
    common_months = months_25 & months_26
    if common_months:
        monthly_rev = monthly_rev[monthly_rev['month_num'].isin(common_months)]

monthly_rev = monthly_rev.sort_values(['month_num', 'year'])
monthly_rev['revenue_m'] = monthly_rev['order_revenue'] / 1e6

if not monthly_rev.empty:
    fig_monthly = px.bar(
        monthly_rev,
        x='month_label', y='revenue_m',
        color='year', barmode='group',
        color_discrete_map={2025: YEAR_COLORS[2025], 2026: YEAR_COLORS[2026]},
        labels={'revenue_m': 'Doanh thu (triệu VND)', 'month_label': 'Tháng', 'year': 'Năm'},
        title='Doanh thu theo tháng',
        text_auto='.1f',
    )
    fig_monthly.update_layout(
        height=420, xaxis_title='Tháng', yaxis_title='Triệu VND',
        legend_title='Năm', margin=dict(t=40, b=20)
    )
    st.plotly_chart(fig_monthly, use_container_width=True)
else:
    st.warning("Không có dữ liệu tháng chung giữa 2 năm.")

st.markdown("---")

# ── Row 4: Summary table by channel ───────────────────────────────────────────
st.subheader("📊 Tổng hợp theo kênh bán hàng")

all_dedup_status = all_filtered.drop_duplicates('order_id')
channel_stats = []
for ch in order_rev_all['channel'].unique():
    ch_comp = order_rev_all[order_rev_all['channel'] == ch]
    rev = ch_comp['order_revenue'].sum()
    n_ord = ch_comp['order_id'].nunique()
    aov_ch = rev / n_ord if n_ord > 0 else 0

    ch_all = all_dedup_status[all_dedup_status['channel'] == ch]
    total_ch = len(ch_all)
    cancelled_ch = ch_all[ch_all['status'] == 'Đã hủy'].shape[0]
    cancel_ch = cancelled_ch / total_ch * 100 if total_ch > 0 else 0

    share = rev / total_rev * 100 if total_rev > 0 else 0

    channel_stats.append({
        'Kênh': ch,
        'Doanh thu': rev,
        'Số đơn': n_ord,
        'AOV': aov_ch,
        'Tỷ lệ hủy (%)': cancel_ch,
        'Tỷ trọng (%)': share,
    })

ch_df = pd.DataFrame(channel_stats).sort_values('Doanh thu', ascending=False)


def highlight_cancel(row):
    color = 'background-color: #fff3cd' if row['Tỷ lệ hủy (%)'] > 15 else ''
    return [color] * len(row)

# Apply style while values are still numeric
styled = ch_df.style.apply(highlight_cancel, axis=1).format({
    'Doanh thu': lambda x: fmt_vnd(x) + ' VND',
    'AOV':       lambda x: fmt_vnd(x) + ' VND',
    'Số đơn':    lambda x: fmt_number(x),
    'Tỷ lệ hủy (%)': '{:.1f}%',
    'Tỷ trọng (%)':  '{:.1f}%',
})
st.dataframe(styled, use_container_width=True, hide_index=True)
