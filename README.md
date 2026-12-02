# Job Scan

A Python tool that checks employer career sites for entry-level engineering jobs abroad and reports only the new postings since the last run. Built with Claude.

## What it does
- **Magnet.me (Netherlands):** reads every engineering job listing, keeps only employers on the Dutch IND register of recognised visa sponsors, filters to junior roles in my field, and flags whether Dutch is required.
- **Workday career sites (Netherlands, Finland, Canada):** queries the job boards of large employers (for example KONE) directly and filters to relevant roles.
- **Tracker:** merges the results into one Excel workbook and marks each posting it has not seen before as NEW.

## Run it
```
pip install -r requirements.txt
python run_all.py output_folder
```
