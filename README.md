# JobScan

A Streamlit app that finds entry-level engineering jobs and funded PhD positions, keeps them in one place, and tracks what I've applied to. Built with Claude.

## What it does
- **Five searches:** Netherlands, Germany, Ireland, Nigeria and PhD positions (control, system identification, optimisation, mechatronics).
- **Visa-aware filtering:** keeps only roles a non-EU graduate can realistically get, for example only employers on the Dutch IND sponsor register, and a pay check against the German EU Blue Card minimum.
- **Many sources in one list:** national job boards, company careers sites (Workday, SmartRecruiters), Glassdoor, and university and EURAXESS PhD listings. A headless browser reads sites that block simple requests.
- **Tracker:** add notes, tick roles as applied, and see which roles are new or have closed since the last run.
- **Update list:** re-runs a search, keeps notes and ticks, adds new roles, and moves removed ones to Closed. Ads already checked aren't reopened, so updates are fast.
- **Excel export** of To apply / Applied / Closed with notes.
- **Extensible:** each search is one file in `searches/`; copy `_template.py` to add a new country or field.

## How it's built
- `app.py`: Streamlit frontend
- `core/store.py`: SQLite database (one file, `data/jobs.db`) and Excel export
- `searches/`: one module per search, plus shared scrapers
- `run_search.py`: runs any search from the terminal

## Run it
```
pip install -r requirements.txt
python -m streamlit run app.py
```
On Windows, double-click `Start JobScan.bat`. See `README.txt` for the full user guide.
