import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from data_loader import load_all_data, get_completed, get_order_revenue
from config import CHANNEL_COLORS, YEAR_COLORS, MONTHS_IN_DATA, ALL_CHANNELS, ALL_CATEGORIES
from utils import fmt_vnd, fmt_number, pct_change_label

st.set_page_config(page_title="Kênh bán hàng", layout="wide")
st.title("📡 Phân tích kênh bán hàng")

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
col_f1, col_f2 = st.columns(2)
with col_f1:
    view_mode = st.radio("Xem theo:", ["Doanh thu", "Số lượng đơn"], horizontal=True)
with col_f2:
    cancel_threshold = st.slider("Ngưỡng tỷ lệ hủy cảnh báo (%)", 0, 50, 15)

st.markdown("---")

# ── Build per-channel, per-year stats ─────────────────────────────────────────
def channel_year_stats(year):
    df_y = all_filtered[all_filtered['year'] == year]
    comp_y = get_completed(df_y)
    ord_y = get_order_revenue(comp_y)
    months = MONTHS_IN_DATA.get(year, 12)

    stats = {}
    for ch in ALL_CHANNELS:
        ch_ord = ord_y[ord_y['channel'] == ch]
        rev = ch_ord['order_revenue'].sum()
        n_ord = ch_ord['order_id'].nunique()
        aov = rev / n_ord if n_ord > 0 else 0
        rev_pm = rev / months

        ch_all = df_y[df_y['channel'] == ch].drop_duplicates('order_id')
        total = len(ch_all)
        cancelled = ch_all[ch_all['status'] == 'Đã hủy'].shape[0]
        cancel_rate = cancelled / total * 100 if total > 0 else 0

        # Completion rate
        comp_count = ch_all[ch_all['status'] == 'Đã hoàn thành'].shape[0]
        comp_rate = comp_count / total * 100 if total > 0 else 0

        # Total qty
        total_qty = comp_y[comp_y['channel'] == ch]['qty'].sum()

        stats[ch] = {
            'rev': rev, 'n_orders': n_ord, 'aov': aov,
            'rev_per_month': rev_pm, 'cancel_rate': cancel_rate,
            'completion_rate': comp_rate, 'total_qty': total_qty,
        }
    return stats


stats_by_year = {y: channel_year_stats(y) for y in [2025, 2026]}

# ── Section 1: Rev/month grouped bar ─────────────────────────────────────────
st.subheader("📊 Doanh thu/tháng theo kênh (so sánh 2025 vs 2026)")

bar_rows = []
for ch in ALL_CHANNELS:
    for yr in [2025, 2026]:
        if yr in years:
            s = stats_by_year[yr][ch]
            val = s['rev_per_month'] if view_mode == "Doanh thu" else s['n_orders'] / MONTHS_IN_DATA.get(yr, 12)
            bar_rows.append({'Kênh': ch, 'Năm': str(yr), 'Giá trị': val / 1e6 if view_mode == "Doanh thu" else val})

bar_df = pd.DataFrame(bar_rows)
bar_df = bar_df[bar_df['Giá trị'] > 0]

if not bar_df.empty:
    fig1 = px.bar(
        bar_df, x='Kênh', y='Giá trị', color='Năm', barmode='group',
        color_discrete_map={'2025': YEAR_COLORS[2025], '2026': YEAR_COLORS[2026]},
        labels={'Giá trị': 'Triệu VND/tháng' if view_mode == "Doanh thu" else 'Đơn/tháng'},
        text_auto='.2f' if view_mode == "Doanh thu" else '.1f',
    )

    # Add growth % annotations
    for ch in ALL_CHANNELS:
        if 2025 in years and 2026 in years:
            old = stats_by_year[2025][ch]['rev_per_month'] if view_mode == "Doanh thu" else stats_by_year[2025][ch]['n_orders'] / MONTHS_IN_DATA[2025]
            new = stats_by_year[2026][ch]['rev_per_month'] if view_mode == "Doanh thu" else stats_by_year[2026][ch]['n_orders'] / MONTHS_IN_DATA[2026]
            pct = pct_change_label(old, new)
            if old > 0:
                max_val = max(old, new) / 1e6 if view_mode == "Doanh thu" else max(old, new)
                fig1.add_annotation(
                    x=ch, y=max_val * 1.08,
                    text=pct, showarrow=False,
                    font=dict(size=11, color='green' if pct.startswith('+') else 'red')
                )

    fig1.update_layout(height=420, margin=dict(t=40, b=20))
    st.plotly_chart(fig1, use_container_width=True)

