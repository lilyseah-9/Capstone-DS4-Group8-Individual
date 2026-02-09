ls -la app.pyimport streamlit as st
import pandas as pd
from datetime import datetime
import os
import ast


def detect_column(df, keywords):
    cols = [c for c in df.columns if any(k.lower() in c.lower() for k in keywords)]
    return cols[0] if cols else None


def parse_salary(df):
    # Find salary-like columns
    salary_col = detect_column(df, ["salary", "pay", "compensation"]) 
    if not salary_col:
        return None, df

    # Try to coerce to numeric, handle ranges like "3000-5000"
    s = df[salary_col].astype(str).str.replace(',','')
    def to_num(x):
        x = x.strip()
        if x == '' or x.lower() in ['nan','none']:
            return None
        if '-' in x:
            parts = [p for p in x.split('-') if p.strip().replace('.','',1).isdigit()]
            try:
                nums = [float(p) for p in parts]
                return sum(nums)/len(nums) if nums else None
            except:
                return None
        try:
            return float(x)
        except:
            # extract digits
            import re
            m = re.search(r"\d+[\d,.]*", x)
            if m:
                return float(m.group(0).replace(',',''))
            return None

    df['_parsed_salary'] = s.apply(to_num)
    return '_parsed_salary', df


def parse_date_column(df):
    date_col = detect_column(df, ["expiryDate", "closing", "deadline", "end_date", "close_date", "apply_by"])
    return date_col


def parse_categories(val):
    if pd.isna(val):
        return []
    if isinstance(val, (list, tuple)):
        return [str(v).strip() for v in val if str(v).strip()]
    if isinstance(val, str):
        s = val.strip()
        if s == '':
            return []
        # Try to parse Python/JSON-like lists
        try:
            parsed = ast.literal_eval(s)
            if isinstance(parsed, (list, tuple)):
                return [str(v).strip() for v in parsed if str(v).strip()]
        except Exception:
            pass
        for sep in ['|', ';', '/', ',']:
            if sep in s:
                parts = [p.strip() for p in s.split(sep) if p.strip()]
                if parts:
                    return parts
        return [s]
    return [str(val)]


