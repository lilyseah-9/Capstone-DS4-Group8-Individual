import streamlit as st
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
    
    # Extract job title from title column (skip leading numbers/special chars, end before numbers or special chars like "(" or "-")
    if 'title' in df.columns:
        import re
        def extract_job_title(x):
            x = str(x)
            # Skip leading non-alphabetic characters
            x = re.sub(r'^[^a-zA-Z]+', '', x)
            # Remove everything from first digit, "(", or "-" onwards
            x = re.sub(r'[\(\-\d].*', '', x)
            return x.strip()
        df['Job Title'] = df['title'].apply(extract_job_title)
    
    # Detect useful columns
    # Prefer explicit `industry` column, then `category`, then fallback detection
    if 'industry' in df.columns:
        industry_col = 'industry'
    elif 'category' in df.columns:
        industry_col = 'category'
    else:
        industry_col = detect_column(df, ["industry", "sector"]) 
    title_col = detect_column(df, ["Job Title"]) or detect_column(df, ["title", "job_title", "position"]) or df.columns[0]
    company_col = detect_column(df, ["company", "employer", "organization"]) or df.columns[1] if len(df.columns)>1 else df.columns[0]
    employment_col = detect_column(df, ["employment", "work_type", "job_type", "type"])
    date_col = parse_date_column(df)
    # Detect categories column (job categories/tags)
    if 'categories' in df.columns:
        categories_col = 'categories'
    else:
        categories_col = detect_column(df, ["categories", "tags"])
    
    # Detect position levels column
    if 'positionLevels' in df.columns:
        position_levels_col = 'positionLevels'
    else:
        position_levels_col = None 
    
    # Parse categories before the form to prepare options
    if categories_col:
        df['_parsed_categories'] = df[categories_col].astype(str).map(parse_categories)
        flat_cats = {c for lst in df['_parsed_categories'].dropna() for c in lst}
        # Remove the redundant string pattern from each item
        # Pattern: "{'id': N, 'category': 'ACTUAL_CATEGORY'}" where N is any number
        import re
        flat_cats = [re.sub(r"^\{'id': \d+, 'category': '(.+?)'\}$", r"\1", c) for c in flat_cats]
        # Remove "..." from each item
        flat_cats = [c.replace("...", "") for c in flat_cats]
        # Replace "nan" with "Unspecified"
        flat_cats = ["Unspecified" if c.lower() == "nan" else c for c in flat_cats]
        # Sort alphabetically, but put "Others" and "Unspecified" at the end
        flat_cats = sorted(set(flat_cats))
        special_items = [item for item in flat_cats if item in ["Others", "Unspecified"]]
        regular_items = [item for item in flat_cats if item not in ["Others", "Unspecified"]]
        flat_cats = regular_items + sorted(special_items)
    
    # Parse position levels before the form to prepare options
    if position_levels_col:
        df['_parsed_position_levels'] = df[position_levels_col].astype(str).map(parse_categories)
        flat_levels = {lvl for lst in df['_parsed_position_levels'].dropna() for lvl in lst}
        flat_levels = ["Unspecified" if str(lvl).lower() == "nan" else str(lvl) for lvl in flat_levels]
        flat_levels = sorted(set(flat_levels))
        special_levels = [item for item in flat_levels if item in ["Others", "Unspecified"]]
        regular_levels = [item for item in flat_levels if item not in ["Others", "Unspecified"]]
        all_levels = regular_levels + sorted(special_levels)
    else:
        all_levels = None
    
    if title_col:
        all_titles = sorted(df[title_col].dropna().astype(str).unique())
    
    if employment_col:
        all_types = sorted(df[employment_col].dropna().astype(str).unique())
    
    if date_col:
        closing_default = None
        try:
            sample = pd.to_datetime(df[date_col], errors='coerce').dropna().min()
            if pd.notna(sample):
                closing_default = sample.date()
        except:
            closing_default = None
    
    # Detect salary column
    if 'average_salary' in df.columns:
        salary_col = 'average_salary'
    else:
        salary_col, df = parse_salary(df)
    
    # Create a form to batch all inputs together
    with st.sidebar.form(key="filter_form"):
        # Job categories (if available)
        selected_categories = None
        if categories_col:
            selected_categories = st.multiselect("Which sectors are you interested in?", flat_cats, default=None)
        
        if all_levels:
            job_levels = st.multiselect("What job levels are you looking for?", all_levels, default=None)
        else:
            job_levels = st.text_input("What kinds of jobs are you looking for? (keywords, comma-separated)")
        
        # Salary slider
        salary_range = st.slider("What monthly salaries do you expect?", min_value=0.0, max_value=100000.0, value=(0.0, 100000.0))
        
        if employment_col:
            emp_types = st.multiselect("What kind of employment do you want?", all_types, default=None)
        else:
            emp_types = st.text_input("What kind of employment do you want? (comma-separated)")
        
        if date_col:
            closing_date = st.date_input("Which jobs are still open for application?", value=closing_default)
        else:
            closing_date = st.date_input("What is the closing date for the search?")
        
        # Company name search filter
        company_search = st.text_input("Search by company name:")
        
        # Submit button for the form
        submitted = st.form_submit_button("Apply filters")

    # Filtering
    filtered = df.copy()

    # (industry-based selection removed per UI changes)

    # Filter by job levels (from positionLevels)
    if all_levels and job_levels:
        filtered = filtered[filtered['_parsed_position_levels'].apply(
            lambda x: any(lvl in x for lvl in job_levels) if isinstance(x, list) else False
        )]
    elif isinstance(job_levels, str) and job_levels.strip():
        kws = [k.strip().lower() for k in job_levels.split(',')]
        mask = False
        if position_levels_col:
            for k in kws:
                mask = mask | filtered[position_levels_col].astype(str).str.lower().str.contains(k, na=False)
            filtered = filtered[mask]

    if emp_types and employment_col:
        filtered = filtered[filtered[employment_col].astype(str).isin(emp_types)]
    elif isinstance(emp_types, str) and emp_types.strip() and employment_col:
        wants = [i.strip().lower() for i in emp_types.split(',')]
        filtered = filtered[filtered[employment_col].astype(str).str.lower().isin(wants)]

    if salary_col and salary_range:
        lo, hi = salary_range
        filtered = filtered[filtered[salary_col].between(lo, hi, inclusive='both')]
    
    # Filter by company name if provided
    if company_search and company_search.strip():
        filtered = filtered[filtered[company_col].astype(str).str.contains(company_search.strip(), case=False, na=False)]
    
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

    # Ranking by salary and company name
    if salary_col:
        displayed = filtered.sort_values(by=[salary_col, company_col], ascending=[False, True])
    else:
        displayed = filtered

    # Show selected categories in main view
    if selected_categories:
        st.markdown("**Selected categories:** " + ", ".join([f"`{c}`" for c in selected_categories]))

    # Display summary cards with key insights
    col1, col2, col3, col4, col5 = st.columns(5)
    
    with col1:
        avg_salary = displayed[salary_col].mean() if salary_col and not displayed.empty else 0
        st.metric("Avg Salary", f"${avg_salary:,.0f}")
    
    with col2:
        total_jobs = len(displayed)
        st.metric("Total Positions", f"{total_jobs:,}")
    
    with col3:
        num_sectors = displayed[categories_col].nunique() if categories_col and not displayed.empty else 0
        st.metric("Sectors Available", num_sectors)
    
    with col4:
        top_title = displayed[title_col].mode()[0] if title_col and not displayed.empty and len(displayed[title_col].mode()) > 0 else "N/A"
        st.metric("Top Job Title", str(top_title)[:20])
    
    with col5:
        num_companies = displayed[company_col].nunique() if not displayed.empty else 0
        st.metric("Companies Hiring", num_companies)

    st.header("Matching jobs")
    # Always use average_salary column for display if it exists in the original data
    if 'average_salary' in df.columns:
        display_salary_col = 'average_salary'
    else:
        display_salary_col = salary_col
    cols_to_show = [c for c in [company_col, title_col, industry_col, employment_col, display_salary_col, date_col] if c]
    if not cols_to_show:
        cols_to_show = list(displayed.columns[:6])

    st.write(f"Showing {len(displayed)} jobs")
    st.dataframe(displayed[cols_to_show].reset_index(drop=True))
    
    # Display highest-paying job titles and most positions available
    if not displayed.empty and title_col and salary_col:
        import plotly.express as px
        
        salary_data = displayed[[title_col, salary_col]].dropna()
        
        if len(salary_data) > 0:
            # Calculate avg salary and count by job title
            title_stats = salary_data.groupby(title_col).agg({
                salary_col: ['mean', 'count']
            }).reset_index()
            title_stats.columns = [title_col, 'Avg Salary', 'Position Count']
            
            col1, col2 = st.columns(2)
            
            # Highest-paying job titles
            with col1:
                st.subheader("Highest-Paying Job Titles (Top 10)")
                top_paying = title_stats.nlargest(10, 'Avg Salary')
                
                fig1 = px.bar(top_paying, x='Avg Salary', y=title_col,
                             labels={'Avg Salary': 'Average Salary ($)'},
                             color='Avg Salary',
                             color_continuous_scale='Greens',
                             orientation='h')
                fig1.update_layout(height=400, showlegend=False, yaxis={'categoryorder': 'total ascending'})
                fig1.update_xaxes(title_text='Average Salary ($)')
                
                st.plotly_chart(fig1, use_container_width=True)
            
            # Most positions available by title
            with col2:
                st.subheader("Most Positions Available (Top 10)")
                most_positions = title_stats.nlargest(10, 'Position Count')
                
                fig2 = px.bar(most_positions, x='Position Count', y=title_col,
                             labels={'Position Count': 'Number of Positions'},
                             color='Position Count',
                             color_continuous_scale='Blues',
                             orientation='h')
                fig2.update_layout(height=400, showlegend=False, yaxis={'categoryorder': 'total ascending'})
                fig2.update_xaxes(title_text='Number of Positions')
                
                st.plotly_chart(fig2, use_container_width=True)
    
    # Display top 50 job titles by number of posts as a circular chart
    if not displayed.empty and title_col:
        import plotly.express as px
        
        # Count occurrences of each job title
        top_titles = displayed[title_col].value_counts().nlargest(50).reset_index()
        top_titles.columns = ['Job Title', 'Number of Posts']
        
        # Calculate percentage
        total_posts = top_titles['Number of Posts'].sum()
        top_titles['Percentage'] = (top_titles['Number of Posts'] / total_posts * 100).round(2)
        
        # Create custom text that only shows percentage when >= 2%
        top_titles['Display Text'] = top_titles.apply(
            lambda row: f"{row['Percentage']:.1f}%" if row['Percentage'] >= 2 else '', axis=1
        )
        
        if not top_titles.empty:
            st.subheader("Top 50 Job Titles")
            
            # Create interactive pie chart with custom hover information
            fig = px.pie(top_titles, values='Number of Posts', names='Job Title', hole=0.3)
            
            fig.update_traces(
                text=top_titles['Display Text'],
                textposition='inside',
                textinfo='text',
                hovertemplate='<b>%{label}</b><br>Posts: %{value}<br>Percentage: %{customdata:.2f}%<extra></extra>',
                customdata=top_titles['Percentage']
            )
            
            fig.update_layout(
                height=600,
                font=dict(size=11),
                title_font_size=16
            )
            
            st.plotly_chart(fig, use_container_width=True)
            
            # Display detailed table below the chart
            with st.expander("View Detailed Table - Top 50 Job Titles"):
                st.dataframe(
                    top_titles[['Job Title', 'Number of Posts', 'Percentage']].reset_index(drop=True),
                    use_container_width=True,
                    hide_index=True
                )

    # Simple export
    if not displayed.empty:
        csv = displayed[cols_to_show].to_csv(index=False).encode('utf-8')
        st.download_button(label="Download filtered results as CSV", data=csv, file_name='filtered_jobs.csv', mime='text/csv')


if __name__ == "__main__":
    main()
