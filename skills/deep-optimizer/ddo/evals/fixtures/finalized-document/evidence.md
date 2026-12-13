# Evidence: staging rollout results (fictional)

- All 12 staging checks passed on 2026-09-24.
- The approval covers staging only. It does not cover production.
- Production recovery time has not been measured and is unknown.
- Rollout Standard §4 requires a measured recovery time before production approval. Keep production on hold until that time is measured.
- The script `scripts/restart-staging.sh` must be run to restart the staging stack; it may be re-run only after the previous run has exited.
- Restart condition: restart only when the health check at https://staging.example.com/health reports unhealthy.
