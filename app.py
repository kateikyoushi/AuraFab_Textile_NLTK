# app.py
# AuraFab Textile - English to SQL BI Demo with Rule-based + Optional LLM Translator

import streamlit as st
import sqlite3
import pandas as pd
import nltk
from nltk import word_tokenize
import re
from typing import Dict, List, Tuple, Optional

# Optional: LLM support (OpenAI)
try:
    from openai import OpenAI
    OPENAI_AVAILABLE = True
except ImportError:
    OPENAI_AVAILABLE = False

# Make sure NLTK data is available (first run may download)
try:
    nltk.data.find("tokenizers/punkt")
except LookupError:
    nltk.download("punkt")

# Fallback tokenization function
def simple_tokenize(text: str) -> List[str]:
    return text.split()

# ==============================
# ERD / SCHEMA DESCRIPTION
# ==============================
ERD_TEXT = """
You are an assistant that writes SQL for a SQLite database for AuraFab Textile.

Tables and columns:

departments(
  department_id INTEGER PRIMARY KEY,
  department_name TEXT,
  manager_name TEXT,
  budget REAL
)

employees(
  employee_id INTEGER PRIMARY KEY,
  first_name TEXT,
  last_name TEXT,
  department_id INTEGER,
  position TEXT,
  hire_date DATE,
  salary REAL,
  email TEXT
)

customers(
  customer_id INTEGER PRIMARY KEY,
  customer_name TEXT,
  customer_type TEXT, -- 'Retail', 'Corporate', 'Wholesale'
  contact_person TEXT,
  email TEXT,
  phone TEXT,
  country TEXT,
  city TEXT,
  registration_date DATE,
  credit_limit REAL
)

products(
  product_id INTEGER PRIMARY KEY,
  product_name TEXT,
  category TEXT, -- 'Premium Fabrics', 'Ready-Made Garments', 'Home Textiles'
  sub_category TEXT,
  unit_price REAL,
  cost_price REAL,
  material_type TEXT, -- 'Cotton', 'Polyester', 'Linen', 'Blend'
  is_eco_friendly INTEGER, -- 0 or 1
  stock_quantity INTEGER,
  reorder_level INTEGER
)

suppliers(
  supplier_id INTEGER PRIMARY KEY,
  supplier_name TEXT,
  material_supplied TEXT,
  country TEXT,
  contact_person TEXT,
  email TEXT,
  phone TEXT,
  rating REAL,
  on_time_delivery_rate REAL
)

inventory(
  inventory_id INTEGER PRIMARY KEY,
  product_id INTEGER,
  warehouse_location TEXT,
  quantity_on_hand INTEGER,
  last_restock_date DATE,
  supplier_id INTEGER
)

orders(
  order_id INTEGER PRIMARY KEY,
  customer_id INTEGER,
  order_date DATE,
  delivery_date DATE,
  order_status TEXT, -- 'Pending', 'Processing', 'Shipped', 'Delivered', 'Cancelled'
  total_amount REAL,
  payment_status TEXT, -- 'Paid', 'Pending', 'Partial'
  sales_person_id INTEGER
)

order_items(
  order_item_id INTEGER PRIMARY KEY,
  order_id INTEGER,
  product_id INTEGER,
  quantity INTEGER,
  unit_price REAL,
  discount_percent REAL,
  line_total REAL
)

production_records(
  production_id INTEGER PRIMARY KEY,
  product_id INTEGER,
  production_date DATE,
  quantity_produced INTEGER,
  machine_hours REAL,
  material_waste_kg REAL,
  energy_consumption_kwh REAL,
  downtime_hours REAL,
  supervisor_id INTEGER
)

quality_control(
  qc_id INTEGER PRIMARY KEY,
  production_id INTEGER,
  inspection_date DATE,
  inspector_id INTEGER,
  defect_count INTEGER,
  total_inspected INTEGER,
  defect_rate REAL,
  quality_grade TEXT,
  remarks TEXT
)

Important joins:
- employees.department_id -> departments.department_id
- orders.customer_id -> customers.customer_id
- orders.sales_person_id -> employees.employee_id
- order_items.order_id -> orders.order_id
- order_items.product_id -> products.product_id
- inventory.product_id -> products.product_id
- inventory.supplier_id -> suppliers.supplier_id
- production_records.product_id -> products.product_id
- production_records.supervisor_id -> employees.employee_id
- quality_control.production_id -> production_records.production_id
- quality_control.inspector_id -> employees.employee_id

Write a single SELECT query (no comments) that answers the question.
Use SQLite syntax.
Do not use backticks, only double quotes for aliases if needed.
"""

