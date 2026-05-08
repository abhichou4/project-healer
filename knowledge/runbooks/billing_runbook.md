# Billing Service Runbook

## Overview
The billing service processes subscription charges on a monthly cadence. Charges are only processed when `charge.end_date >= current_date`.

## Common Symptoms
- `billing_failure` log entries with `charge not applied`
- Subscriptions showing active status but no recent charges
- Revenue monitoring alerts showing drop in processed charges

## Resolution Steps

### Expired Charge End Date
1. Identify the affected `subscription_id` from the error log
2. Call `POST /internal/billing/fix-charge-end-date` with `subscription_id` and `extend_months: 12`
3. Verify with `GET /internal/billing/charge-status/{subscription_id}` — expect `status: active`
4. Check billing reconciliation report within 1 hour

### Escalation
If more than 100 subscriptions are affected, escalate to the billing engineering team immediately — likely a batch migration issue.

## Verification
Successful fix: charge-status returns `status: active` and a future `charge_end_date`.