st.markdown("---")

# ── Section 2: Cancel rate ─────────────────────────────────────────────────────
st.subheader(f"⚠️ Tỷ lệ hủy đơn theo kênh (ngưỡng cảnh báo: {cancel_threshold}%)")

cancel_rows = []
for ch in ALL_CHANNELS:
    for yr in [2025, 2026]:
        if yr in years:
            rate = stats_by_year[yr][ch]['cancel_rate']
            cancel_rows.append({'Kênh': ch, 'Năm': str(yr), 'Tỷ lệ hủy (%)': rate})

cancel_df = pd.DataFrame(cancel_rows)

if not cancel_df.empty:
    fig2 = go.Figure()
    colors_2025 = YEAR_COLORS[2025]
    colors_2026 = YEAR_COLORS[2026]

    for yr_str, color in [('2025', colors_2025), ('2026', colors_2026)]:
        if int(yr_str) in years:
            sub = cancel_df[cancel_df['Năm'] == yr_str]
            bar_colors = [
                '#EF4444' if v > cancel_threshold else color
                for v in sub['Tỷ lệ hủy (%)']
            ]
            fig2.add_trace(go.Bar(
                name=yr_str, x=sub['Kênh'], y=sub['Tỷ lệ hủy (%)'],
                marker_color=bar_colors, text=sub['Tỷ lệ hủy (%)'].apply(lambda x: f"{x:.1f}%"),
                textposition='outside',
            ))

    fig2.add_hline(
        y=cancel_threshold, line_dash='dash', line_color='orange',
        annotation_text=f'Ngưỡng {cancel_threshold}%',
        annotation_position='top right'
    )
    fig2.update_layout(
        barmode='group', height=400,
        yaxis_title='Tỷ lệ hủy (%)', margin=dict(t=20, b=20)
    )
    st.plotly_chart(fig2, use_container_width=True)

st.markdown("---")

# ── Section 3: Detail table ────────────────────────────────────────────────────
st.subheader("📋 Bảng chi tiết theo kênh")

table_rows = []
for ch in ALL_CHANNELS:
    s25 = stats_by_year[2025][ch]
    s26 = stats_by_year[2026][ch]
    growth = pct_change_label(s25['rev_per_month'], s26['rev_per_month']) if (2025 in years and 2026 in years) else 'N/A'

    row = {'Kênh': ch}
    if 2025 in years:
        row['Doanh thu 2025'] = fmt_vnd(s25['rev'])
        row['Rev/tháng 2025'] = fmt_vnd(s25['rev_per_month'])
    if 2026 in years:
        row['Doanh thu 2026'] = fmt_vnd(s26['rev'])
        row['Rev/tháng 2026'] = fmt_vnd(s26['rev_per_month'])
    if 2025 in years and 2026 in years:
        row['Tăng trưởng'] = growth
    row['Số đơn HT'] = fmt_number(s25['n_orders'] + s26['n_orders'] if (2025 in years and 2026 in years) else s25['n_orders'] if 2025 in years else s26['n_orders'])
    row['Tỷ lệ hủy 2025'] = f"{s25['cancel_rate']:.1f}%" if 2025 in years else '-'
    row['Tỷ lệ hủy 2026'] = f"{s26['cancel_rate']:.1f}%" if 2026 in years else '-'
    row['AOV'] = fmt_vnd(s25['aov'] if 2025 in years else s26['aov'])
    row['Sl SP'] = fmt_number(s25['total_qty'] + s26['total_qty'] if (2025 in years and 2026 in years) else s25['total_qty'] if 2025 in years else s26['total_qty'])
    table_rows.append(row)

detail_df = pd.DataFrame(table_rows)
st.dataframe(detail_df, use_container_width=True, hide_index=True)