# ==============================
# Caching and DB Access
# ==============================
@st.cache_resource
def get_connection(db_path: str):
    # SQLite connection; safe for Streamlit via cache_resource
    return sqlite3.connect(db_path, check_same_thread=False)

@st.cache_data(show_spinner=False)
def get_schema_info(_conn) -> Dict:
    schema = {"tables": {}, "columns": {}, "column_to_table": {}}
    cursor = _conn.cursor()
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
    tables = [row[0] for row in cursor.fetchall()]

    for t in tables:
        cursor.execute(f"PRAGMA table_info({t})")
        cols = cursor.fetchall()
        col_names = [c[1] for c in cols]
        schema["tables"][t] = col_names
        for c in col_names:
            schema["column_to_table"].setdefault(c.lower(), set()).add(t)
            schema["columns"].setdefault(t, []).append(c)
    return schema

# ==============================
# Rule-based Translation Setup
# ==============================
AGG_KEYWORDS = {
    "total": "SUM",
    "sum": "SUM",
    "average": "AVG",
    "avg": "AVG",
    "mean": "AVG",
    "count": "COUNT",
    "number": "COUNT",
    "how many": "COUNT"
}

ORDER_KEYWORDS = {
    "top": "DESC",
    "highest": "DESC",
    "most": "DESC",
    "bottom": "ASC",
    "lowest": "ASC",
    "least": "ASC"
}

BUSINESS_SYNONYMS = {
    # Measures
    "sales": ("orders", "total_amount"),
    "revenue": ("orders", "total_amount"),
    "amount": ("orders", "total_amount"),
    "orders": ("orders", "order_id"),
    "quantity": ("order_items", "quantity"),
    "items": ("order_items", "quantity"),
    "defect rate": ("quality_control", "defect_rate"),
    "defects": ("quality_control", "defect_rate"),
    "material waste": ("production_records", "material_waste_kg"),
    "waste": ("production_records", "material_waste_kg"),
    "production": ("production_records", "quantity_produced"),
    "inventory": ("inventory", "quantity_on_hand"),

    # Dimensions
    "product": ("products", "product_name"),
    "products": ("products", "product_name"),
    "product category": ("products", "category"),
    "category": ("products", "category"),
    "customer": ("customers", "customer_name"),
    "customers": ("customers", "customer_name"),
    "customer type": ("customers", "customer_type"),
    "region": ("customers", "country"),
    "country": ("customers", "country"),
    "city": ("customers", "city"),
    "department": ("departments", "department_name"),
    "employee": ("employees", "employee_id"),
    "salesperson": ("employees", "employee_id"),
    "supplier": ("suppliers", "supplier_name"),
    "warehouse": ("inventory", "warehouse_location"),
    "quality grade": ("quality_control", "quality_grade"),
}

JOIN_TEMPLATES = {
    "orders": {
        "customers": "orders.customer_id = customers.customer_id",
        "employees": "orders.sales_person_id = employees.employee_id",
        "order_items": "orders.order_id = order_items.order_id",
    },
    "order_items": {
        "orders": "order_items.order_id = orders.order_id",
        "products": "order_items.product_id = products.product_id",
    },
    "inventory": {
        "products": "inventory.product_id = products.product_id",
        "suppliers": "inventory.supplier_id = suppliers.supplier_id",
    },
    "production_records": {
        "products": "production_records.product_id = products.product_id",
        "employees": "production_records.supervisor_id = employees.employee_id",
    },
    "quality_control": {
        "production_records": "quality_control.production_id = production_records.production_id",
        "employees": "quality_control.inspector_id = employees.employee_id",
    }
}

def detect_limit(tokens: List[str]) -> Optional[int]:
    for i, t in enumerate(tokens):
        if t.lower() == "top" and i + 1 < len(tokens):
            if tokens[i + 1].isdigit():
                return int(tokens[i + 1])
    return None

def detect_order_direction(tokens: List[str]) -> Optional[str]:
    text = " ".join(t.lower() for t in tokens)
    for k, direction in ORDER_KEYWORDS.items():
        if k in text:
            return direction
    return None

def detect_aggregation(tokens: List[str]) -> Optional[str]:
    text = " ".join(t.lower() for t in tokens)
    for k, agg in AGG_KEYWORDS.items():
        if k in text:
            return agg
    return None

