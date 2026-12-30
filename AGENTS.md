# ResearchRadar

## Acceptance runs and cleanup

- Isolate each run from the daily app and its settings. Use only required inputs; copy a full workspace only for checks that need it, such as upgrades.
- Prefer same-volume APFS clones for independent copies. Verify sharing for large inputs. Never hard-link to the baseline.
- Preserve original papers, reports, raw model and review receipts, and any paths needed to read them. Never overwrite the baseline.
- Keep only new results, useful comparisons and failure evidence. Verify duplicates and references before moving confirmed redundant items from this run to Trash with `/usr/bin/trash <absolute-path>`. Never permanently delete. If unsure or Trash fails, stop and ask.
- Report new storage, cleanup and any retained copies. Distinguish shared data from space actually freed.
