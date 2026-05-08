# Memory / GC Pressure Runbook

## Overview
JVM heap exhaustion causes OOM errors and GC thrashing.

## Symptoms
- `OutOfMemoryError` in logs
- GC overhead > 90% in JVM metrics
- Heap utilization > 90% sustained

## Resolution Steps
1. Identify offending service from error log
2. Perform graceful restart: `kubectl rollout restart deployment/{service}`
3. Monitor heap for 15 minutes post-restart
4. If recurrence within 1 hour: escalate to application team for cache/memory leak investigation

## Verification
Heap utilization drops below 60% within 2 minutes of restart.
