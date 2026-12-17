# NVP+ Make.com Automation Suite

**The Make.com automations that run sign-up, verification enforcement and subscription changes for Neighborhood Value Plus (NVP+), plus the debugging lessons that made them reliable.**

![Status](https://img.shields.io/badge/status-pre--launch-2ea44f)
![Make.com](https://img.shields.io/badge/Make.com-automation-6D00CC?logo=make&logoColor=white)
![Stripe](https://img.shields.io/badge/Stripe-webhooks-635BFF?logo=stripe&logoColor=white)
![Glide](https://img.shields.io/badge/Glide-app_data-111111)

Built for [Neighborhood Value Plus](https://neighborhoodvalueplus.com), a neighborhood services platform.

## At a glance

| Scenario | What it does | Status |
|---|---|---|
| **Free Signup** | Creates a complete, correctly set-up member account the moment someone signs up | Production-ready |
| **Verification Enforcer** | Runs every morning and suspends accounts that missed their verification deadline | Production-ready, tested end to end |
| **Subscription Status Handler** | Reacts to Stripe subscription changes (cancelled, past due, reactivated) | In progress |
| **Supporting automations** | Emergency auto-assign, contractor job assignment, connection requests, family profiles, ad-watch rewards, scheduled resets and expirations, Twilio SMS and OneSignal push alerts | Built |

## The problem

NVP+ members pay, verify their address and earn access to services. Every one of those steps changes what a member can see in the app. If an account is created with a missing field, or a status is spelled differently in two places, a paying member can be locked out, or an unverified one can get in. Doing this by hand doesn't scale past a few dozen people.

## Architecture

```mermaid
flowchart LR
    subgraph Signup
        A["New sign-up"] --> B["Make.com webhook"]
        B --> C["Find member by email"]
        C --> D["Create member row<br/>with every field set"]
    end
    subgraph Daily["Every day, 6:00 AM Pacific"]
        E["Scheduler"] --> F["Load members"]
        F --> G["Iterator + filter:<br/>unverified and past deadline?"]
        G --> H["Suspend account"]
    end
    subgraph Billing
        I["Stripe subscription<br/>updated / deleted"] --> J["Router"]
        J --> K["Cancelled"]
        J --> L["Past due"]
        J --> M["Reactivated"]
    end
```

## How each scenario works

### 1. Free Signup

- A webhook receives the new sign-up.
- Make checks the member table for that email first.
- A router sends new and existing members down separate paths.
- The new member row is written with every field the app depends on: status **Active**, verification **Unverified**, a starting trust score of 50, six monthly activity counters at zero, and the onboarding fields set for a first visit.

### 2. Verification Enforcer

- Runs every day at 6:00 AM Pacific.
- **Free members** must verify before they get meaningful features, so an unverified free account is suspended right away.
- **Paid members** get a 30-day grace period from sign-up. Once that deadline passes without verification, the account is suspended.
- Suspension changes three fields together (status, active flag and account status), so every screen in the app agrees on what happened.

### 3. Subscription Status Handler (in progress)

- Listens for Stripe's subscription updated and subscription deleted events.
- A router sends each event to a cancelled, past-due or reactivated path. The cancelled path is partly built; the other two are next.

## Engineering decisions

| Decision | Why |
|---|---|
| Iterator + filter instead of a database query for the daily check | Glide only supports SQL filtering on its Big Tables. The member table is a native table, so filtering in Make was the reliable option. |
| No grace period for free members, 30 days for paid members | Paid members have already shown commitment and deserve time. Free accounts are the easiest to abuse. |
| Look up by email before creating a member | Prevents duplicate accounts when someone signs up twice. |
| Removed referral credits from the free sign-up path | The business rule is that free sign-ups don't earn referral rewards. Leaving the old modules in would have paid out by mistake. |
| One exact spelling for every status value | Visibility rules in the app compare text exactly, so "active" and "Active" are different values. |

## What broke and how I fixed it

| Problem | How I found it | Fix |
|---|---|---|
| Paying members could fail visibility checks | Stripe-side modules wrote `active` while the app's filters looked for `Active`. I traced it to the specific onboarding modules that wrote the lowercase value. | Standardized on `Active` everywhere and confirmed the fix in testing. |
| Writes that "succeeded" but changed nothing | Glide's table-write call returned HTTP 200 even when the write failed | I never trust the status code alone. After every important write, I read the actual row back to confirm it changed. |
| The sign-up lookup returned nothing | The query used an internal column ID where Glide expected the display column name | Rewrote the query with the display name and fixed the router's filter logic |
| New members were missing fields | The table write mapped to the wrong column IDs | Rebuilt the write module field by field and re-tested |
| Emergency alerts failed to send | An emoji in the push notification body broke the JSON sent to OneSignal | Fixed the message encoding |
| Row ID references failed | Make's formula language needs `$rowID` wrapped in backticks | Escaped it in every formula that uses it |

## Limitations and next steps

- **Subscription Status Handler:** finish the past-due and reactivated paths, then test each with Stripe's test events.
- **Paid sign-up:** two date fields (created date and join date) aren't written yet on the paid path.
- **Monitoring:** add an alert when any scenario run fails, instead of checking run history by hand.

## What's in this repository

- `README.md`: this write-up.
- The scenario exports aren't published, because they contain app and table IDs. This write-up describes the logic instead.
