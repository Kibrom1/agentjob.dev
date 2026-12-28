# Observability Setup Questions

## 1. Does an uptime monitor watch the live site today?

A. No
B. Yes, it checks `/api/health`
C. Not sure
X. Other (please specify)

[Answer]: C. Not sure

## 2. What availability target should the site have, over a 30-day rolling window?

A. 99.5% (about 3.6 hours of downtime allowed)
B. 99.9% (about 43 minutes allowed)
C. No target yet
X. Other (please specify)

[Answer]: B. 99.9%

## 3. How should alerts reach you? You are the only contact.

A. Email
B. Email and a phone push
X. Other (please specify)

[Answer]: A. Email

## 4. The ops report flags stale or failed job data, but nothing polls it. What should happen?

A. Plan a daily GitHub check as separate later work
B. Check it by hand when needed
X. Other (please specify)

[Answer]: A. Plan a daily GitHub check as separate later work
