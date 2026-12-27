# Business Overview

agenticroles.dev (repo `agentjob.dev`) is a job board for AI agent and multi-agent systems engineers: orchestration, tool-use backends, local LLM infrastructure, retrieval and memory, evals.

## Key Functionality
- **Aggregation**: a daily job pulls public Greenhouse, Lever and Ashby boards (8 sources) and publishes only postings the relevance filter accepts.
- **Public board**: search, filters, job pages; only `active`, unexpired jobs are visible.
- **Employer posting**: paid listings through Stripe Checkout, plus an employer waitlist.
- **Weekly digest**: double opt-in email through Resend.
- **Moderation**: an admin console to reject, restore, feature, extend and publish curated listings.

## Business Transactions
| Transaction | Summary |
|---|---|
| Ingest | Fetch, filter, normalise, upsert, close jobs that left the feed |
| Moderate | Admin rejects or restores a listing |
| Post | Employer pays, listing goes live |
| Digest | Subscribers receive new roles |

## Relevance Policy
A posting needs an engineering title that is not sales or recruiting, plus agent or LLM evidence in the title or body. The hand-labelled eval set (`ingestion/eval/labels.tsv`) records which postings belong on the board, with a borderline class.
