import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from data_loader import load_all_data, get_completed, get_order_revenue
from config import CATEGORY_COLORS, YEAR_COLORS, MONTHS_IN_DATA, ALL_CHANNELS, ALL_CATEGORIES
from utils import fmt_vnd, fmt_number, pct_change_label

st.set_page_config(page_title="Danh mục & Sản phẩm", layout="wide")
st.title("🛍️ Danh mục & Sản phẩm")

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

# ── Page-level filters ─────────────────────────────────────────────────────────
col_f1, col_f2, col_f3 = st.columns(3)
with col_f1:
    cat_options = ['Tất cả'] + ALL_CATEGORIES
    selected_cat = st.selectbox("Danh mục", cat_options, index=0)
with col_f2:
    top_n = st.number_input("Hiển thị Top N sản phẩm", min_value=5, max_value=50, value=20)
with col_f3:
    rank_by = st.radio("Xếp hạng theo:", ["Doanh thu", "Số lượng"], horizontal=True)

st.markdown("---")

# Apply category filter
if selected_cat != 'Tất cả':
    completed_all = completed_all[completed_all['category'] == selected_cat]
    if completed_all.empty:
        st.warning("Không có dữ liệu phù hợp với bộ lọc hiện tại.")
        st.stop()

# ── Section 1: Category performance ───────────────────────────────────────────
st.subheader("📊 Hiệu suất theo danh mục")

cat_rows = []
for cat in ALL_CATEGORIES:
    for yr in [2025, 2026]:
        if yr in years:
            df_y = completed_all[completed_all['year'] == yr]
            df_cat = df_y[df_y['category'] == cat]
            rev = get_order_revenue(df_cat)['order_revenue'].sum()
            months = MONTHS_IN_DATA.get(yr, 12)
            rev_pm = rev / months
            qty = df_cat['qty'].sum()
            cat_rows.append({
                'Danh mục': cat, 'Năm': str(yr),
                'Rev/tháng (M)': rev_pm / 1e6,
                'Doanh thu': rev, 'Số lượng': qty,
            })

cat_df = pd.DataFrame(cat_rows)
cat_df = cat_df[cat_df['Rev/tháng (M)'] > 0]

if not cat_df.empty:
    fig1 = px.bar(
        cat_df, y='Danh mục', x='Rev/tháng (M)', color='Năm', barmode='group',
        orientation='h',
        color_discrete_map={'2025': YEAR_COLORS[2025], '2026': YEAR_COLORS[2026]},
        labels={'Rev/tháng (M)': 'Doanh thu/tháng (triệu VND)'},
        text_auto='.2f',
    )

    # Growth annotations
    if 2025 in years and 2026 in years:
        for cat in ALL_CATEGORIES:
            sub_25 = cat_df[(cat_df['Danh mục'] == cat) & (cat_df['Năm'] == '2025')]
            sub_26 = cat_df[(cat_df['Danh mục'] == cat) & (cat_df['Năm'] == '2026')]
            if not sub_25.empty and not sub_26.empty:
                old = sub_25['Rev/tháng (M)'].values[0]
                new = sub_26['Rev/tháng (M)'].values[0]
                pct = pct_change_label(old * 1e6, new * 1e6)
                max_x = max(old, new)
                if old > 0:
                    fig1.add_annotation(
                        y=cat, x=max_x * 1.05,
                        text=pct, showarrow=False,
                        font=dict(size=10, color='green' if pct.startswith('+') else 'red'),
                        xanchor='left',
                    )

    fig1.update_layout(height=450, margin=dict(t=20, b=20, r=80))
    st.plotly_chart(fig1, use_container_width=True)

st.markdown("---")

# ── Section 2: Category mix stacked bar ───────────────────────────────────────
st.subheader("📦 Cơ cấu danh mục theo năm")

mix_mode = st.radio("Xem theo:", ["Doanh thu", "Số lượng"], horizontal=True, key="mix_mode")

mix_rows = []
for yr in [2025, 2026]:
    if yr in years:
        df_y = completed_all[completed_all['year'] == yr]
        for cat in ALL_CATEGORIES:
            df_cat = df_y[df_y['category'] == cat]
            if mix_mode == "Doanh thu":
                val = get_order_revenue(df_cat)['order_revenue'].sum() / 1e6
            else:
                val = df_cat['qty'].sum()
            mix_rows.append({'Năm': str(yr), 'Danh mục': cat, 'Giá trị': val})

