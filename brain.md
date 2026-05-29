# ip_backend_command_center — Brain

## Status: ARCHITECTURE FINALIZED — no scans, GSI-only
> Last updated: 2026-05-29
> Scale target: 10,000 companies | 50,000 AppUsers
> Constraint: ZERO table scans anywhere

---

## Core Mental Model

```
company = pivot point (container, identity)
           │
           ├── AppUsers  → the people who actually pay (main data target)
           ├── Leads     → business activity under this company
           └── pdf-design → templates this company uses

You never query companies by status or plan.
You select a company, then dive into everything under it.
```

---

## AWS Config
| Item              | Value                        |
|-------------------|------------------------------|
| Region            | ap-south-1                   |
| Cognito Pool ID   | ap-south-1_1ROq40VEI         |
| Cognito Pool Name | salesapp-pool (read-only)    |
| Auth              | API Key via Usage Plan       |

---

## Table Names
| Purpose          | DynamoDB Table   | Owner     |
|------------------|------------------|-----------|
| Companies        | company          | main app  |
| App Users        | AppUsers         | main app  |
| Leads            | Leads            | main app  |
| Marketplace      | pdf-design       | main app  |
| Lead Counters    | ip_lead_counter  | THIS SAM  |
| Analytics Cache  | ip_analytics     | THIS SAM  |

---

## company table — access pattern

company is ONLY accessed by direct key lookup.
No GSIs needed. No status/plan queries. No listing.
Two ways to access:

```
1. Know the company code:
   Query PK = "WH"
   → returns the single item (SK = email)

2. From dashboard: company codes come from ip_lead_counter
   (every active company appears there automatically)
```

The company item gives you: profile, contact, settings, financials, compliance.
From there you pivot to AppUsers (CompanyBillingGSI) and Leads (PK query).

---

## ip_lead_counter — Full Explanation

### Purpose
Real-time running counters for leads created per company per day.
Written by the lead Gatekeeper Lambda (atomic ADD).
Never updated by a scan. Never queried with a scan.

### Key Design
```
PK: entity  (String)    "WH" | "global"       ← company or platform total
SK: date    (String)    "2026-05-29"          ← the day
```

Why entity as PK:
  Main table is company-first.
  Query PK="WH" → all of WH's lead history across all dates.
  Query PK="WH" SK BETWEEN dates → WH's date range.
  GetItem PK="WH" SK="2026-05-29" → WH today exactly.
  GetItem PK="global" SK="2026-05-29" → platform total today.

Why date as SK:
  ISO format "YYYY-MM-DD" sorts naturally → BETWEEN range queries work out of the box.

### DateEntityGSI (PK: date, SK: entity)
Why it exists:
  Main table is company-first (per-company history).
  GSI flips it: date-first → "all companies for today" in one query.
  Query PK="2026-05-29" → every company + global entry for that date.
  Used by dashboard "today's leads per company" view.

### Example Items in the Table

```json
{
  "date": "2026-05-29",
  "entity": "global",
  "lead_count": 28,
  "budget_total": 1850000,
  "pax_total": 65
}
```
```json
{
  "date": "2026-05-29",
  "entity": "WH",
  "lead_count": 3,
  "budget_total": 250000,
  "pax_total": 6
}
```
```json
{
  "date": "2026-05-29",
  "entity": "ShivShakti_Traders",
  "lead_count": 5,
  "budget_total": 1000000,
  "pax_total": 4
}
```
```json
{
  "date": "2026-05-28",
  "entity": "global",
  "lead_count": 19,
  "budget_total": 940000,
  "pax_total": 38
}
```
```json
{
  "date": "2026-05-28",
  "entity": "WH",
  "lead_count": 2,
  "budget_total": 140000,
  "pax_total": 4
}
```

### Query Examples
```
Company WH over last 30 days (main table — company-first):
  Query PK="WH", SK BETWEEN "2026-05-01" AND "2026-05-29"
  → [{date:"2026-05-01", lead_count:1}, {date:"2026-05-03", lead_count:2}, ...]

Global total today (main table — direct GetItem):
  GetItem PK="global", SK="2026-05-29"
  → {entity:"global", date:"2026-05-29", lead_count:28, budget_total:1850000}

WH total today (main table — direct GetItem):
  GetItem PK="WH", SK="2026-05-29"
  → {entity:"WH", date:"2026-05-29", lead_count:3, budget_total:250000}

Today's leads, ALL companies (DateEntityGSI — date-first):
  DateEntityGSI Query PK="2026-05-29"
  → [{entity:"WH", lead_count:3}, {entity:"ShivShakti", lead_count:5}, {entity:"global", lead_count:28}]
```

