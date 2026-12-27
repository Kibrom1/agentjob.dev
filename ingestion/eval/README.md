# Relevance eval set

The ingestion filter (`agentjobs_ingest/classify.py`) decides which postings reach the board. This folder holds the hand-checked answers it is scored against.

- `labels.tsv` (in git): one row per posting. `1` = belongs on the board, `0` = does not, `?` = undecided and not scored.
- `bodies.json` (never in git): a local copy of the posting text. It is other companies' writing and this repository is public. The shared copy is the private table `eval_postings`.

Precision is the share of accepted postings that belong. Recall is the share of belonging postings that were accepted.

**What belongs:** any technical role whose posting is about LLM agents, or about serving LLMs. That includes management, pre-sales, partner and developer education roles. A posting that only mentions agents in its company description does not belong.

Run every command from the repository root. The Python environment is created once:

```bash
python3.12 -m venv ingestion/.venv
```

```bash
ingestion/.venv/bin/pip install -e "ingestion[test]"
```

## Learn from rejections

1. In the admin console, reject an irrelevant job with the reason **Not relevant**. Only that reason teaches the filter.
2. With `SUPABASE_URL` and `SUPABASE_SERVICE_ROLE_KEY` set in your shell, run:

   ```bash
   ingestion/.venv/bin/python -m agentjobs_ingest eval collect
   ```

   It stores each new rejection's text, adds it to `labels.tsv` as `0`, and prints the score. Running it again adds nothing. It also lists, without changing them:
   - conflicts: you rejected a posting that is labelled `1`
   - labels whose rejection you have since undone or given another reason
   - rejections whose department was never recorded, so their text cannot be rebuilt
3. Read the new rows in `labels.tsv`, then change the rules if the score shows they are wrong.

## Change a rule

1. Edit `classify.py`. Describe a kind of role, never one posting: a rule that fits one posting looks good here and fails on the next one.
2. Score it:

   ```bash
   ingestion/.venv/bin/python -m agentjobs_ingest eval score
   ```

3. Open a pull request. The **Relevance eval** check scores the base branch's filter and yours on your labels, lists every label you added, removed or changed, and fails when precision or recall is lower.

Nothing here changes the rules, merges or deploys by itself. Once a change is merged, the next daily ingestion run uses it.

To get the text on another machine, set `EVAL_DATABASE_URL` and run:

```bash
ingestion/.venv/bin/python -m agentjobs_ingest eval fetch
```

## One-time setup, for the owner

The check cannot pass until all of these are done, in this order.

1. Apply the two migrations: `20261227000000_rejection_reasons.sql` and `20261227000100_eval_postings.sql`.
2. Deploy the app straight after. Until then the old Reject button shows an error, because it sends no reason.
3. Run the **Ingest jobs** workflow once, so live jobs have their department recorded.
4. Give the read-only role a login. In the Supabase SQL editor, with a long random password made only of letters and digits:

   ```sql
   alter role eval_reader with login password 'YOUR_PASSWORD';
   ```

   Do not save the query, and do not put the password in git.
5. Upload the existing text. This needs `bodies.json` in this folder and the two `SUPABASE_` variables from above. It adds missing rows and overwrites nothing:

   ```bash
   ingestion/.venv/bin/python -m agentjobs_ingest eval import
   ```

6. Add the repository secret `EVAL_DATABASE_URL`. GitHub's runners cannot reach Supabase's direct database address (it is IPv6 only), so use the **session pooler** address from the project's Connect page, with this role as the user:

   ```text
   postgresql://eval_reader.PROJECT_REF:YOUR_PASSWORD@POOLER_HOST:5432/postgres
   ```

To cut off access, run `alter role eval_reader with nologin;` and delete the secret.

## Good to know

- The check runs only on pull requests that touch the filter, the labels, the eval code or its workflow. Do not make it a required check in branch protection: other pull requests would wait for it forever.
- Pull requests from forks never receive the secret, so the check fails on them with a message. Push the change to a branch in this repository to score it.
- Anyone who can push a branch to this repository could change the workflow and read the posting text. The credential reads that one table and nothing else.
