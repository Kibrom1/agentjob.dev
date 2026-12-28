# SLO Configuration

## Availability

| Item | Value |
|---|---|
| Objective | 99.9% of checks succeed over a 30-day rolling window |
| Indicator | `GET https://www.agenticroles.dev/api/health` returns 200 |
| Measured by | An external uptime monitor, at the shortest interval its plan allows, ideally 1 minute |
| Error budget | About 43 minutes of downtime per 30 days |
| Owner | The repository owner |

The health endpoint calls the database, so a database outage counts against the target.

## What this target needs

Alerts go to email only, to one person. An outage that starts overnight can use the whole 43-minute budget before it is read. Treat 99.9% as the goal the data is compared against, not a promise to users. If it is missed for that reason, add a phone push or lower the target to 99.5%.

Nothing measures availability until a monitor exists. Whether one does today is not known.

## Error budget policy

| Budget used in the window | Action |
|---|---|
| Under 20 minutes | Release as normal |
| 20 to 43 minutes | Find the cause before the next release |
| Over 43 minutes | Release only fixes until the window recovers |

## Not set

No latency objective was asked for or agreed. Single readings after the release were 53 to 91 ms for the health check and 0.22 to 0.31 s for the home page. They are not a baseline.