### Written by Gatekeeper Lambda (2 atomic writes per lead):
```python
# Per company
UpdateItem Key={date:"2026-05-29", entity:"WH"}
           ADD lead_count 1, budget_total 150000, pax_total 2

# Global total
UpdateItem Key={date:"2026-05-29", entity:"global"}
           ADD lead_count 1, budget_total 150000, pax_total 2
```

---

## ip_analytics — Full Explanation

### Purpose
Pre-computed analytics that would be expensive or impossible to query live.
Specifically: lead funnel per company, destination trends, subscription health snapshot.
Written by AnalyticsStreamFn (Leads MODIFY stream).

### Key Design
```
PK: stat_type  (String)    "funnel" | "destinations" | "subscription"
SK: entity     (String)    "global" | "WH" | company_code
```

Why stat_type as PK:
  Query PK = "funnel" → returns ALL companies' funnel data in one query.
  This is how /analytics/conversion gets all companies at once.
  Query PK = "subscription" SK = "global" → platform-wide subscription health.

Why entity as SK:
  GetItem PK="funnel", SK="WH" → WH's funnel only (fast drill-down).

### AccountHealthGSI (PK: account_health, SK: entity)
Why it exists:
  To get all "dead" accounts without scanning.
  account_health is a flat String attribute on every funnel item.
  Possible values: "active" | "dead" | "new"
  "dead" = last_lead_date > 30 days ago
  "new"  = company created in last 7 days
  "active" = has lead activity in last 30 days

### Example Items in the Table

```json
{
  "stat_type": "funnel",
  "entity": "WH",
  "account_health": "active",
  "LeadCreate": 12,
  "Quoted": 8,
  "Converted": 5,
  "Lost": 3,
  "total": 28,
  "conversion_rate": "0.178",
  "last_lead_date": "2026-05-29T12:31:43",
  "budget_total": 1250000,
  "budget_converted": 520000,
  "updated_at": "2026-05-29T12:31:43"
}
```
```json
{
  "stat_type": "funnel",
  "entity": "ShivShakti_Traders",
  "account_health": "active",
  "LeadCreate": 1,
  "Quoted": 1,
  "Converted": 1,
  "Lost": 0,
  "total": 3,
  "conversion_rate": "0.333",
  "last_lead_date": "2026-05-23T09:39:59",
  "budget_total": 1000000,
  "budget_converted": 1000000,
  "updated_at": "2026-05-23T09:39:59"
}
```
```json
{
  "stat_type": "destinations",
  "entity": "WH",
  "account_health": "active",
  "top": {
    "Maldives": {"count": 15, "budget_avg": 130000},
    "Bali":     {"count": 8,  "budget_avg": 90000},
    "Dubai":    {"count": 5,  "budget_avg": 75000}
  },
  "updated_at": "2026-05-29T12:31:43"
}
```
```json
{
  "stat_type": "destinations",
  "entity": "global",
  "account_health": "active",
  "top": {
    "Maldives": {"count": 145, "budget_avg": 120000},
    "Bali":     {"count": 98,  "budget_avg": 85000},
    "Thailand": {"count": 76,  "budget_avg": 60000},
    "Dubai":    {"count": 71,  "budget_avg": 78000}
  },
  "updated_at": "2026-05-29T12:31:43"
}
```
```json
{
  "stat_type": "subscription",
  "entity": "global",
  "account_health": "active",
  "users_active": 3200,
  "users_expiring_7d": 45,
  "users_expiring_30d": 180,
  "users_expired": 120,
  "companies_total": 250,
  "cognito_estimated": 50000,
  "updated_at": "2026-05-29T12:30:00"
}
```

### Query Examples
```
All company funnels (conversion view):
  Query PK = "funnel"
  → all companies, each with their funnel stats

Single company funnel:
  GetItem PK="funnel", SK="WH"
  → WH's funnel only

All dead accounts:
  AccountHealthGSI Query PK = "dead"
  → all entities where last_lead_date > 30 days

Global destination trends:
  GetItem PK="destinations", SK="global"
  → top destinations across all companies

Platform subscription health:
  GetItem PK="subscription", SK="global"
  → user counts, expiry stats
```

