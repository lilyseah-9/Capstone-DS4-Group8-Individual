# Job Market Dashboard (Streamlit)

This small Streamlit app lets an individual filter job listings from `SGJobData.csv` by:

- Industries
- Job keywords / titles
- Salary range
- Employment types
- Closing date

It ranks matching jobs by salary (if a salary-like column is detected).

Run locally:

```bash
python -m pip install -r requirements.txt
streamlit run app.py
```

Notes:
- The app will attempt to detect likely column names (salary, company, title, industry, employment, closing).
- If column names differ, upload a CSV via the app UI instead.
