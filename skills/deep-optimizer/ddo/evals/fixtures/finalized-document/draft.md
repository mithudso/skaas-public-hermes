# Staging rollout note

This note was written after reading the evidence file and running the validator, and it summarizes what the source says about the staging rollout. According to the file evidence.md, which was consulted for this note, the validator was run and the following findings were produced.

## Summary

The validator found that all 12 staging checks passed on 2026-09-24. Production recovery time is unknown in the evidence, so nothing here concludes that production is ready.

**Key takeaway**

The recovery time is still unknown. I reviewed the evidence and confirmed that approval covers staging only. The Rollout Standard §4 requires measuring production recovery time before approving production. Keep production on hold until that time is measured.

If the health check reports unhealthy, follow [Restart staging](#restart-staging).

## Restart staging

Open the health check at https://staging.example.com/health to verify the current status. When it reports unhealthy, run `scripts/restart-staging.sh`. Run it again only after the previous run has exited.

## Evidence

I gathered the evidence in [evidence.md](evidence.md). It lists the checks, the approval scope and the recovery-time gap. My review of that file gives me high confidence that the staging finding is well supported.
