# Semiconductor due diligence knowledge base

[Start here](knowledge/START_HERE.md) · [Documents](knowledge/SOURCE_INDEX.md) · [Datasets](knowledge/DATASET_INDEX.md) · [Financial models](knowledge/MODEL_INDEX.md) · [Registers](knowledge/REGISTER_INDEX.md) · [Coverage](knowledge/EXTRACTION_REPORT.md) · [Document checks](knowledge/indexes/readability.md)

This public repository stores AI-readable evidence extracted from a pinned snapshot of [Semiconductor_InitialDD](https://github.com/Embracethepain/Semiconductor_InitialDD). Open an index, select a source, and follow its card to the numbered Markdown parts. Each part includes the original source link, commit and fingerprint. The pipeline does not create forecasts, presentations or strategic conclusions.

**Publication is permanent.** A successful publish writes the approved extracts to public Git history, including rendered PDF pages, document text, dataset records, financial model values, formulas, available caches and third-party material. The manifest includes the inventory of all tracked paths, including operational files. Folder names and confidentiality labels do not withhold research. Check the rights for new material before each refresh. A one-day transfer artifact contains the same generated tree. Raw source binaries and operational scripts are never copied into the published tree.

[Routine operation](docs/OPERATOR_GUIDE.md) · [ChatGPT instructions](docs/CHATGPT.md) · [Architecture and safeguards](docs/ENGINEERING.md) · [Acceptance evidence](docs/VALIDATION.md)

## Reading the evidence

| Question | Where to look |
|---|---|
| Which claims were accepted and under what conditions? | [Registers](knowledge/REGISTER_INDEX.md), then the tracker, gates, claims and aliases. Check the actual data parts. |
| What did the original report say? | [Sources](knowledge/SOURCE_INDEX.md), then the card and the part covering the page, slide or lines. Open **View page** for charts and verify material figures in the original. |
| What does the model assume? | [Workbooks](knowledge/MODEL_INDEX.md), then the sheet and cell ranges. Headers are in the first part for each sheet. Inspect **precedents** and **cache_check**. An agreement checks arithmetic against the supplied inputs. |
| Where are the complete numbers? | [Datasets](knowledge/DATASET_INDEX.md). Card samples are previews. Every data part repeats the columns and gives the logical record range. |
| Is the material current? | [Versions](knowledge/VERSION_REGISTER.md) and review decisions. Version order alone does not establish approval. |

## Reading visual and interactive documents

- **PDF** parts keep text, chart and image locations, approximate aligned rows and ruled tables together by page. Follow **View page** for a rendered image. Inspect labels, scales, footnotes and small print in the original. Treat OCR as a search aid.
- **PowerPoint** parts preserve a slide’s shapes in stacking order, their locations and table structure. Use the suggested reading order as a guide. Verify relationships and visual emphasis in the source.
- **Excel** rows retain the original value or formula and saved result. Follow direct cell and range references in **precedents**. A check can agree, differ, lack a cache, encounter a calculation error or be skipped. Inspect exceptions on the card. Only the original workbook and current underlying evidence can establish whether the inputs remain appropriate.
- **HTML** parts include static content and supported embedded exhibit data. Match script numbers and zero-based item indices to the groups on the card. Browser filters and scripted calculations are outside the extraction.

[Document checks](knowledge/indexes/readability.md) lists the evidence available for each complex document. [ChatGPT instructions](docs/CHATGPT.md) explain how to test access in your account.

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
    F --> H[Transfer only verified knowledge files]
    H --> I[Recheck public main and commit only knowledge]
~~~

Source acquisition is read-only. A change to the source during a run waits for the next run. Subsequent refreshes use **Build and publish** after your research has reached source main. There is no automatic synchronization. No changes are committed when the result matches the last snapshot.

## How to read the result

- **Full** means supported text or dataset records were retained. Accuracy still depends on the source.
- **Partial** means material such as layout, charts, archive members or workbook behavior may be missing. Open the immutable link and inspect the original. Formula caches can be stale even when populated.
- **Excluded** means policy withheld the item, including operational instructions, code and technical configuration.
- **Failed** means the reader could not recover it. Check the original file and unresolved large file pointers. **Unsupported** means no approved reader exists. Both require review even when the run passed.

A green run confirms configured checks passed. It does not establish evidence sufficiency. Use the task tracker, release conditions, gate log, aliases and model dictionary. Check issue and assumption registers. A version number or many identical copies do not increase authority. Read the warnings on the card. Inspect original visuals, units and model assumptions before citing numbers.

## Recovery and maintenance

If validation fails, use the last published commit until the issue is resolved. Check **Actions → failed run → failed step**. If acquisition fails, check the [operator guide](docs/OPERATOR_GUIDE.md#if-a-run-stops). Stop if the source is private. Do not supply a token. If main moved, start a new run instead of rerunning only publication. For a rejected push, verify the current main commit before retrying and keep protections in place. If a scan, parser, integrity or coverage gate stops the run, share the run URL and failing step with Codex in the approved workspace. Never paste secrets or confidential evidence into public logs or issues.

If an already published snapshot is incorrect, pause refreshes. Open the last good commit through **Code → Commits → Browse files** to consult it. Ask Codex to prepare a reviewed revert of the affected generated commit on the destination only, preserving later unrelated work. Correct the underlying research through its normal owner process or correct the ingestion policy, then validate and rebuild. A refreshed tree removes stale extracts. Git history, clones, artifacts and connector caches may retain earlier copies. For exposure, restrict access immediately, contact your security administrator, revoke affected credentials and arrange retention and history remediation. A revert alone cannot purge secrets.

For policy or reader changes, ask Codex to open a reviewed change to [ingestion settings](config/ingestion.json) and appropriate tests. Describe the affected paths, intended treatment, version evidence and permission restrictions. Require a validation-only run and coverage comparison before publishing again. Keep personal notes outside the managed knowledge folder.

**Maintenance request to copy**

> Work only in the designated knowledge destination. Read AGENTS.md and docs/ENGINEERING.md. Investigate this run [link] and affected source paths [paths]. Preserve anonymous read-only acquisition and existing protections. Reproduce the issue with synthetic tests, fix it on an implementation branch, run all checks, and report any remaining owner actions. Do not alter source files or disclose research in logs.
