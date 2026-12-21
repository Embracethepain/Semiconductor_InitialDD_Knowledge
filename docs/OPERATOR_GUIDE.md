# Refresh research

1. Check that included file names and links can be public. Finish your research update and confirm it is on the source repository's **main** branch.
2. Open [Build Research Knowledge Base](https://github.com/Embracethepain/Semiconductor_InitialDD_Knowledge/actions/workflows/build.yml) in the **public** knowledge repository.
3. Click **Run workflow**. Keep **main** and **Build and publish** selected. Click the green **Run workflow** button. Use **Validate only** for a rehearsal without changes.
4. Open the run and read **Summary**. Look for a validated source commit, counts and either a published commit or “snapshot unchanged.” A skipped job or validation alone does not publish.
5. Open [START_HERE](../knowledge/START_HERE.md) after publication. Match the source commit, review the extraction report, then run the [ChatGPT check](CHATGPT.md).

If anything fails, use the last confirmed snapshot and check its date and scope. If someone updated the destination, start a fresh run. For other errors give Codex the run link and failing step. Keep full extracts out of Git and public artifacts. Never add a source token or relax protections.
