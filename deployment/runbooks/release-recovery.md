# Synthetic release and recovery rehearsal

Use an isolated checkout at the candidate revision and the disposable PostgreSQL 16 fixture described in `tests/secure_account_lifecycle/README.md`. Use a new ignored evidence file. The command selects bounded synthetic probes and keeps the previous revision as the retained candidate. It does not start a production deployment.

```powershell
$careCandidate = git rev-parse HEAD
$carePrevious = git rev-parse HEAD^
python -m deployment.release_rehearsal --candidate $careCandidate --previous $carePrevious --evidence .pytest-tmp-release-evidence.json
```

1. Declare the candidate, previous compatible artifact, tested flags, owner and restore point. Capture the latest durable receipt watermark. Keep secrets and clinical data out of the evidence file.
2. Fence writes and worker delivery on the staging source. Verify and restore a protected copy on a separate disposable target. The existing staging CI lane runs the PostgreSQL dump and restore, while the local unit probe checks that corrupted backup material and overwriting an existing restore are refused.
3. Run T17 tombstone replay before serving restored data. Check files, exports, search results, existing legal holds and user/session withdrawal.
4. Reconcile receipts, captured payments and queue delivery before any restart. Repeat the optional-provider outage canary and scope denials on the restored candidate.
5. Record observed RPO and RTO against five and sixty minutes respectively. Run the signed traffic plan, including forecast peak, 2× surge and soak. The small local sample checks basic latency and authorization paths.
6. Hold on missing evidence or open high findings. Keep the previous compatible revision and record a named responder before any future release review.