### Written by IPCounterHandlerFn:
Triggered by EventBridge — two event types from the main app Lead Lambda:

LeadCreated event:
  → ip_lead_counter UpdateItem ADD (company + global)
  → ip_analytics[funnel][company]  SET LeadCreate+1, budget_total, last_lead_date, account_health
  → ip_analytics[destinations][company+global] ADD destination count

LeadUpdated event (status change):
  → Query CompanyStatusIndex for all statuses for this company (fresh recount)
  → ip_analytics[funnel][company] SET all status counts, conversion_rate, account_health

---

## GSI Registry (Final — Cleaned Up)

### On main app tables — EXISTING (no changes needed)
| Table     | GSI Name              | PK                    | SK                    |
|-----------|-----------------------|-----------------------|-----------------------|
| AppUsers  | CompanyBillingGSI     | company               | subscription_end_date |
| AppUsers  | ExpirationGSI         | subscription_status   | subscription_end_date |
| Leads     | CompanyStatusIndex    | DA_company_Status     | CreatedAt             |
| Leads     | CompanyTripIndex      | company               | TripId                |
| Leads     | SalesStatusIndex      | DA_Sales_Status       | CreatedAt             |

### On main app tables — NEW (add to existing tables)
| Table      | GSI Name          | PK     | SK          | Flat attr needed? |
|------------|-------------------|--------|-------------|-------------------|
| pdf-design | DesignTypeGSI     | type   | createddate | NO — already flat |
| pdf-design | DesignOwnerGSI    | owner  | name        | NO — already flat |

### On new tables this SAM creates
| Table            | GSI Name           | PK             | SK     |
|------------------|--------------------|----------------|--------|
| ip_lead_counter  | DateEntityGSI      | date           | entity |
| ip_analytics     | AccountHealthGSI   | account_health | entity |

REMOVED: CompanyStatusGSI, CompanyPlanGSI (not needed — company is pivot only)

---

## Complete Query Map (No Scans)

### Dashboard
```
Cognito count         DescribeUserPool → EstimatedNumberOfUsers
Active users          ExpirationGSI Query PK="active" Select=COUNT
Expiring 7d           ExpirationGSI Query PK="active" SK BETWEEN today +7d
Leads today           ip_lead_counter Query PK=today  (all companies + global)
Subscription snapshot ip_analytics GetItem PK="subscription" SK="global"
Marketplace count     DesignTypeGSI PK="quote" COUNT + PK="invoice" COUNT
```

### Company dive
```
Company profile       company Query PK="WH"
All users in company  CompanyBillingGSI Query PK="WH"
All leads in company  Leads Query PK="WH"
Company funnel        ip_analytics GetItem PK="funnel" SK="WH"
Company destinations  ip_analytics GetItem PK="destinations" SK="WH"
Company lead history  EntityDateGSI Query PK="WH" SK BETWEEN dates
Designs for company   DesignOwnerGSI Query PK="WH"
```

### Users (AppUsers — the paying customers)
```
All active users        ExpirationGSI Query PK="active"
Expiring in 7 days      ExpirationGSI Query PK="active" SK BETWEEN today +7d
Expiring in 30 days     ExpirationGSI Query PK="active" SK BETWEEN today +30d
Expired users           ExpirationGSI Query PK="expired"
Users in company        CompanyBillingGSI Query PK="WH"
Single user             GetItem PK=Email
```

### Leads
```
Company leads in range  Leads Query PK="WH" SK BETWEEN dates
By company+status       CompanyStatusIndex Query PK="WH#Converted"
By salesperson          SalesStatusIndex Query PK="email#status"
By TripId               CompanyTripIndex Query PK="WH" SK="XXSG722"
Today per company       ip_lead_counter Query PK=today
Today global            ip_lead_counter GetItem PK=today SK="global"
Funnel per company      ip_analytics GetItem PK="funnel" SK="WH"
All funnels             ip_analytics Query PK="funnel"
```

### Analytics
```
Dead accounts           AccountHealthGSI Query PK="dead"
New accounts            AccountHealthGSI Query PK="new"
All conversion rates    ip_analytics Query PK="funnel"
Top destinations global ip_analytics GetItem PK="destinations" SK="global"
Top destinations by co. ip_analytics GetItem PK="destinations" SK="WH"
Subscription health     ip_analytics GetItem PK="subscription" SK="global"
```

