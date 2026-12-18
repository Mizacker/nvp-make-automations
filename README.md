# Neighborhood Value Plus Make.com Automation Suite

**The Make.com automations behind sign-up, verification, billing and rewards for Neighborhood Value Plus, and how I moved the source of truth into Supabase while keeping every sign-up flowing.**

![Status](https://img.shields.io/badge/status-pre--launch-2ea44f)
![Make.com](https://img.shields.io/badge/Make.com-automation-6D00CC?logo=make&logoColor=white)
![Supabase](https://img.shields.io/badge/Supabase-source_of_truth-3ECF8E?logo=supabase&logoColor=white)
![Stripe](https://img.shields.io/badge/Stripe-webhooks-635BFF?logo=stripe&logoColor=white)
![Glide](https://img.shields.io/badge/Glide-app-111111)

Built for [Neighborhood Value Plus](https://neighborhoodvalueplus.com), a neighborhood services platform.

## At a glance

| Automation | What it does | Status |
|---|---|---|
| **Free Signup** | Creates the member account, links it to the Supabase identity record and sends the welcome email, without ever blocking the sign-up | Live-tested |
| **Paid Signup (Stripe)** | Same identity link for paid residents, run as a parallel branch so checkout stays fast | Rebuilt and validated |
| **Verification** | Limits or suspends accounts that haven't verified their address in time. The decision itself now lives in Supabase. | Live |
| **Subscription Status Handler** | Reacts to Stripe subscription changes (cancelled, past due, reactivated) | In progress |
| **Survey rewards** | Captures paid survey completions, credits the right member and reverses rewards the survey partner takes back | Built and tested end to end |
| **Supabase Router** | One Make entry point that passes app requests to Supabase and sends the result back to the app | Live |

## The problem

Neighborhood Value Plus members pay, verify their address and earn rewards. Every one of those steps changes what a member can see and spend in the app. A missing field, a status spelled two ways, or a reward written twice can lock out a paying member or pay someone who shouldn't be paid. The automations have to be correct, and they have to keep working while the data underneath them moves.

## Architecture

```mermaid
flowchart LR
    subgraph Signup
        A["Free or paid sign-up"] --> B["Create member in the app"]
        B --> C["Wait for the app's member ID"]
        C -->|found| D["Link to Supabase identity"]
        C -->|still missing after retry| E["Pending queue in Supabase"]
        D --> F["Welcome email"]
        E --> F
    end
    subgraph Rewards
        G["Survey partner webhook"] --> H["Look up member in Supabase"]
        H --> I["Record completion"]
        J["Partner reversal"] --> K["Raw log"] --> L["Negative ledger entry"]
    end
    subgraph Billing
        M["Stripe subscription<br/>updated / deleted"] --> N["Router"]
    end
    subgraph Router["Supabase Router"]
        O["App request"] --> P["Supabase function"] --> Q["Result back to the app"]
    end
```

## How the main automations work

### 1. Free Signup

- The app creates the member row, but it fills in its own member ID a few seconds later, not at the moment the row is made.
- So Make waits 3 seconds, looks the member up, and checks whether the ID is there.
- If it isn't, Make waits and checks once more.
- If it's still missing, the member goes into a pending queue in Supabase to be matched later, instead of failing.
- Every one of the three paths ends with the welcome email, so no new member is ever left waiting on a background sync.

### 2. Paid Signup (Stripe)

- Paid residents need the same identity link, because survey rewards are credited by looking members up in Supabase. Before this fix, paid members were invisible to that lookup.
- I added the same wait, retry and pending pattern as a second, parallel branch next to the welcome email, so checkout speed didn't change.
- Only the resident path gets it. Business sponsors and creators don't take surveys, so they don't need the link.

### 3. Verification

- New members have a set window to verify their address, with limited access until they do.
- When an account is suspended, every related field changes together, so every screen in the app agrees.
- Since November 2026 the verification decision runs in Supabase, called through the Supabase Router, so the rule lives in one place.

### 4. Survey rewards and reversals

- When a member finishes a paid partner survey, the partner calls a Make webhook.
- Make looks the member up in Supabase and records the completion there. I chose Supabase over the app's own tables on purpose, so payout data has one home.
- When the partner later reverses a completion, a raw logger stores the event exactly as received, and a separate writer adds a negative reward entry and marks it processed, so a reversal can never be applied twice. I tested this end to end on a test account.

### 5. Supabase Router

- In November 2026 I decided to move every system's source of truth into Supabase.
- New features are called straight from the app. Make keeps the jobs it's best at: Stripe events, scheduled runs, and a router that passes app requests to Supabase functions and sends the answer back.

## Engineering decisions

| Decision | Why |
|---|---|
| Never block a sign-up on a background sync | A pending queue can be matched later. A lost sign-up can't be recovered. |
| Parallel branch for the paid identity link | Checkout speed is what paying members notice. The sync can finish a few seconds later. |
| Survey and payout data in Supabase, not the app's tables | One home for money-related data, with database-level rules and audit history. |
| Log reversals raw before acting on them | The partner's status codes weren't fully documented, so I keep the original event and only act on what I can match. |
| Iterator + filter instead of a database query for app lookups | Glide only supports SQL filtering on its Big Tables. The member table is a regular table, so filtering in Make was the reliable option. |
| One exact spelling for every status value | Visibility rules in the app compare text exactly, so "active" and "Active" are different values. |
| Failure alerts to a watched inbox | Make emails on any failed run or switched-off scenario. Sending them to an inbox I check daily means a failure reaches me instead of waiting in run history. |

## What broke and how I fixed it

| Problem | How I found it | Fix |
|---|---|---|
| Sign-ups failed to link to Supabase | The app's member ID is filled in a few seconds after the row is created, so an instant write hit a required-field error | Wait, retry once, then fall back to a pending queue. Every path still sends the welcome email. |
| Make refused to save a scenario with a router after an if/else | Confirmed with Make support: an if/else left open blocks every later router in the same flow, even one that isn't nested inside it | Close every if/else (and every nested level) with its own Merge before any router |
| Paying members could fail visibility checks | Some modules wrote `active` while the app's filters looked for `Active` | Standardized on `Active` everywhere and confirmed the fix in testing |
| Writes that "succeeded" but changed nothing | Glide's table-write call returned HTTP 200 even when the write failed | After every important write, I read the row back to confirm it changed |

## What I retired

When the product changed, I turned off the automations that no longer fit instead of leaving them running, and moved the jobs that still mattered into Supabase. Fewer moving parts means fewer silent failures.

## Limitations and next steps

- **Subscription Status Handler:** finish the past-due and reactivated paths, then test each with Stripe's test events.
- **Finish the move to Supabase:** point the remaining app actions at Supabase functions and remove the old Make steps they replace.

## What's in this repository

| Path | What it is |
|---|---|
| `README.md` | This write-up |
| `samples/` | Example webhook payloads and run outcomes, all with made-up data |
| `logic/signup_link.py` | A plain-Python model of the sign-up link and the reversal rule, so the logic can be read and tested |
| `logic/test_signup_link.py` | Tests for the three sign-up outcomes and for a reversal that is only applied once |

Run the tests with Python 3, no installs needed:

```bash
cd logic
python3 test_signup_link.py
```

The real scenario exports aren't published, because they contain app and table IDs. The samples and the logic model show how the scenarios behave without exposing them.
