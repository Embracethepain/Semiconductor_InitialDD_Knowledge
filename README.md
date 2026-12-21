# Semiconductor due diligence knowledge base

This public repository indexes a pinned snapshot of [Semiconductor_InitialDD](https://github.com/Embracethepain/Semiconductor_InitialDD). Use its catalog to find the original documents, registers, exhibits and financial models. It does not create forecasts, presentations or strategic conclusions.

**Public release scope** covers links, file paths for included items, IDs, SHA-256 fingerprints, version markers, record counts and extraction status. The workflow extracts documents and checks data in an isolated runner. Full text, data parts, document metadata, parser diagnostics and prior conclusions stay out of public Git and downloadable artifacts. Excluded, failed and unsupported paths appear only as opaque identifiers. Anyone can see published file names, links, run summaries and repository history. Review names and usage rights before running. The linked source is itself public.

[Open the catalog](knowledge/START_HERE.md) · [Routine operation](docs/OPERATOR_GUIDE.md) · [ChatGPT instructions](docs/CHATGPT.md) · [Architecture and safeguards](docs/ENGINEERING.md) · [Acceptance evidence](docs/VALIDATION.md)

## One-time setup

1. Verify [the destination](https://github.com/Embracethepain/Semiconductor_InitialDD_Knowledge) shows **Public** and uses **main**. Only this specific repository can publish. Leave source settings unchanged.
2. Review and merge the implementation into the destination's **main** branch through your normal approval process. Verify [the workflow](.github/workflows/build.yml) is present. In **Settings → Actions → General**, check that organization policy permits the pinned GitHub-owned actions, Linux-hosted runners and a destination-only publishing job with contents write permission. Keep the default token read-only. No personal token, deploy key, source secret, API subscription or local installation is needed.
3. Before publishing, verify permissions and reuse limits, especially for external disclosures. Select **Actions → Build Research Knowledge Base → Run workflow → main → Validate only → Run workflow**. Wait for a green build job, the source commit and reconciled counts in **Summary**. The publish job should be skipped. If both jobs are skipped, check repository identity, privacy and branch.
4. Repeat with **Build and publish**. Confirm the summary shows a destination commit or an unchanged snapshot. Open [knowledge/START_HERE.md](knowledge/START_HERE.md) and [EXTRACTION_REPORT.md](knowledge/EXTRACTION_REPORT.md) on main. These links become available after the first successful publication. Match the source SHA and counts to the run. Review exceptions before relying on data.
5. In **ChatGPT → Settings → Apps → GitHub → Connect**, authorize only this destination for an approved account. Run the [retrieval check](docs/CHATGPT.md) and compare the results with GitHub.

If policy requires pull requests for generated updates, do not disable it. Have the administrator or Codex adapt publication to the existing review process before using publish mode. Validation can proceed under read access.

## What happens when you click Run

~~~mermaid
flowchart TD
    A[Owner runs workflow on public main] --> B[Check destination and public source identity]
    B --> C[Anonymous GET of pinned tree and archive]
    C --> D[Verify files and mount read only]
    D --> E[Offline tests and full rebuild]
    E --> F[Verify data, links, manifest and checksums]
    F --> G[Validate only ends here]
    F --> H[Build and publish transfers checked catalog JSON]
    H --> I[Recheck public main and commit only knowledge]
~~~

Source acquisition is read-only. A change to the source during a run waits for the next run. Subsequent refreshes use **Build and publish** after your research has reached source main. There is no automatic synchronization. No changes are committed when the result matches the last snapshot.

## How to read the result

- **Full** means supported text or dataset records were retained. Accuracy still depends on the source.
- **Partial** means material such as layout, charts, archive members or workbook behavior may be missing. Open the immutable link and inspect the original. Formula caches can be stale even when populated.
- **Excluded** means policy withheld the item, including instructions, code and restricted paths.
- **Failed** means the reader could not recover it. Check the original file and unresolved large file pointers. **Unsupported** means no approved reader exists. Both require review even when the run passed.

A green run confirms configured checks passed. It does not establish evidence sufficiency. Use the task tracker, release conditions, gate log, aliases and model dictionary. Check issue and assumption registers. A version number or many identical copies do not increase authority. Follow the catalog links to the original records. Inspect original visuals, units and model assumptions. The public catalog cannot provide exact parser warnings or answer a research question on its own.

## Recovery and maintenance

If validation fails, use the last published commit until the issue is resolved. Check **Actions → failed run → failed step**. If acquisition fails, check the [operator guide](docs/OPERATOR_GUIDE.md#if-a-run-stops). Stop if the source is private. Do not supply a token. If main moved, start a new run instead of rerunning only publication. For a rejected push, verify the current main commit before retrying and keep protections in place. If a scan, parser, integrity or coverage gate stops the run, share the run URL and failing step with Codex in the approved workspace. Never paste secrets or confidential evidence into public logs or issues.

If an already published snapshot is incorrect, pause refreshes. Open the last good commit through **Code → Commits → Browse files** to consult it. Ask Codex to prepare a reviewed revert of the affected generated commit on the destination only, preserving later unrelated work. Correct the underlying research through its normal owner process or correct the ingestion policy, then validate and rebuild. A refreshed tree removes stale extracts. Git history, clones, artifacts and connector caches may retain earlier copies. For exposure, restrict access immediately, contact your security administrator, revoke affected credentials and arrange retention and history remediation. A revert alone cannot purge secrets.

For policy or reader changes, ask Codex to open a reviewed change to [ingestion settings](config/ingestion.json) and appropriate tests. Describe the affected paths, intended treatment, version evidence and permission restrictions. Require a validation-only run and coverage comparison before publishing again. Keep personal notes outside the managed knowledge folder.

**Maintenance request to copy**

> Work only in the designated knowledge destination. Read AGENTS.md and docs/ENGINEERING.md. Investigate this run [link] and affected source paths [paths]. Preserve anonymous read-only acquisition and existing protections. Reproduce the issue with synthetic tests, fix it on an implementation branch, run all checks, and report any remaining owner actions. Do not alter source files or disclose research in logs.