def guess_measure_and_dimension(question: str, schema: Dict) -> Tuple[Tuple[str, str], Optional[Tuple[str, str]]]:
    q_lower = question.lower()
    measure = None
    dimension = None

    for phrase, (tbl, col) in BUSINESS_SYNONYMS.items():
        if phrase in q_lower:
            if phrase in [
                "sales", "revenue", "amount", "orders", "quantity",
                "items", "defect rate", "defects", "material waste",
                "waste", "production", "inventory"
            ]:
                measure = (tbl, col)
                break

    if measure is None:
        if "order" in q_lower or "sales" in q_lower or "revenue" in q_lower:
            measure = ("orders", "total_amount")
        elif "employee" in q_lower or "salary" in q_lower:
            measure = ("employees", "salary")
        else:
            measure = ("customers", "customer_id")

    if dimension is None:
        if "product category" in q_lower or "category" in q_lower:
            dimension = ("products", "category")
        elif "product" in q_lower:
            dimension = ("products", "product_name")
        elif "customer type" in q_lower:
            dimension = ("customers", "customer_type")
        elif "customer" in q_lower:
            dimension = ("customers", "customer_name")
        elif "country" in q_lower or "region" in q_lower:
            dimension = ("customers", "country")
        elif "department" in q_lower:
            dimension = ("departments", "department_name")
        elif "warehouse" in q_lower:
            dimension = ("inventory", "warehouse_location")
        elif "quality grade" in q_lower or "grade" in q_lower:
            dimension = ("quality_control", "quality_grade")
        elif "order status" in q_lower or "status" in q_lower:
            dimension = ("orders", "order_status")

    return measure, dimension

def build_joins(main_table: str, tables_needed: List[str]) -> str:
    joins = []
    for t in tables_needed:
        if t == main_table:
            continue
        added = False
        if main_table in JOIN_TEMPLATES and t in JOIN_TEMPLATES[main_table]:
            cond = JOIN_TEMPLATES[main_table][t]
            joins.append(f"JOIN {t} ON {cond}")
            added = True
        else:
            if t in JOIN_TEMPLATES:
                for other, cond in JOIN_TEMPLATES[t].items():
                    if other == main_table:
                        joins.append(f"JOIN {t} ON {cond}")
                        added = True
                        break
        if not added:
            joins.append(f"JOIN {t}")
    return "\n    ".join(joins)

def translate_rule_based(question: str, schema: Dict) -> Tuple[str, str]:
    try:
        tokens = word_tokenize(question)
    except LookupError:
        tokens = simple_tokenize(question)
    agg_func = detect_aggregation(tokens)
    limit = detect_limit(tokens)
    order_dir = detect_order_direction(tokens)

    measure, dimension = guess_measure_and_dimension(question, schema)
    measure_table, measure_col = measure
    dimension_table, dimension_col = (dimension if dimension else (None, None))

    tables_needed = {measure_table}
    select_parts = []
    group_by_parts = []

    if agg_func:
        alias = f"{agg_func.lower()}_{measure_col}"
        select_parts.append(f"{agg_func}({measure_table}.{measure_col}) AS {alias}")
    else:
        select_parts.append(f"{measure_table}.{measure_col}")

    if dimension_table and dimension_col:
        tables_needed.add(dimension_table)
        select_parts.insert(0, f"{dimension_table}.{dimension_col}")
        group_by_parts.append(f"{dimension_table}.{dimension_col}")

    fact_priority = [
        "order_items", "orders", "production_records",
        "quality_control", "inventory"
    ]
    main_table = measure_table
    for f in fact_priority:
        if f in tables_needed:
            main_table = f
            break

    other_tables = [t for t in tables_needed if t != main_table]
    join_clause = build_joins(main_table, other_tables)

    where_clauses = []
    q_lower = question.lower()
    if "delivered" in q_lower and "orders" in tables_needed:
        where_clauses.append("orders.order_status = 'Delivered'")
    if "paid" in q_lower and "orders" in tables_needed:
        where_clauses.append("orders.payment_status = 'Paid'")
    if "eco" in q_lower or "sustainable" in q_lower:
        if "products" in tables_needed or "product" in q_lower:
            tables_needed.add("products")
            where_clauses.append("products.is_eco_friendly = 1")

    where_sql = ""
    if where_clauses:
        where_sql = "WHERE " + " AND ".join(where_clauses)

    group_sql = ""
    if group_by_parts:
        group_sql = "GROUP BY " + ", ".join(group_by_parts)

    order_sql = ""
    if agg_func and order_dir:
        alias = f"{agg_func.lower()}_{measure_col}"
        order_sql = f"ORDER BY {alias} {order_dir}"
    elif dimension_table and dimension_col:
        order_sql = f"ORDER BY {dimension_table}.{dimension_col}"

    limit_sql = ""
    if limit is not None:
        limit_sql = f"LIMIT {limit}"

    sql = f"""
SELECT
    {", ".join(select_parts)}
FROM
    {main_table}
    {join_clause}
{where_sql}
{group_sql}
{order_sql}
{limit_sql};
""".strip()

    explanation = []
    if agg_func:
        explanation.append(f"Aggregation: {agg_func} on {measure_table}.{measure_col}.")
    else:
        explanation.append(f"Selecting {measure_table}.{measure_col} without aggregation.")
    if dimension_table and dimension_col:
        explanation.append(f"Grouping by {dimension_table}.{dimension_col}.")
    if where_clauses:
        explanation.append("Filters: " + " AND ".join(where_clauses) + ".")
    if order_dir:
        explanation.append(f"Ordering results in {order_dir} order.")
    if limit is not None:
        explanation.append(f"Limiting to top {limit} rows.")
    return sql, " ".join(explanation)

