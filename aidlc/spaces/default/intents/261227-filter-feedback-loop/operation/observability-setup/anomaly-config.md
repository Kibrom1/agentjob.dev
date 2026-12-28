# Anomaly Detection

No statistical anomaly detection is configured. There is too little traffic history to set a baseline. These fixed limits are used instead.

| Limit | Already enforced |
|---|---|
| A source would close more than `max(5, 50%)` of its live jobs | Yes. The close is skipped and the run fails |
| A source fails or its board is missing | Yes. The run fails and opens an issue |
| No live jobs | Flagged by `/api/ops/report`, but nothing polls it yet |

## Check after filter changes

Look at the job count before and after the next ingestion. This release moved it from 212 to 253, as forecast. A change much larger than the forecast means the rule should be reviewed or reverted.
