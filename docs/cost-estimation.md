# Cost estimation (configurable examples)

Estimates use `workflows per clinic per month × average provider cost per workflow + embeddings + infrastructure`. Replace assumptions with live vendor prices before budgeting. Example planning assumptions: 12 strategy workflows per clinic monthly; $0.08 model cost per workflow; $0.50 monthly embedding allocation per clinic; infrastructure allocated at £180/month base plus £0.75/clinic. Model prices and currency conversion are deliberately configurable and time-sensitive.

| Clinics | AI + embeddings estimate/month | Infrastructure estimate/month | Total estimate/month |
|---:|---:|---:|---:|
| 100 | £108 | £255 | £363 |
| 500 | £540 | £555 | £1,095 |
| 1,000 | £1,080 | £930 | £2,010 |

Illustrative GBP values use a planning conversion of $1 = £0.80, not a current FX quote. Excludes support, tax, backups above baseline, observability retention, provider minimums, and video processing. Separate inference from infrastructure in usage reporting. Initial delivery budget assumption: £50,000, broken down in `assessment-checklist.md`.
