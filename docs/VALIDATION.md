# Acceptance record

## Visual evidence and calculation checks in 2.1

[PR #5](https://github.com/Embracethepain/Semiconductor_InitialDD_Knowledge/pull/5) added rendered page references, bilingual figure OCR, independent spreadsheet comparisons, slide layout and embedded HTML data. [Document checks](../knowledge/indexes/readability.md) describes the current snapshot. The following acceptance record applies to [source 46fd87a](https://github.com/Embracethepain/Semiconductor_InitialDD/tree/46fd87a9111b884e4ff215f4cbcd99ab5a3dd69f).

### Local acceptance

- All 47 tests passed. The cases include an image-only PDF, corrupted page images, missing warning and catalog links, stale formula caches, unsafe expressions, connectors and flat exhibit labels. Actionlint, Ruff and formatting checks passed.
- Two clean network-isolated builds with the final configuration produced identical archives with SHA-256 `2d319a9f4c196a9e37a026b59ef6a7e0ef01b5cd463152a769bbfbb1bb5a2701`. Both passed independent host verification. A separate destination rehearsal preserved unrelated content and a repeat publication created no commit.
- The independent record audit checked the original text, 91,862 data rows and 17,590 internal links. Sixteen datasets have headers only. Source and topic indexes led to all 1,644 cards, 1,188 data routes and 1,477 version routes. Each numbered part linked back to a source and card.
- A separate comparison with the Office files checked all 388 PowerPoint text runs, 131 slide objects and 18,197 formula expressions and original caches. Of those formulas, 8,014 reference another sheet. The independent engine matched every saved result under the numeric tolerance and type rules in [Engineering](ENGINEERING.md). It did not assess the financial assumptions.
- The six interactive HTML viewers yielded 2,412 items across data and metadata. Independent comparison of the main embedded datasets checked 2,395 items including grouped table and field metadata. Paths can refer to duplicate copies. No viewer scripts ran.
- All 721 PDF pages have text and rendered page views. The reader detected 1,877 candidate ruled tables. OCR recovered text from 29 of 33 image regions. Four regions without recognized text were product photos. Of the 33 regions, 25 reported a mean confidence below 70. This diagnostic is not an accuracy estimate. Check chart values against the page image and the source. Four short Chinese disclosure sections have little text and substantial white space.
- Page 2 of the reconciliation decision brief has five unreadable characters before currency figures. The page view also omits those signs. The [affected extract](https://github.com/Embracethepain/Semiconductor_InitialDD_Knowledge/blob/762a673b2f9e6a85d4c3c6ef905854c2ea3112c0/knowledge/documents/DECISION-BRIEF-s-bcccd41754666ca85476aa9c/part-0002.md) keeps the missing glyphs marked and links to the [companion review](https://github.com/Embracethepain/Semiconductor_InitialDD_Knowledge/blob/762a673b2f9e6a85d4c3c6ef905854c2ea3112c0/knowledge/documents/REVIEW-s-4fd24de3a772d0fccef96d02/part-0001.md), lines 75–81. The link depends on both source hashes. Use the review to establish the signs.

### Hosted acceptance

The [first validation](https://github.com/Embracethepain/Semiconductor_InitialDD_Knowledge/actions/runs/50874818912) stopped on the runner’s anonymous API quota and skipped publication. A [fresh validation](https://github.com/Embracethepain/Semiconductor_InitialDD_Knowledge/actions/runs/50874956004) passed with no uploaded artifacts and no changes to main. The [publication run](https://github.com/Embracethepain/Semiconductor_InitialDD_Knowledge/actions/runs/50875528819) verified the public source anonymously and completed both jobs. [Commit 762a673](https://github.com/Embracethepain/Semiconductor_InitialDD_Knowledge/commit/762a673b2f9e6a85d4c3c6ef905854c2ea3112c0) changed only the managed knowledge folder.

A fresh fetch verified the checksums of the complete published tree against the local archive. The 5,879 files included 1,644 source cards, 3,216 numbered parts and 721 page images. All 1,869 source paths were accounted for. The published inventory classified 1,516 as full, 128 as partial, 225 as operational or technical exclusions, zero as failed and zero as unsupported. The partial set comprised 46 PDFs, 36 workbooks, four slide decks, 11 HTML files and 31 ZIP inventories. This conservative classification preserves limitations even when a document has extensive coverage.

A separate test read 29 distinct paths through the destination GitHub API using the published commit. It reproduced a claim-to-source lookup and the exact figure in the disclosure, fetched and verified the page image, located a specific workbook version, inspected a formula and its inputs, checked slide positions and embedded records, and resolved the link for the five missing signs. These examples can be rechecked below.

### Check a research answer

| Task | Where to verify |
|---|---|
| Follow the first claim through the source register | [Claim register](https://github.com/Embracethepain/Semiconductor_InitialDD_Knowledge/blob/762a673b2f9e6a85d4c3c6ef905854c2ea3112c0/knowledge/datasets/CLAIM-REGISTER-s-ea1a7730a49d4f2483624bd0/part-0001.md), [disclosure page 2](https://github.com/Embracethepain/Semiconductor_InitialDD_Knowledge/blob/762a673b2f9e6a85d4c3c6ef905854c2ea3112c0/knowledge/documents/2026-Q3-Report-s-9955467947736a022e64084e/part-0002.md) and [rendered page](https://github.com/Embracethepain/Semiconductor_InitialDD_Knowledge/blob/762a673b2f9e6a85d4c3c6ef905854c2ea3112c0/knowledge/documents/2026-Q3-Report-s-9955467947736a022e64084e/page-0002.png). Compare the reported value, period and units. |
| Check a formula independently | [Hours worksheet](https://github.com/Embracethepain/Semiconductor_InitialDD_Knowledge/blob/762a673b2f9e6a85d4c3c6ef905854c2ea3112c0/knowledge/financial_models/C2-Hours-v002-s-8a6a04faf2d2958310f619b0/part-0001.md). Look at D5, the referenced inputs, the saved value and the comparison separately. |
| Interpret slide layout | [Laser decision, slide 1](https://github.com/Embracethepain/Semiconductor_InitialDD_Knowledge/blob/762a673b2f9e6a85d4c3c6ef905854c2ea3112c0/knowledge/documents/A1-Laser-decision-v2-0-s-28256f7854cc84b9fd2b6672/part-0001.md). Match the shape IDs and coordinates to the proposed reading order. |
| Locate an interactive exhibit | [Exhibit viewer](https://github.com/Embracethepain/Semiconductor_InitialDD_Knowledge/blob/762a673b2f9e6a85d4c3c6ef905854c2ea3112c0/knowledge/documents/Exhibit-viewer-s-0a9e611e7d3850e9dea893ad/part-0001.md). Find the architecture identifier in the first JSON group and cite its item number. |
| Check a chart | [Annual report, page 15](https://github.com/Embracethepain/Semiconductor_InitialDD_Knowledge/blob/762a673b2f9e6a85d4c3c6ef905854c2ea3112c0/knowledge/documents/2025-FY-Report-s-425afd5f36ff72edb631254c/page-0015.png). Read the legends and scales visually. Confirm material numbers in the original. |

Repository checks cannot establish whether a particular ChatGPT account can retrieve or interpret every part. Run the [in-app check](CHATGPT.md#verify-retrieval-after-each-refresh) in the intended account. Archives remain inventories. Full and partial statuses retain the same meanings as in the [coverage report](../knowledge/EXTRACTION_REPORT.md).

## Full-text release 2.0

The owner authorized permanent public publication of approved transformed research, including third-party material. This release removes the filename and folder sensitivity filters and retains mechanical checks for credentials, unsafe containers, unsupported formats and operational code.

Two clean offline builds of [46fd87a](https://github.com/Embracethepain/Semiconductor_InitialDD/tree/46fd87a9111b884e4ff215f4cbcd99ab5a3dd69f) produced byte-identical verified bundles (SHA-256 `341ef2c780b62c383505dd4209318ee36936385186c7a40c7765d43617e8de28`). All 1,869 paths and file hashes matched the previous hosted inventory. The output contained 4,448 files, including 1,644 evidence cards and 2,507 numbered parts. There were 1,516 full, 128 partial, 225 operational or technical exclusions, zero failed and zero unsupported. No research files were excluded by sensitivity labels.

- All 37 synthetic tests passed, including credential detection, permitted research names, sheet boundaries, archive integrity and publication safety. Actionlint, Ruff and formatting checks passed.
- A separate audit compared all 91,862 data records and approved text with the original snapshot, checked 13,210 internal links and counted 721 PDF pages, 89,023 populated workbook cells and 18,197 formula entries. Four PDF pages needed additional text review. All visual evidence and formula caches still require original-source checks.
- A temporary Git test migrated the existing public catalog, preserved unrelated files and confirmed the second publication produced no commit. An evidence check followed claim record 1 through its source register entry and located the exact number on page 2 of the disclosure.

### GitHub verification

[PR #3](https://github.com/Embracethepain/Semiconductor_InitialDD_Knowledge/pull/3) merged the full-text release. [Validate only](https://github.com/Embracethepain/Semiconductor_InitialDD_Knowledge/actions/runs/50868896618) passed without uploading an artifact or publishing. [Build and publish](https://github.com/Embracethepain/Semiconductor_InitialDD_Knowledge/actions/runs/50869430910) passed both jobs and produced [commit e31d36a](https://github.com/Embracethepain/Semiconductor_InitialDD_Knowledge/commit/e31d36ae15b44ebccb5b36130f55397664ad9815).

A fresh fetch verified every published file against the checksums from the independent local builds and resolved all 13,210 internal knowledge links. The generated commit changed only the managed tree. The published claim-register lookup matched the original disclosure extract and the workbook example labeled its cached formula values as unverified. Examples from this snapshot include the [claim register](https://github.com/Embracethepain/Semiconductor_InitialDD_Knowledge/blob/e31d36ae15b44ebccb5b36130f55397664ad9815/knowledge/datasets/CLAIM-REGISTER-s-ea1a7730a49d4f2483624bd0/part-0001.md) and [Q3 report](https://github.com/Embracethepain/Semiconductor_InitialDD_Knowledge/blob/e31d36ae15b44ebccb5b36130f55397664ad9815/knowledge/documents/2026-Q3-Report-s-9955467947736a022e64084e/part-0001.md).

Always use [the latest extraction report](../knowledge/EXTRACTION_REPORT.md) for current counts and the [Actions page](https://github.com/Embracethepain/Semiconductor_InitialDD_Knowledge/actions/workflows/build.yml) for hosted outcomes. GitHub verification does not establish ChatGPT retrieval. Run the [account-level check](CHATGPT.md) when connecting the app.

## Initial metadata-only deployment

[Implementation PR #1](https://github.com/Embracethepain/Semiconductor_InitialDD_Knowledge/pull/1) merged into main. The initial public release contained 181 catalog files and 1,569 distinct links to included originals. The 213 excluded paths were represented by opaque IDs. See [the current extraction report](../knowledge/EXTRACTION_REPORT.md) for subsequent updates.

| GitHub Actions check | Result |
|---|---|
| [Validate only](https://github.com/Embracethepain/Semiconductor_InitialDD_Knowledge/actions/runs/50862986753) | Passed. Publication skipped, zero uploaded artifacts and unchanged main. |
| [Build and publish](https://github.com/Embracethepain/Semiconductor_InitialDD_Knowledge/actions/runs/50863617259) | Passed both jobs. [Published catalog](https://github.com/Embracethepain/Semiconductor_InitialDD_Knowledge/commit/21b135aa9dd51c1716ab74de1c5caaab80facaf3) matched the local public manifest and all 181 independently rendered files. |
| [Second publication](https://github.com/Embracethepain/Semiconductor_InitialDD_Knowledge/actions/runs/50864024883) | The source advanced to [46fd87a](https://github.com/Embracethepain/Semiconductor_InitialDD/tree/46fd87a9111b884e4ff215f4cbcd99ab5a3dd69f). Detected 87 added and 15 changed paths. [Updated catalog](https://github.com/Embracethepain/Semiconductor_InitialDD_Knowledge/commit/da2db3979eca46ade2dfad5d011511bf378c77d8) reconciled 1,869 files with 1,516 full, 128 partial, 225 excluded, zero failed and zero unsupported. All 194 public files matched the catalog renderer. |
| [Repeat publication](https://github.com/Embracethepain/Semiconductor_InitialDD_Knowledge/actions/runs/50864533279) | Attempt 1 stopped at anonymous acquisition. Publication was skipped and main remained at da2db39. The cause was unavailable from job status. Attempt 2 on a fresh runner succeeded without changing credentials or settings. Both jobs passed and main remained at da2db39, confirming no duplicate commit. |

GitHub run and job statuses, the artifact listing and the resulting Git tree were checked directly. The cloud network blocked downloads of detailed runner logs. The hosted source acquisition step passed using the fixed anonymous client. ChatGPT app retrieval still needs [verification in the intended account](CHATGPT.md). Public links can require browser access to the original files. These first runs published links only. The subsequent full-text release replaces this behavior.

## Scope and preflight

The local destination checkout matched GitHub main at `86350a4a89390e218c249a064c244c2bb2d3fa88`. GitHub reported destination ID **1505964379**, **public**, main. The owner confirmed that this visibility is intentional. The initial local work preceded deployment. The workflows API listed zero workflows. The branch endpoint reported unprotected main and the branch rules response listed no rules. The Actions permissions endpoint returned 403. The hosted jobs later verified the necessary read and publication permissions.

The source was public main with ID **1503641263**. All source operations were read-only. The environment's proxy added GitHub app authentication to initial API metadata checks despite no supplied authorization header. No credentials were requested, read from files or sent by the implementation. The strict production client deliberately bypasses inherited proxies and stopped here on a network error, including on direct retry. It never tried privileged access. The GitHub-hosted jobs subsequently passed the direct anonymous API check and the independent Git blob comparison.

For real-file validation the logged-out GitHub webpage independently identified the canonical name, numeric ID, visibility, default branch and head. A clean client without supplied credentials fetched the public codeload archive by SHA and GitHub's public file finder list through the required cloud network. The archive's PAX commit matched, and all 1,782 paths matched the separate file list. Local blob checks were based on the archive bytes. This establishes real extraction coverage without implying an independent remote blob hash check or assurance about transparent proxy behavior.

## Original offline checks

Python 3.12 unittest discovery executed 32 tests with 32 passes, zero failures and zero skips. Readers, acquisition, security, synchronization, retrieval and local Git staging use synthetic fixtures. A read-only Docker container ran the reader and pipeline suites during development. Publication tests ran against disposable local Git repositories with no network pushes. Actionlint 1.7.12 passed on the dispatch workflow. Ruff checks and formatting passed. All 25 pinned Linux wheels were downloaded with hash verification.

Regressions covered the observed tilde PSV separator, a PDF containing NUL glyphs, accidental matching of a generated cash-at-risk filename as a secret, nested Markdown fences, long logical records, altered data, broken links and stale supersession evidence. Two intermediate builds exposed 34 differences in workbook cards caused by invented modification times. Office metadata now comes from explicit core properties only. A missing-properties test checks that no timestamp or creator is synthesized.

## Real-file checks

The reference snapshot is [125d1aa86b692ecd636f79d2c6b03e8a4b8ecafd](https://github.com/Embracethepain/Semiconductor_InitialDD/tree/125d1aa86b692ecd636f79d2c6b03e8a4b8ecafd). All extracts and temporary source files stayed outside this checkout.

| Measure | Observed locally |
|---|---:|
| Source files | 1,782 |
| Source bytes | 63,611,545 |
| Full | 1,446 |
| Partial | 123 |
| Excluded | 213 |
| Failed | 0 |
| Unsupported | 0 |

There were 1,345 files in research and 353 in quality control. The partial set comprised 44 PDFs, 34 workbooks, four decks, 11 HTML files and 30 archive inventories. The prompt directory included an additional CSV, HTML and ZIP, excluded as operational inputs. The final synthesis folder held only a placeholder.

An independent check compared 89,245 data records across 1,096 included CSV and three PSV files, preserving quoted newlines, original strings and column order. It checked the text of approved Markdown, TXT and JSON files after decoding, all source fingerprints and generated navigation links. It inspected the source and claim registers, task tracker, model dictionary, quantitative exhibits, review dispositions and primary disclosures. The first claim's reported numeric value was located in the corresponding Q3 report extract. Other claims still require individual verification.

The readers extracted 714 PDF pages, 87,863 populated workbook cells and 17,827 formulas. The six primary PDFs contained text on all 455 pages. The 2025 FY report needs visual review on pages 57, 76 and 85, and the 2026 half-year report on page 50. Page 2 of the reconciliation decision brief had five unreadable glyphs. Charts, reading order and table structure still require inspection. Available formula caches remain unverified. Of 1,274 non-directory members in approved archives, 1,272 matched tracked bytes. The two unmatched items were a checksum list and a Python script. No archive code was run.

## Residual risk review

| Risk | Control and remaining exposure |
|---|---|
| Source writes, fallback authentication, redirects | Fixed HTTPS GETs only, anonymous response checks, no Git client for source. Direct network access is required. Never add a token to recover access. |
| Public or wrong destination | Job predicates plus live API, ID, origin, parent and SHA checks. The current deployment publishes approved research in full. Review new content and usage rights. |
| Dangerous documents, archives or instructions | Limits, offline container, safe member paths, XML controls and quoted output. Parser bugs, denial of service and prompt injection remain possible. Do not execute evidence. |
| Secrets and redistribution | Output credential scans, path controls and owner approval for transformed research. Patterns can miss obfuscated material and give false positives. Check licenses, member access and third-party permissions separately. |
| Failed, overlapping or stale rebuild | Temporary outputs, fresh index, checksum list, fast-forward only and independent verification. Source may advance during a build. History and old clones retain earlier copies. Recheck the latest commit after connectivity failures. |
| Citation and model errors | Immutable paths, SHA-256, page and cell locations, record round-trips and partial flags. Bad register data, imprecise upstream spreadsheet values, stale caches and visual omissions are still possible. |
| Duplicate, contradictory or outdated evidence | Byte matches and scoped version rules aid review. Similar but edited documents need human reconciliation. No version number is an approval. |
| Retrieval gaps or upstream changes | Small linked views and exact-path tests. Search can omit content. Test in the actual ChatGPT workspace. Monitor dependency advisories, update pins by review and rerun acceptance checks. |

## Original offline repeatability

Two fresh offline Docker builds passed the coverage gates and independent host verification. Their 4,089-file tar bundles matched byte for byte with SHA-256 `7d34d170c6541e93b557465ac283991494ab203395e491bd7052c69f8984d723`. The external audit resolved 11,966 internal navigation links. The largest Markdown view measured 50,485 bytes. The separately rerun final fixture split passed 25 offline container tests and seven host publication tests.

## Historical catalog checks

The original catalog projected verified inventory metadata into an allowlisted JSON artifact. That version's test suite passed 35 of 35 tests, including rejection of unapproved public fields, sensitive paths, malformed artifacts and accidental workflow upload of full extracts. These local checks are independent of GitHub-hosted execution and connector acceptance.