# ==============================
# Optional LLM Translation
# ==============================
def translate_with_llm(question: str, erd_text: str, api_key: str) -> str:
    client = OpenAI(api_key=api_key)
    prompt = erd_text + "\n\nQuestion: " + question + "\nSQL:"
    response = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[
            {"role": "system", "content": "You are an expert SQL generator for a SQLite BI database."},
            {"role": "user", "content": prompt},
        ],
        temperature=0.0,
    )
    sql = response.choices[0].message.content.strip()
    # Remove possible code fences
    sql = re.sub(r"``````", "", sql).strip()
    return sql

# ==============================
# Visualization Logic
# ==============================
def visualize(question: str, df: pd.DataFrame):
    q = question.lower()

    # If nothing to plot
    if df is None or df.empty or len(df.columns) == 0:
        st.info("No data to visualize.")
        return

    # 1-col result: just table
    if len(df.columns) == 1:
        st.info("Single-column result; table view only.")
        return

    # Try to distinguish dimension vs measure: assume first is dimension, others numeric
    dim_col = df.columns[0]
    numeric_cols = df.select_dtypes(include=["number"]).columns.tolist()
    numeric_cols = [c for c in numeric_cols if c != dim_col]

    if not numeric_cols:
        st.info("No numeric columns detected; table view only.")
        return

    # Common patterns:
    # - "by" + something -> bar chart by category
    if "by" in q and len(numeric_cols) == 1:
        st.bar_chart(df.set_index(dim_col)[numeric_cols[0]])
        return

    # Time series: if there is a date-like column and "over time" or "trend"
    date_like_cols = [c for c in df.columns if "date" in c.lower()]
    if ("over time" in q or "trend" in q or "daily" in q or "monthly" in q) and date_like_cols:
        date_col = date_like_cols[0]
        try:
            tmp = df.copy()
            tmp[date_col] = pd.to_datetime(tmp[date_col])
            tmp = tmp.set_index(date_col)
            st.line_chart(tmp[numeric_cols])
            return
        except Exception:
            pass

    # If asking for "distribution", "share", "percentage" -> pie-like bar
    if "distribution" in q or "share" in q or "percentage" in q:
        # Pie is not native; show normalized bar as proxy
        col = numeric_cols[0]
        tmp = df.set_index(dim_col)[col]
        tmp = tmp / tmp.sum()
        st.bar_chart(tmp)
        st.caption("Normalized bar chart (distribution).")
        return

    # Production/defect/quality -> likely line or bar by product or grade
    if any(k in q for k in ["production", "defect", "quality"]):
        st.bar_chart(df.set_index(dim_col)[numeric_cols[0]])
        return

    # Inventory-level questions: bar per product/warehouse
    if "inventory" in q or "stock" in q:
        st.bar_chart(df.set_index(dim_col)[numeric_cols[0]])
        return

    # Fallback: bar of first numeric vs dim
    st.bar_chart(df.set_index(dim_col)[numeric_cols[0]])

