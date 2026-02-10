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
    
    # Load default data first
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
            # Skip leading reference numbers (like R0262547, R2R, etc.) and dashes
            x = re.sub(r'^[A-Z]?\d+[A-Z]?\s*-\s*', '', x)
            # Skip any remaining leading non-alphabetic characters
            x = re.sub(r'^[^a-zA-Z]+', '', x)
            # Remove everything from first "("
            x = re.sub(r'\(.*', '', x)
            # For driver positions, keep "Class X" pattern, otherwise remove digits
            if not re.match(r'^Class\s+\d', x):
                x = re.sub(r'\s+\d+.*', '', x)
            # Remove trailing dashes and spaces
            x = x.strip(' -')
            # Remove job reference numbers like #67122 at the end
            x = re.sub(r'\s*#\d+\s*$', '', x)
            # If result is too short (likely just a letter), return empty string
            if len(x) <= 2:
                return "Unspecified"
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
    
    # Add custom CSS for black background and white text
    st.markdown("""
        <style>
        .header-container {
            background-color: black;
            padding: 30px;
            border-radius: 10px;
            margin-bottom: 20px;
        }
        .header-container h1 {
            color: white !important;
            margin: 0 0 20px 0;
        }
        /* Style metrics inside the black container */
        div[data-testid="stVerticalBlock"] > div:has(div.header-container) div[data-testid="stMetricValue"] {
            font-size: 20px;
            color: white !important;
        }
        div[data-testid="stVerticalBlock"] > div:has(div.header-container) div[data-testid="stMetricLabel"] {
            font-size: 12px;
            color: white !important;
        }
        </style>
    """, unsafe_allow_html=True)
    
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
        salary_range = st.slider("What monthly salaries do you expect?", min_value=0, max_value=100000, value=(0, 100000), step=10)
        
        if employment_col:
            emp_types = st.multiselect("What kind of employment do you want?", all_types, default=None)
        else:
            emp_types = st.text_input("What kind of employment do you want? (comma-separated)")
        
        if date_col:
            closing_date = st.date_input("Show jobs closing after this date:", value=closing_default, help="Only jobs with expiry dates AFTER this date will be shown")
        else:
            closing_date = st.date_input("What is the closing date for the search?")
        
        # Submit button for the form
        submitted = st.form_submit_button("Apply filters")
    
    # File uploader after the form
    st.sidebar.markdown("---")
    st.sidebar.markdown("Upload or use the local `SGJobData.csv` file in this folder.")
    uploaded = st.sidebar.file_uploader("Upload CSV (optional)", type=["csv"])
    if uploaded is not None:
        df = pd.read_csv(uploaded)
        # Re-extract job titles for uploaded data
        if 'title' in df.columns:
            import re
            def extract_job_title(x):
                x = str(x)
                x = re.sub(r'^[A-Z]?\d+[A-Z]?\s*-\s*', '', x)
                x = re.sub(r'^[^a-zA-Z]+', '', x)
                x = re.sub(r'\(.*', '', x)
                if not re.match(r'^Class\s+\d', x):
                    x = re.sub(r'\s+\d+.*', '', x)
                x = x.strip(' -')
                x = re.sub(r'\s*#\d+\s*$', '', x)
                if len(x) <= 2:
                    return "Unspecified"
                return x.strip()
            df['Job Title'] = df['title'].apply(extract_job_title)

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

    # Ranking by company name alphabetically
    if company_col:
        displayed = filtered.sort_values(by=company_col, ascending=True)
    else:
        displayed = filtered
    
    # Calculate all metrics from sidebar-filtered data (before company/title search)
    avg_salary = displayed[salary_col].mean() if salary_col and not displayed.empty else 0
    total_jobs = len(displayed)
    
    # Get specific job posting with highest application-to-vacancy ratio (most competitive)
    if title_col and not displayed.empty and 'metadata_totalNumberJobApplication' in displayed.columns and 'numberOfVacancies' in displayed.columns:
        # Work with individual rows, not grouped data
        ratio_data = displayed[[company_col, title_col, 'metadata_totalNumberJobApplication', 'numberOfVacancies']].copy()
        ratio_data = ratio_data.dropna()
        
        if len(ratio_data) > 0:
            # Filter only rows with vacancies > 0 to avoid division by zero
            ratio_data = ratio_data[ratio_data['numberOfVacancies'] > 0]
            
            if len(ratio_data) > 0:
                # Calculate ratio for each individual row
                ratio_data['ratio'] = ratio_data['metadata_totalNumberJobApplication'] / ratio_data['numberOfVacancies']
                # Find the row with the highest ratio
                max_idx = ratio_data['ratio'].idxmax()
                most_competitive = ratio_data.loc[max_idx, title_col]
                most_competitive_company = ratio_data.loc[max_idx, company_col]
                most_competitive_ratio = ratio_data.loc[max_idx, 'ratio']
                most_competitive_apps = ratio_data.loc[max_idx, 'metadata_totalNumberJobApplication']
                most_competitive_vacancies = ratio_data.loc[max_idx, 'numberOfVacancies']
            else:
                most_competitive = "N/A"
                most_competitive_company = "N/A"
                most_competitive_ratio = 0
                most_competitive_apps = 0
                most_competitive_vacancies = 0
        else:
            most_competitive = "N/A"
            most_competitive_company = "N/A"
            most_competitive_ratio = 0
            most_competitive_apps = 0
            most_competitive_vacancies = 0
    else:
        most_competitive = "N/A"
        most_competitive_company = "N/A"
        most_competitive_ratio = 0
        most_competitive_apps = 0
        most_competitive_vacancies = 0
    
    num_companies = displayed[company_col].nunique() if not displayed.empty else 0
    
    # Create and render the header HTML with filtered stats
    header_html = f"""
    <div class="header-container">
        <h1 style="color: white; margin: 0 0 20px 0;">Job Market Dashboard</h1>
        <div style="display: flex; justify-content: space-between; gap: 20px;">
            <div style="flex: 1;">
                <p style="color: white; font-size: 18px; margin: 0;">Avg Salary</p>
                <p style="color: white; font-size: 25px; font-weight: bold; margin: 0;">${avg_salary:,.0f}</p>
            </div>
            <div style="flex: 1;">
                <p style="color: white; font-size: 18px; margin: 0;">Total Positions</p>
                <p style="color: white; font-size: 25px; font-weight: bold; margin: 0;">{total_jobs:,}</p>
            </div>
            <div style="flex: 1;">
                <p style="color: white; font-size: 18px; margin: 0;">Companies Hiring</p>
                <p style="color: white; font-size: 25px; font-weight: bold; margin: 0;">{num_companies}</p>
            </div>
            <div style="flex: 1;">
                <p style="color: white; font-size: 18px; margin: 0;">Most Competitive</p>
                <p style="color: white; font-size: 25px; font-weight: bold; margin: 0 0 5px 0;">{str(most_competitive)}</p>
                <p style="color: white; font-size: 13px; margin: 0 0 3px 0;">{str(most_competitive_company)}</p>
                <p style="color: white; font-size: 13px; margin: 0;">{most_competitive_ratio:.1f} apps / vacancy</p>
            </div>
        </div>
    </div>
    """
    
    st.markdown(header_html, unsafe_allow_html=True)

    # Show selected categories in main view
    if selected_categories:
        st.markdown("**Selected categories:** " + ", ".join([f"`{c}`" for c in selected_categories]))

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
                showlegend=True
            )
            
            st.plotly_chart(fig, use_container_width=True)
            
            # Display detailed table below the chart
            with st.expander("View Detailed Table - Top 50 Job Titles"):
                st.dataframe(
                    top_titles[['Job Title', 'Number of Posts', 'Percentage']].reset_index(drop=True),
                    use_container_width=True,
                    hide_index=True
                )
    
    # Display highest-paying job titles and highest-paying companies
    if not displayed.empty and title_col and salary_col:
        import plotly.express as px
        
        salary_data = displayed[[title_col, salary_col]].dropna()
        company_salary_data = displayed[[company_col, salary_col]].dropna()
        
        if len(salary_data) > 0:
            # Calculate avg salary and count by job title
            title_stats = salary_data.groupby(title_col).agg({
                salary_col: ['mean', 'count']
            }).reset_index()
            title_stats.columns = [title_col, 'Avg Salary', 'Position Count']
            
            # Calculate avg salary by company
            company_stats = company_salary_data.groupby(company_col).agg({
                salary_col: ['mean', 'count']
            }).reset_index()
            company_stats.columns = [company_col, 'Avg Salary', 'Position Count']
            
            # Highest-paying job titles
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
    
    # Display top 50 hiring companies by number of job postings
    if not displayed.empty and company_col:
        import plotly.express as px
        
        # Count occurrences of each company
        top_companies = displayed[company_col].value_counts().nlargest(50).reset_index()
        top_companies.columns = ['Company', 'Number of Posts']
        
        # Calculate percentage
        total_company_posts = top_companies['Number of Posts'].sum()
        top_companies['Percentage'] = (top_companies['Number of Posts'] / total_company_posts * 100).round(2)
        
        # Create custom text that only shows percentage when >= 2%
        top_companies['Display Text'] = top_companies.apply(
            lambda row: f"{row['Percentage']:.1f}%" if row['Percentage'] >= 2 else '', axis=1
        )
        
        if not top_companies.empty:
            st.subheader("Top 50 Hiring Companies")
            
            # Create interactive pie chart with custom hover information
            fig_companies = px.pie(top_companies, values='Number of Posts', names='Company', hole=0.3)
            
            fig_companies.update_traces(
                text=top_companies['Display Text'],
                textposition='inside',
                textinfo='text',
                hovertemplate='<b>%{label}</b><br>Posts: %{value}<br>Percentage: %{customdata:.2f}%<extra></extra>',
                customdata=top_companies['Percentage']
            )
            
            fig_companies.update_layout(
                height=600,
                font=dict(size=11),
                showlegend=True
            )
            
            st.plotly_chart(fig_companies, use_container_width=True)
            
            # Display detailed table below the chart
            with st.expander("View Detailed Table - Top 50 Hiring Companies"):
                st.dataframe(
                    top_companies[['Company', 'Number of Posts', 'Percentage']].reset_index(drop=True),
                    use_container_width=True,
                    hide_index=True
                )
    
    # Display highest-paying companies
    if not displayed.empty and title_col and salary_col:
        import plotly.express as px
        
        company_salary_data = displayed[[company_col, salary_col]].dropna()
        
        if len(company_salary_data) > 0:
            # Calculate avg salary by company
            company_stats = company_salary_data.groupby(company_col).agg({
                salary_col: ['mean', 'count']
            }).reset_index()
            company_stats.columns = [company_col, 'Avg Salary', 'Position Count']
            
            # Highest-paying companies
            st.subheader("Highest-Paying Companies (Top 10)")
            top_paying_companies = company_stats.nlargest(10, 'Avg Salary')
            
            fig2 = px.bar(top_paying_companies, x='Avg Salary', y=company_col,
                         labels={'Avg Salary': 'Average Salary ($)', company_col: 'Company Name'},
                         color='Avg Salary',
                         color_continuous_scale='Blues',
                         orientation='h')
            fig2.update_layout(height=400, showlegend=False, yaxis={'categoryorder': 'total ascending'})
            fig2.update_xaxes(title_text='Average Salary ($)')
            
            st.plotly_chart(fig2, use_container_width=True)
    
    # Display competitive job openings by views and applications
    col_view, col_app = st.columns(2)
    
    # (1) Competitive job openings by views
    with col_view:
        if not displayed.empty and title_col and 'metadata_totalNumberOfView' in displayed.columns:
            import plotly.express as px
            
            # Aggregate views by job title
            view_data = displayed[[title_col, 'metadata_totalNumberOfView']].dropna()
            if len(view_data) > 0:
                title_views = view_data.groupby(title_col).agg({
                    'metadata_totalNumberOfView': 'sum'
                }).reset_index()
                title_views.columns = [title_col, 'Total Views']
                
                # Get top 20 most viewed job titles
                top_viewed = title_views.nlargest(20, 'Total Views')
                
                if not top_viewed.empty:
                    st.subheader("Most Viewed Job Openings")
                    
                    # Create treemap visualization
                    fig_views = px.treemap(top_viewed, 
                                          path=[title_col], 
                                          values='Total Views',
                                          color='Total Views',
                                          color_continuous_scale='YlOrRd')
                    
                    fig_views.update_traces(
                        textposition='middle center',
                        textfont_size=11,
                        hovertemplate='<b>%{label}</b><br>Total Views: %{value:,}<extra></extra>'
                    )
                    
                    fig_views.update_layout(
                        height=500,
                        margin=dict(l=0, r=0, t=30, b=0)
                    )
                    
                    st.plotly_chart(fig_views, use_container_width=True)
    
    # (2) Competitive job openings by applications per vacancy ratio
    with col_app:
        if not displayed.empty and title_col and 'metadata_totalNumberJobApplication' in displayed.columns and 'numberOfVacancies' in displayed.columns:
            import plotly.express as px
            
            # Calculate average applications per vacancy for each job title
            app_data = displayed[[title_col, 'metadata_totalNumberJobApplication', 'numberOfVacancies']].dropna()
            if len(app_data) > 0:
                # Filter only rows with vacancies > 0
                app_data = app_data[app_data['numberOfVacancies'] > 0]
                
                if len(app_data) > 0:
                    # Group by title and calculate totals
                    title_stats = app_data.groupby(title_col).agg({
                        'metadata_totalNumberJobApplication': 'sum',
                        'numberOfVacancies': 'sum'
                    }).reset_index()
                    
                    # Calculate ratio (average applications per vacancy)
                    title_stats['Apps per Vacancy'] = title_stats['metadata_totalNumberJobApplication'] / title_stats['numberOfVacancies']
                    
                    # Get top 20 by ratio
                    top_competitive = title_stats.nlargest(20, 'Apps per Vacancy')
                    
                    if not top_competitive.empty:
                        st.subheader("Competitive Job Openings by Applications")
                        
                        # Create treemap visualization
                        fig_apps = px.treemap(top_competitive, 
                                             path=[title_col], 
                                             values='Apps per Vacancy',
                                             color='Apps per Vacancy',
                                             color_continuous_scale='RdPu')
                        
                        fig_apps.update_traces(
                            textposition='middle center',
                            textfont_size=11,
                            hovertemplate='<b>%{label}</b><br>Apps per Vacancy: %{value:.1f}<extra></extra>'
                        )
                        
                        fig_apps.update_layout(
                            height=500,
                            margin=dict(l=0, r=0, t=30, b=0)
                        )
                        
                        st.plotly_chart(fig_apps, use_container_width=True)
    
    st.header("Matching jobs")
    
    # Define columns to show with their original names and display names
    cols_mapping = {
        company_col: 'Company Name',
        title_col: 'Job Title',
        'average_salary': 'Average Salary ($)',
        'salary_minimum': 'Min Salary',
        'salary_maximum': 'Max Salary',
        'minimumYearsExperience': 'Min Experience (Yr)',
        'numberOfVacancies': 'No. of Vacancy',
        date_col: 'Closing Date'
    }
    
    # Select only columns that exist in the dataframe
    cols_to_show = [col for col in cols_mapping.keys() if col in displayed.columns]
    
    if not cols_to_show:
        cols_to_show = list(displayed.columns[:6])

    # Company search filter under Matching Jobs
    company_search = st.text_input("Search by company name:", key="company_search_matching")
    if company_search and company_search.strip():
        # Split search term into words and check if all words appear in company name
        search_words = company_search.strip().lower().split()
        mask = displayed[company_col].astype(str).str.lower().apply(
            lambda x: all(word in x for word in search_words)
        )
        displayed = displayed[mask]
    
    # Job title search filter under Matching Jobs
    title_search = st.text_input("Search by job title:", key="title_search_matching")
    if title_search and title_search.strip():
        # Split search term into words and check if all words appear in job title
        search_words = title_search.strip().lower().split()
        mask = displayed[title_col].astype(str).str.lower().apply(
            lambda x: all(word in x for word in search_words)
        )
        displayed = displayed[mask]

    st.write(f"Showing {len(displayed)} jobs")
    
    # Create display dataframe with renamed columns
    display_df = displayed[cols_to_show].copy()
    display_df.rename(columns=cols_mapping, inplace=True)
    
    # Reset index to start from 1
    display_df = display_df.reset_index(drop=True)
    display_df.index = display_df.index + 1
    
    st.dataframe(
        display_df,
        use_container_width=True,
        hide_index=False,
        height=600
    )
    
    # Simple export
    if not displayed.empty:
        csv = display_df.to_csv(index=False).encode('utf-8')
        st.download_button(label="Download filtered results as CSV", data=csv, file_name='filtered_jobs.csv', mime='text/csv')


if __name__ == "__main__":
    main()
