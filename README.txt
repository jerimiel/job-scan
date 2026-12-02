JOBSCAN
=======

One app for your job and PhD searches: it finds the roles, shows them in a table, lets you
add notes and tick the ones you've applied to, and re-runs the searches for you.

Your data lives in  data\jobs.db  (one file). Back it up by copying it.
An Excel copy is written to  data\<search>_jobs.xlsx  after each search, and the app has a
"Download Excel" button.


ONE-TIME SETUP (Windows)
------------------------
1. Install Python 3 from https://www.python.org/downloads/
   On the first installer screen, tick "Add python.exe to PATH".
2. Have Google Chrome or Microsoft Edge installed (Edge comes with Windows). Some sites
   only let a real browser in, so JobScan opens a hidden Chrome/Edge window to read them.
3. Unzip this folder somewhere permanent, e.g.
   C:\Users\<you>\Documents\JobScan


EVERY DAY USE
-------------
Double-click  "Start JobScan.bat".  Your browser opens the app.
(It checks/installs the packages it needs each time - about a minute the first time.)
Keep the black window open while using the app; close it to stop.

- Search (top left)     choose which search to look at.
- To apply tab          roles still listed that you haven't applied to. Filter by category,
                        "Only new", a text search, or minimum fit.
- Applied (tick box)    tick it and the role moves to the Applied tab with today's date.
- Notes                 double-click the cell and type. Saves automatically.
- Open ↗                opens the ad.
- Update list           searches again: keeps everything (notes, ticks), adds new roles (NEW),
                        moves roles that disappeared to Closed. Later runs are faster because
                        ads already assessed aren't opened again.
- Clear and start over  wipes the list and searches from scratch (asks first; keeps Applied
                        unless you choose otherwise).
- Download Excel        To apply / Applied / Closed with your notes.

First run from scratch: Netherlands ~25 min, Germany ~35 min, Ireland ~12 min,
Nigeria ~12 min, PhD ~45 min (it reads every EURAXESS offer once a week).
Later "Update list" runs are shorter (roughly 5-20 min each): ads already assessed
aren't reopened. Weekly is plenty - running searches non-stop can get you
temporarily blocked by the sites.


WHAT EACH SEARCH COVERS
-----------------------
Netherlands  Only employers on the IND recognised-sponsor register (they can sponsor your
             highly-skilled-migrant permit). Sources: Magnet.me; ASML, Philips, NXP, Shell,
             Signify, Vanderlande, Stedin and Lely careers sites; Glassdoor.
             Categories: Apply first (English ad, no Dutch needed) / English ad, Dutch
             required / Dutch-language ad.

Germany      EU Blue Card - any employer can hire you; minimum pay EUR 45,934 (2026, recent
             graduates / shortage jobs incl. engineers). Sources: Arbeitsagentur (national
             job board), StepStone, Bosch careers site, Glassdoor. "Blue card pay" checks the
             advertised or estimated salary. Get your degrees checked on anabin first.
             For StepStone and Glassdoor the language is judged from the job title only
             ("not stated (open ad)") - open the ad to confirm.

Ireland      Critical Skills permit (employer applies; min EUR 40,904 with a relevant degree).
             Sources: Intel, Analog Devices, Stryker, Medtronic, Abbott, J&J, Takeda, Lilly,
             Pfizer, Roquette, Ipsen careers sites; gradireland; Jobs.ie; Glassdoor.
             Northern Ireland (UK) and permit-ineligible roles (operators, apprentices) are
             dropped. Smaller firms may not be set up to sponsor - ask early.

Nigeria      Graduate trainee schemes and entry-level (0-2 yrs) engineering. Sources:
             Jobberman, MyJobMag, HotNigerianJobs (newest ~450), Shell, Diageo and Chevron
             careers sites, Glassdoor. "Pay / month" from the ad or Glassdoor's estimate.
             "Glassdoor" column opens a Glassdoor search for that employer.

PhD          Control & system ID, optimisation (engineering), mechatronics and product
             development - Europe (+ Australia where listed). "Topic" shows which area(s).
             Sources: AcademicTransfer (all Dutch universities), ETH Zurich, EPFL, KTH/Lund/
             Uppsala, NTNU, jobs.ac.uk (UK), AcademicPositions, EURAXESS (EU-wide), IEEE CSS
             job forum (skipped if your network can't reach it).
             Sorted by what the application asks for:
               1 - CV + motivation letter      2 - Needs referees
               3 - Needs finished thesis       4 - Needs publications
               Check the ad - requirements not listed in the ad
             A position goes in the highest category it triggers. Read automatically from the
             ad text - open the ad before relying on it. UK studentships that only say "apply
             via the portal" go in 2 (UK portals need 2-3 references). "Eligibility" flags UK
             studentships for UK/home students only.

UK jobs are not included: without the under-26 new-entrant rate the minimum salary is
GBP 41,700, which very few entry-level engineering jobs pay.


NOT COVERED - CHECK THESE YOURSELF
----------------------------------
Blocked even for a real browser: Indeed (all countries), FindAPhD, IrishJobs.ie, BUA.
Not used on purpose: LinkedIn (scraping gets accounts flagged).
Could not be read automatically: DTU, Chalmers, Linköping, TU Munich, KU Leuven (PhD -
partly covered through EURAXESS and AcademicPositions); Prodrive, Sioux, NTS, Demcon and
Tata Steel careers sites (partly covered through Magnet.me/Glassdoor); Siemens, BMW,
Continental, ZF, Airbus (they also post on the German job board); NLNG, Dangote, Lafarge
Africa, Seplat, TotalEnergies, Nigerian Breweries careers pages.
Australia PhDs: mostly arranged by emailing supervisors - use FindAPhD and university
scholarship pages directly.
Lely: only its 12 newest vacancies (its own site's paging is broken).


RUNNING A SEARCH WITHOUT THE APP (optional)
-------------------------------------------
Open a terminal in this folder:
    python run_search.py                         (lists the searches)
    python run_search.py netherlands             (update)
    python run_search.py netherlands --rebuild   (clear and start over, keeps Applied)


ADDING MORE SEARCHES
--------------------
Each search is one file in the  searches  folder. Copy  searches\_template.py, fill it in,
restart the app - it appears in the Search menu.


IF SOMETHING GOES WRONG
-----------------------
- The sidebar shows errors; data\logs\ has the full log of the last run of each search.
- A source that fails is skipped and the rest still run. Usually a website changed its
  layout or blocked the request that day - try again later.
- Browser-based sources need Chrome or Edge. To use a specific browser, set the environment
  variable JOBSCAN_CHROME to its .exe path.