def main():
    st.set_page_config(page_title="Job Market Dashboard", layout="wide")
    st.title("Job Market Dashboard")

    st.markdown("Upload or use the local `SGJobData.csv` file in this folder.")

    uploaded = st.file_uploader("Upload CSV (optional)", type=["csv"])
    if uploaded is not None:
        df = pd.read_csv(uploaded)
    else:
        local_path = os.path.join(os.getcwd(), "SGJobData.csv")
        if os.path.exists(local_path):
            df = pd.read_csv(local_path)
        else:
            st.warning("No CSV provided and `SGJobData.csv` not found in the working directory.")
            st.stop()

    st.sidebar.header("Your profile / search filters")

    # Detect useful columns
    # Prefer explicit `industry` column, then `category`, then fallback detection
    if 'industry' in df.columns:
        industry_col = 'industry'
    elif 'category' in df.columns:
        industry_col = 'category'
    else:
        industry_col = detect_column(df, ["industry", "sector"]) 
    title_col = detect_column(df, ["title", "job_title", "position"]) or df.columns[0]
    company_col = detect_column(df, ["company", "employer", "organization"]) or df.columns[1] if len(df.columns)>1 else df.columns[0]
    employment_col = detect_column(df, ["employment", "work_type", "job_type", "type"])
    date_col = parse_date_column(df)
    # Detect categories column (job categories/tags)
    if 'categories' in df.columns:
        categories_col = 'categories'
    else:
        categories_col = detect_column(df, ["categories", "tags"]) 

    # User inputs

    if title_col:
        all_titles = sorted(df[title_col].dropna().astype(str).unique())
        job_titles = st.sidebar.multiselect("What job titles are you looking for?", all_titles, default=None)
    else:
        job_titles = st.sidebar.text_input("What kinds of jobs are you looking for? (keywords, comma-separated)")

    # Job categories (if available)
    selected_categories = None
    if categories_col:
        # parse categories into lists and expose available options
        df['_parsed_categories'] = df[categories_col].astype(str).map(parse_categories)
        flat_cats = sorted({c for lst in df['_parsed_categories'].dropna() for c in lst})
        # Remove the redundant string pattern from each item
        # Pattern: "{'id': N, 'category': 'ACTUAL_CATEGORY'}" where N is any number
        import re
        flat_cats = [re.sub(r"^\{'id': \d+, 'category': '(.+?)'\}$", r"\1", c) for c in flat_cats]
        # Remove "..." from each item
        flat_cats = [c.replace("...", "") for c in flat_cats]
        
        selected_categories = st.sidebar.multiselect("What types of jobs are you interested in?", flat_cats, default=None)

    # Salary
    salary_col, df = parse_salary(df)
    if salary_col:
        # Filter out extreme outliers using percentiles
        valid_salaries = df[salary_col].dropna()
        if valid_salaries.any():
            min_sal = float(valid_salaries.quantile(0.01))  # 1st percentile
            max_sal = float(valid_salaries.quantile(0.99))  # 99th percentile
        else:
            min_sal = 0.0
            max_sal = 100000.0
        salary_range = st.sidebar.slider("What range of salaries do you expect?", min_value=float(min_sal), max_value=float(max_sal), value=(min_sal, max_sal))
    else:
        st.sidebar.warning("No salary-like column detected; salary filtering and ranking will be disabled.")
        salary_range = None

    if employment_col:
        all_types = sorted(df[employment_col].dropna().astype(str).unique())
        emp_types = st.sidebar.multiselect("What employment types do you want?", all_types, default=None)
    else:
        emp_types = st.sidebar.text_input("What employment types do you want? (comma-separated)")

    if date_col:
        closing_default = None
        try:
            sample = pd.to_datetime(df[date_col], errors='coerce').dropna().min()
            if pd.notna(sample):
                closing_default = sample.date()
        except:
            closing_default = None
        closing_date = st.sidebar.date_input("What is the closing date for the search? (select a date)", value=closing_default)
    else:
        closing_date = st.sidebar.date_input("What is the closing date for the search?")

    st.sidebar.button("Apply filters")

    # Filtering
    filtered = df.copy()

    # (industry-based selection removed per UI changes)

    if isinstance(job_titles, list) and job_titles:
        filtered = filtered[filtered[title_col].astype(str).isin(job_titles)]
    elif isinstance(job_titles, str) and job_titles.strip():
        kws = [k.strip().lower() for k in job_titles.split(',')]
        mask = False
        for k in kws:
            mask = mask | filtered[title_col].astype(str).str.lower().str.contains(k, na=False)
        filtered = filtered[mask]

    if emp_types and employment_col:
        filtered = filtered[filtered[employment_col].astype(str).isin(emp_types)]
    elif isinstance(emp_types, str) and emp_types.strip() and employment_col:
        wants = [i.strip().lower() for i in emp_types.split(',')]
        filtered = filtered[filtered[employment_col].astype(str).str.lower().isin(wants)]

    if salary_col and salary_range:
        lo, hi = salary_range
        filtered = filtered[filtered[salary_col].between(lo, hi, inclusive='both')]

    # Filter by categories if selected
    if categories_col and selected_categories:
        if '_parsed_categories' not in filtered.columns:
            filtered['_parsed_categories'] = filtered[categories_col].astype(str).map(parse_categories)
        def has_any(lst):
            try:
                # Keyword matching: check if any selected category is a substring of any category in the list
                return any(any(sel.lower() in cat.lower() for cat in lst) for sel in selected_categories)
            except Exception:
                return False
        filtered = filtered[filtered['_parsed_categories'].apply(has_any)]

    if date_col and closing_date:
        try:
            cd = pd.to_datetime(closing_date)
            filtered_dates = pd.to_datetime(filtered[date_col], errors='coerce')
            # Select rows where expiry date is greater than the selected closing date
            filtered = filtered[filtered_dates > cd]
        except:
            pass

    # Ranking by salary
    if salary_col:
        displayed = filtered.sort_values(by=salary_col, ascending=False)
    else:
        displayed = filtered

    # Show selected categories in main view
    if selected_categories:
        st.markdown("**Selected categories:** " + ", ".join([f"`{c}`" for c in selected_categories]))

    st.header("Matching jobs")
    cols_to_show = [c for c in [company_col, title_col, industry_col, employment_col, salary_col, date_col] if c]
    if not cols_to_show:
        cols_to_show = list(displayed.columns[:6])

    st.write(f"Showing {len(displayed)} jobs")
    st.dataframe(displayed[cols_to_show].reset_index(drop=True))

    # Simple export
    if not displayed.empty:
        csv = displayed[cols_to_show].to_csv(index=False).encode('utf-8')
        st.download_button(label="Download filtered results as CSV", data=csv, file_name='filtered_jobs.csv', mime='text/csv')


if __name__ == "__main__":
    main()
