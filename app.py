import streamlit as st
import pymysql
import pandas as pd
import plotly.express as px

st.set_page_config(page_title="LUMIÈRE ATELIER 光采美妝選物", layout="wide")
st.title("✨ LUMIÈRE ATELIER 光采美妝選物")
st.caption("Curated Skincare & Makeup Atelier ｜ 精選韓系、日系、法系、美系與台灣美妝保養")

# 連線 TiDB Cloud
def get_connection():
    return pymysql.connect(
        host=st.secrets["tidb"]["host"],
        port=int(st.secrets["tidb"]["port"]),
        user=st.secrets["tidb"]["user"],
        password=st.secrets["tidb"]["password"],
        database=st.secrets["tidb"]["database"],
        ssl={"ssl": {}}
    )

@st.cache_data(ttl=60)
def load_data():
    conn = get_connection()
    try:
        products = pd.read_sql("""
            SELECT c.*, pc.category_name, b.brand_name, b.country
            FROM cosmetics c
            JOIN product_categories pc ON c.category_id = pc.category_id
            JOIN brands b ON c.brand_id = b.brand_id
            ORDER BY c.product_id
        """, conn)
        orders = pd.read_sql("""
            SELECT o.*, cu.customer_name, cu.city, cu.member_level
            FROM orders o
            JOIN customers cu ON o.customer_id = cu.customer_id
        """, conn)
        order_items = pd.read_sql("""
            SELECT oi.*, o.order_date, o.status, c.product_name,
                   pc.category_name, b.brand_name
            FROM order_items oi
            JOIN orders o ON oi.order_id = o.order_id
            JOIN cosmetics c ON oi.product_id = c.product_id
            JOIN product_categories pc ON c.category_id = pc.category_id
            JOIN brands b ON c.brand_id = b.brand_id
        """, conn)
        return products, orders, order_items
    finally:
        conn.close()

st.title("💄 美妝保養品銷售管理資料庫儀表板")
st.caption("Beauty & Skincare Sales Management System ｜ TiDB Cloud × GitHub × Streamlit")

products_df, orders_df, items_df = load_data()
completed_items = items_df[items_df["status"] == "已完成"].copy()
completed_items["subtotal"] = completed_items["quantity"] * completed_items["unit_price"]

# 1. 頂部 KPI 數據卡片
col1, col2, col3, col4 = st.columns(4)
col1.metric("總商品品項數", f"{len(products_df)} 項")
col2.metric("已完成訂單數", f"{len(orders_df[orders_df['status'] == '已完成'])} 筆")
col3.metric("實際總銷售額", f"NT$ {completed_items['subtotal'].sum():,.0f}")
col4.metric("總商品庫存量", f"{products_df['stock_qty'].sum():,} 件")

st.divider()

# 分頁設計
tab1, tab2, tab3 = st.tabs(["🧴 美妝商品目錄展示", "📊 銷售與營運數據分析", "📋 原始資料表檢視"])

# 分頁一：商品圖卡牆
with tab1:
    f_col1, f_col2, f_col3 = st.columns(3)
    with f_col1:
        sel_cat = st.selectbox("篩選商品分類", ["全部"] + sorted(products_df["category_name"].unique().tolist()))
    with f_col2:
        sel_brand = st.selectbox("篩選品牌", ["全部"] + sorted(products_df["brand_name"].unique().tolist()))
    with f_col3:
        sel_skin = st.selectbox("篩選適用膚質", ["全部"] + sorted(products_df["skin_type"].unique().tolist()))

    filtered = products_df.copy()
    if sel_cat != "全部":
        filtered = filtered[filtered["category_name"] == sel_cat]
    if sel_brand != "全部":
        filtered = filtered[filtered["brand_name"] == sel_brand]
    if sel_skin != "全部":
        filtered = filtered[filtered["skin_type"] == sel_skin]

    st.write(f"共找到 **{len(filtered)}** 項符合條件的商品：")

    cols = st.columns(4)
    for idx, row in filtered.reset_index(drop=True).iterrows():
        with cols[idx % 4]:
            with st.container(border=True):
                if pd.notna(row["image_url"]) and row["image_url"]:
                    st.image(row["image_url"], use_container_width=True)
                st.markdown(f"**{row['product_name']}**")
                st.caption(f"{row['brand_name']} ({row['country']}) ｜ {row['category_name']}")
                st.write(f"💰 **NT$ {row['price']:,.0f}** ｜ 庫存：{row['stock_qty']}")
                st.caption(f"膚質：{row['skin_type']} ｜ 容量：{row['volume']}")

# 分頁二：視覺化圖表
with tab2:
    c1, c2 = st.columns(2)
    with c1:
        cat_sales = completed_items.groupby("category_name", as_index=False)["subtotal"].sum()
        fig1 = px.bar(cat_sales, x="category_name", y="subtotal", title="各商品分類實際銷售額 (已完成訂單)",
                      labels={"category_name": "商品分類", "subtotal": "銷售額 (NT$)"}, color="category_name")
        st.plotly_chart(fig1, use_container_width=True)

    with c2:
        brand_sales = completed_items.groupby("brand_name", as_index=False)["subtotal"].sum()
        fig2 = px.pie(brand_sales, names="brand_name", values="subtotal", title="各品牌銷售額佔比", hole=0.4)
        st.plotly_chart(fig2, use_container_width=True)

    c3, c4 = st.columns(2)
    with c3:
        status_cnt = orders_df["status"].value_counts().reset_index()
        status_cnt.columns = ["status", "count"]
        fig3 = px.pie(status_cnt, names="status", values="count", title="訂單狀態分布比例")
        st.plotly_chart(fig3, use_container_width=True)

    with c4:
        top_products = completed_items.groupby("product_name", as_index=False)["quantity"].sum().sort_values("quantity", ascending=False).head(10)
        fig4 = px.bar(top_products, x="quantity", y="product_name", orientation="h", title="熱銷商品 Top 10 (銷售件數)",
                      labels={"quantity": "累計銷售件數", "product_name": "商品名稱"})
        fig4.update_layout(yaxis=dict(autorange="reversed"))
        st.plotly_chart(fig4, use_container_width=True)

# 分頁三：資料表總覽
with tab3:
    table_choice = st.radio("選擇檢視資料表", ["cosmetics (商品表)", "orders (訂單表)", "order_items (訂單明細表)"], horizontal=True)
    if "cosmetics" in table_choice:
        st.dataframe(products_df, use_container_width=True)
    elif "orders (" in table_choice:
        st.dataframe(orders_df, use_container_width=True)
    else:
        st.dataframe(items_df, use_container_width=True)
