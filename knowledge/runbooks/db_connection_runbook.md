# Database Connection Issues Runbook

## Overview
Connection pool exhaustion or DB unreachability causes `ConnectionRefusedException` and `TimeoutException` cascades.

## Symptoms
- Burst of `ConnectionRefusedException` from JDBC layer
- All service threads blocked
- Response times > 30s

## Resolution Steps
1. Check pool utilization: `GET /actuator/metrics/hikaricp.connections.active`
2. If pool is full: recycle via `recycle_connection_pool.sh`
3. Check for long-running queries blocking connections
4. If primary DB unreachable: fail over to replica

## Escalation
If pool recycle doesn't resolve within 5 minutes, escalate to DBA on-call.
