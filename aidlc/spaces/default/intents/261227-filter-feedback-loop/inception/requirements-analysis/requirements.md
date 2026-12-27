# Requirements: relevance filter feedback loop

## Intent analysis
Irrelevant jobs that the admin rejects should make the filter better. The owner stays in charge: a person writes each rule change, sees its score against an eval set, and merges it.

Sources: the initial request, the answers in `requirements-analysis-questions.md` (Q1 to Q4), and the code knowledge base.

## Functional requirements

### FR1 Rejection reasons
- FR1.1 Rejecting a job in the admin console requires one reason: `not relevant`, `spam`, `company request`, `payment or dispute`, or `other`. (Q3)
- FR1.2 The reason and the rejection time are stored with the job; Restore clears both.
- FR1.3 Only `not relevant` rejections of ingested jobs teach the filter. Takedowns made by the company blocklist never do.
- FR1.4 Jobs rejected before this change have no reason and are not used.

### FR2 Collecting rejections into the eval set
- FR2.1 One command reads the `not relevant` rejections and adds each one, once, to the eval set: a label row `0` in `ingestion/eval/labels.tsv` and its posting text in a private Supabase table. (Q2, Q4)
- FR2.2 The stored text is the same input the classifier saw, including the department.
- FR2.3 A rejection of a posting already labelled `1` is reported as a conflict and the label is left unchanged.
- FR2.4 When a rejection is restored, the command reports the label it had added so the owner can remove it.
- FR2.5 The command ends with the score report (FR3.1).

### FR3 Scoring
- FR3.1 The score report shows precision, recall and each wrong result, with its title and the filter's reason.
- FR3.2 A pull request that changes the classifier or the labels gets a check that scores the base branch's classifier and the pull request's classifier on the pull request's labels.
- FR3.3 The check fails when precision or recall is lower than the base branch's on those labels.
- FR3.4 The check fails when a labelled posting has no stored text, or the text cannot be read; it never skips a row silently.
- FR3.5 The check's output lists labels that were added, removed or changed, so a label edit that flatters a score is visible.

### FR4 Eval set
- FR4.1 The 83 existing labelled postings and their text move into the new layout.
- FR4.2 Management and customer-facing postings that are about LLM agents are labelled `1`, including pre-sales, partner and developer education roles. (Q1)
- FR4.3 Unlabelled postings that are not management or customer-facing stay `?` and are not scored.
- FR4.4 Labels already given to management and customer-facing postings are re-checked against FR4.2, and every change is listed for the owner.

### FR5 Filter change already in progress
- FR5.1 The uncommitted inference-infrastructure rule and its tests are kept and delivered with this work.
- FR5.2 Where FR4.2 makes the current filter miss postings, the rules are updated and the before and after scores are reported.

## Non-functional requirements
- NFR1 Security: the pull request check reads posting text with a credential that can read the eval text and nothing else, and cannot write.
- NFR2 Security: posting text and credentials are never committed or printed in check logs. Pull requests from forks get no credential, so their check fails.
- NFR3 Reliability: running the collect command twice adds nothing the second time.
- NFR4 Performance: the pull request check finishes in under 5 minutes.
- NFR5 Safety: nothing changes the classifier, merges a pull request or deploys automatically.

## Constraints
- The repository is public; other companies' job descriptions stay out of git.
- Rules stay as code in `classify.py`; no trained model and no LLM call in the filter or the loop. (Q2)
- Database changes are new forward-only migrations.
- The AI-DLC setup files stay separable from this work.
- Nothing is committed, pushed or deployed unless the owner asks. Applying migrations and adding repository secrets to the live services are the owner's steps.

## Assumptions
- The eval labels are Claude's, made from titles and key lines, so scores are optimistic until the owner spot-checks them.
- Rejections only add "does not belong" examples; missed jobs (recall) are only measured by the existing `1` labels.
- A merged rule can close live jobs on the next daily run, within the existing mass-close limit.

## Out of scope
- Automatic rule drafting, trained weights, and an automatic pull request.
- Capturing postings the filter drops.
- Backfilling reasons for old rejections.

## Open questions
- None.