### Marketplace
```
Quote templates         DesignTypeGSI Query PK="quote"
Invoice templates       DesignTypeGSI Query PK="invoice"
Admin templates         DesignOwnerGSI Query PK="admin"
Company templates       DesignOwnerGSI Query PK="WH"
Single template         GetItem PK=name
```

---

## Lambda Functions (6)
| Function           | Trigger              | Purpose                                                      |
|--------------------|----------------------|--------------------------------------------------------------|
| DashboardFn        | API Gateway          | GET /dashboard                                               |
| EntitiesFn         | API Gateway          | /companies /users /cognito                                   |
| LeadsFn            | API Gateway          | /leads                                                       |
| AnalyticsFn        | API Gateway          | /analytics                                                   |
| MarketplaceFn      | API Gateway          | /marketplace                                                 |
| IPCounterHandlerFn | EventBridge Rule     | LeadCreated + LeadUpdated → ip_lead_counter + ip_analytics   |

NO DynamoDB Streams anywhere. EventBridge is the only cross-service trigger.

---

## What Needs to Change in Main App

1. Lead Lambda (lambda_handler — POST + PUT)
   → After each operation, fire ONE EventBridge event (async, non-blocking)
   → POST (add_lead) → DetailType: "LeadCreated"
   → PUT  (update_lead) → DetailType: "LeadUpdated"
   → That's it. Core logic untouched.

2. pdf-design table
   → Add DesignTypeGSI (PK=type, SK=createddate)
   → Add DesignOwnerGSI (PK=owner, SK=name)
   → No data changes needed (type + owner already flat)

REMOVED: DynamoDB Stream on Leads table (EventBridge replaces it entirely)

---

## Cost — Final
| Service              | Monthly at 10k companies |
|----------------------|--------------------------|
| DynamoDB (all ops)   | ~$0.35                   |
| Lambda               | $0.00 (free tier)        |
| API Gateway          | ~$0.02                   |
| CloudWatch           | ~$0.20                   |
| EventBridge          | ~$0.003 (3k events/mo)   |
| **TOTAL**            | **~$0.57/month**         |

---

## Decision Log
| Date       | Decision                                          | Reason |
|------------|---------------------------------------------------|--------|
| 2026-05-29 | Project created                                   | — |
| 2026-05-29 | Auth = API Key (Usage Plan)                       | Owner has no app profile |
| 2026-05-29 | Zero scans constraint                             | Scale + cost |
| 2026-05-29 | company = pivot only, no GSIs needed              | We dive via company code, not filter by company attrs |
| 2026-05-29 | AppUsers = primary data target (paying customers) | They hold subscription, plan, status |
| 2026-05-29 | ip_lead_counter PK=date SK=entity                 | "All companies today" = 1 query |
| 2026-05-29 | ip_analytics PK=stat_type SK=entity               | "All funnels" = 1 query; drill-down = GetItem |
| 2026-05-29 | AccountHealthGSI on ip_analytics                  | Dead account list without scan |
| 2026-05-29 | Removed CompanyStatusGSI + CompanyPlanGSI          | Company is never filtered by attrs |
| 2026-05-29 | Gatekeeper → ip_lead_counter (atomic ADD)         | Real-time, ~$0 cost |
| 2026-05-29 | IPCounterHandlerFn via EventBridge                | Funnel + destinations always current; no streams needed |
| 2026-05-29 | No cron anywhere                                  | GSIs + event-driven covers everything |
| 2026-05-29 | Target cost ~$0.59/month at 10k companies         | All indexed, no periodic scans |

---

## Build Phases (8)
Phase 1 — Skeleton ✅ DONE
  template.yaml, samconfig.toml, .env.example
  shared layer (dynamo_client, cognito_client, response, patch_builder)
  ip_lead_counter table + DateEntityGSI
  ip_analytics table + AccountHealthGSI
  API Gateway + Usage Plan + API Key
  6 Lambda stubs (deploy-ready, return 200 placeholders)
  3 test event payloads

Phase 2 — IPCounterHandlerFn (EventBridge LeadCreated/LeadUpdated → ip_lead_counter + ip_analytics)
Phase 3 — Dashboard
Phase 4 — Entities (companies, users, cognito)
Phase 5 — Leads
Phase 6 — Analytics
Phase 7 — Marketplace
Phase 8 — Polish (logging, alarms, tests)