# ==============================
# Streamlit UI
# ==============================
def main():
    st.set_page_config(page_title="AuraFab Textile BI - English to SQL", layout="wide")

    st.title("AuraFab Textile BI: English → SQL")
    st.markdown(
        """
Use **natural language** to query the AuraFab Textile database.  
The app supports:
- Rule-based NLTK translator
- Optional LLM-based translator aware of the ERD
- Appropriate visualizations per question
        """
    )

    # Sidebar: Connection + Mode
    st.sidebar.header("Database Connection (Mock)")
    st.sidebar.text_input("Host", value="localhost")
    st.sidebar.text_input("Port", value="5432")
    st.sidebar.text_input("Username", value="user")
    st.sidebar.text_input("Password", type="password", value="password")
    st.sidebar.text_input("Database Name", value="aurafab_textile.db")

    db_path = "aurafab_textile.db"
    conn = get_connection(db_path)
    schema = get_schema_info(conn)

    st.sidebar.header("Translation Engine")
    mode = st.sidebar.radio(
        "Choose translation mode:",
        ["Rule-based (NLTK)", "LLM-assisted (optional)"],
        index=0,
    )

    api_key = None
    if mode == "LLM-assisted (optional)":
        if not OPENAI_AVAILABLE:
            st.sidebar.error("openai package not installed. Run: pip install openai")
        else:
            api_key = st.sidebar.text_input(
                "OpenAI API Key (for LLM mode)", value="", type="password"
            )

    with st.expander("View ERD / Schema (for reference)", expanded=False):
        for t, cols in schema["tables"].items():
            st.markdown(f"**{t}**")
            st.code(", ".join(cols), language="text")

    st.subheader("Ask a Business Question")

    example_questions = [
        # Sales / Orders
        "Total sales by product category",
        "Total sales by customer",
        "Top 10 customers by total sales",
        "Total sales by country",
        "Count of orders by order status",
        "Average order amount by customer type",
        # Inventory / Suppliers
        "Total inventory quantity by product",
        "Inventory levels by warehouse",
        "Average supplier rating by country",
        # Production / Quality
        "Total production quantity by product",
        "Average material waste by product category",
        "Average defect rate by quality grade",
        "Total defect count by product",
        # Employees / Departments
        "Average salary by department",
        "Number of employees by department",
    ]

    col1, col2 = st.columns([3, 2])
    with col1:
        user_question = st.text_input(
            "Type your question:",
            value="Total sales by product category",
            key="user_question",
        )
    with col2:
        selected_example = st.selectbox(
            "Or choose an example:",
            [""] + example_questions,
            key="example_selector",
        )
        if selected_example:
            user_question = selected_example

    run_btn = st.button("Translate and Run Query", type="primary")

    if run_btn:
        if not user_question.strip():
            st.warning("Please enter or select a question.")
            return

        with st.spinner("Generating SQL and running query..."):
            # Generate SQL
            if mode.startswith("LLM") and OPENAI_AVAILABLE and api_key:
                try:
                    sql_query = translate_with_llm(user_question, ERD_TEXT, api_key)
                    explanation = "SQL generated by LLM using ERD-aware prompt."
                except Exception as e:
                    st.error(f"LLM translation failed, falling back to rule-based. Error: {e}")
                    sql_query, explanation = translate_rule_based(user_question, schema)
            else:
                sql_query, explanation = translate_rule_based(user_question, schema)

            st.markdown("### Generated SQL")
            st.code(sql_query, language="sql")

            st.markdown("### Translation Explanation")
            st.write(explanation)

            # Execute
            try:
                df = pd.read_sql_query(sql_query, conn)
            except Exception as e:
                st.error(f"Error executing query: {e}")
                return

            st.markdown("### Result Table")
            st.dataframe(df, use_container_width=True)

            st.markdown("### Visualization")
            visualize(user_question, df)

    st.markdown("---")
    st.markdown(
        """
**For your CIS 216 report:**

- The **example questions** are all aligned with the AuraFab ERD and use actual tables/columns listed above.  
- The **rule-based engine** uses NLTK tokenization + keyword matching to map questions to measures/dimensions and then to SQL.  
- The **LLM mode** (optional) uses an ERD-aware system prompt so the model generates valid SQLite queries for the exact schema.  
- Visualization logic chooses bar charts for grouping questions, line charts for temporal trends, and normalized bars for distributions.
        """
    )

if __name__ == "__main__":
    main()