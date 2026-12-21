# Refresh research

1. Check that new research may be published in full, including rendered pages, third-party material, data and formulas. Finish your research update and confirm it is on the source repository's **main** branch.
2. Open [Build Research Knowledge Base](https://github.com/Embracethepain/Semiconductor_InitialDD_Knowledge/actions/workflows/build.yml) in the **public** knowledge repository.
3. Click **Run workflow**. Keep **main** and **Build and publish** selected. Click the green **Run workflow** button. Use **Validate only** for a rehearsal without changes.
4. Open the run and read **Summary**. Look for a validated source commit, counts and either a published commit or “snapshot unchanged.” A skipped job or validation alone does not publish.
5. Open [START_HERE](../knowledge/START_HERE.md) after publication. Match the source commit, review the extraction report and [document checks](../knowledge/indexes/readability.md), then run the [ChatGPT check](CHATGPT.md).

## If a run stops

Keep using the last confirmed snapshot and check its source commit. If **Pin and verify anonymous public source** fails, check that the [source](https://github.com/Embracethepain/Semiconductor_InitialDD) is still public on main. Leave its settings unchanged. If it is public and the step shows a temporary network or quota error, wait for the service to recover or the quota to reset, then start a fresh run with the same mode. If visibility changed or a second attempt fails, send Codex the run link and failing step through the approved workspace. Never add a source token or relax protections.

If someone updated the destination, start a new workflow from main. Do not retry only the publication job. For other errors give Codex the run link and failing step. Only the workflow should update the published extracts.
