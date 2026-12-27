# Requirements Analysis Questions

## Q1. [product owner] Which management and customer-facing roles belong on the board?

23 postings in the eval set are unlabelled, mostly "Applied AI Architect", "Forward Deployed Engineer", partner engineering, developer education and engineering manager roles. The answer decides how they are labelled and what the filter should accept.

A. Hands-on ones belong: customer-facing and management roles whose posting shows building with LLM agents; pre-sales, partner and education roles stay off
B. All of them belong, as long as the posting is about LLM agents
C. Only individual-contributor engineering and research roles belong
X. Other (please specify)

[Answer]: B

## Q2. [developer] When rejections show the filter is wrong, who writes the rule change?

"Learn from rejections" can mean anything from a report to an automatic pull request. In every case you merge the change yourself and it is scored first.

A. A command adds relevance rejections to the eval set and reports what the filter gets wrong; you edit the rules (with Claude if you like) and open the pull request
B. A scheduled GitHub workflow has Claude draft a rule change and open a pull request with its score (needs an Anthropic API key in the repository secrets)
C. The filter gets word weights trained from the labelled postings, and a workflow opens a pull request with new weights
X. Other (please specify)

[Answer]: A

## Q3. [product owner] How should the board tell an irrelevant job apart from other rejections?

Rejecting a job currently records no reason, and takedowns, refunds and disputes end up with the same status. Only irrelevant jobs should teach the filter.

A. Reject asks for a reason from a short list (not relevant, spam, company request, payment or dispute, other); only "not relevant" teaches the filter
B. A separate "Not relevant" button next to Reject
C. Every rejection of an ingested job counts as not relevant, except blocklisted companies
X. Other (please specify)

[Answer]: A

## Q4. [developer] Where should the posting text for the eval set live, so pull requests can be scored?

The repository is public and the eval set's posting text (other companies' job descriptions, 776 KB) is currently kept out of git, so GitHub cannot score a change.

A. In a private table in your Supabase database; the pull request check reads it with a read-only key
B. Committed to the public repository next to the labels
C. Stays on your machine only; you run the score locally before merging and nothing is enforced on GitHub
X. Other (please specify)

[Answer]: A