mix_df = pd.DataFrame(mix_rows)
mix_df = mix_df[mix_df['Giá trị'] > 0]

if not mix_df.empty:
    fig2 = px.bar(
        mix_df, x='Năm', y='Giá trị', color='Danh mục',
        color_discrete_map=CATEGORY_COLORS,
        labels={'Giá trị': 'Triệu VND' if mix_mode == "Doanh thu" else 'Số lượng'},
        barmode='stack',
    )
    fig2.update_layout(height=400, margin=dict(t=20, b=20))
    st.plotly_chart(fig2, use_container_width=True)

st.markdown("---")

# ── Section 3: Top N products ─────────────────────────────────────────────────
st.subheader(f"🏆 Top {top_n} sản phẩm")

prod_group = completed_all.groupby('product_base').agg(
    qty=('qty', 'sum'),
    revenue=('line_revenue', 'sum'),
    sku_count=('sku', 'nunique'),
    avg_price=('unit_price', 'mean'),
    category=('category', 'first'),
).reset_index()

if rank_by == "Doanh thu":
    prod_group = prod_group.sort_values('revenue', ascending=False)
else:
    prod_group = prod_group.sort_values('qty', ascending=False)

top_prods = prod_group.head(top_n).copy()
top_prods['rank'] = range(1, len(top_prods) + 1)

if not top_prods.empty:
    fig3 = px.bar(
        top_prods.sort_values('revenue' if rank_by == "Doanh thu" else 'qty'),
        y='product_base',
        x='revenue' if rank_by == "Doanh thu" else 'qty',
        color='category',
        orientation='h',
        color_discrete_map=CATEGORY_COLORS,
        labels={
            'product_base': 'Sản phẩm',
            'revenue': 'Doanh thu (VND)',
            'qty': 'Số lượng bán',
            'category': 'Danh mục',
        },
        hover_data={'qty': True, 'revenue': ':,.0f', 'avg_price': ':.0f', 'sku_count': True},
    )
    fig3.update_layout(height=max(400, top_n * 22), margin=dict(t=20, b=20, l=20))
    st.plotly_chart(fig3, use_container_width=True)

    # Table below chart
    table_data = top_prods[['rank', 'product_base', 'category', 'qty', 'revenue', 'avg_price', 'sku_count']].copy()
    table_data.columns = ['#', 'Sản phẩm', 'Danh mục', 'Sl bán', 'Doanh thu', 'Giá TB', 'Số SKU']
    table_data['Doanh thu'] = table_data['Doanh thu'].apply(lambda x: fmt_vnd(x) + ' VND')
    table_data['Giá TB'] = table_data['Giá TB'].apply(lambda x: fmt_vnd(x) + ' VND')
    table_data['Sl bán'] = table_data['Sl bán'].apply(fmt_number)
    st.dataframe(table_data, use_container_width=True, hide_index=True)

st.markdown("---")

# ── Section 4: Size distribution (shirt only) ────────────────────────────────
show_size = (selected_cat == 'Áo sơ mi') or (selected_cat == 'Tất cả')

# ── Section 5: Price segment distribution ─────────────────────────────────────
st.subheader("💰 Phân khúc giá")

bands = [0, 100_000, 200_000, 300_000, 400_000, 500_000, 700_000, float('inf')]
labels = ['<100K', '100-200K', '200-300K', '300-400K', '400-500K', '500-700K', '>700K']

completed_all['price_band'] = pd.cut(
    completed_all['unit_price'], bins=bands, labels=labels, right=False
)

band_rev = completed_all.groupby('price_band', observed=True)['line_revenue'].sum().reset_index()
band_rev.columns = ['Band giá', 'Doanh thu']
total_band_rev = band_rev['Doanh thu'].sum()
band_rev['% Doanh thu'] = band_rev['Doanh thu'] / total_band_rev * 100 if total_band_rev > 0 else 0

if not band_rev.empty:
    fig5 = px.bar(
        band_rev, x='Band giá', y='% Doanh thu',
        text=band_rev['% Doanh thu'].apply(lambda x: f"{x:.1f}%"),
        labels={'% Doanh thu': '% Tổng doanh thu', 'Band giá': 'Band giá'},
        color_discrete_sequence=['#378ADD'],
    )
    fig5.update_traces(textposition='outside')
    fig5.update_layout(height=360, yaxis_title='% Doanh thu', margin=dict(t=20, b=20))
    st.plotly_chart(fig5, use_container_width=True)
