# Spend It Right

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

Brand managers planning creator campaigns. They need to turn a launch goal and a budget into a recommendation they can explain and approve, without having to operate a creator database or interpret a model report.

## Product Purpose

Help a manager decide which creators to back, how much to allocate, and what results to expect before committing spend. A manager can describe a campaign in plain language, review the recommendation, challenge a pick, revise the brief or budget, and approve the resulting plan.

## Operating Context

- The EnCode 2027 and Live2.ai brief uses a ₹10 lakh sunscreen launch for college students as an example. A manager should be able to ask why a creator was skipped or cut the budget to ₹6 lakh and understand what changed.
- The working planner is in `SpendItRight-frontend/src/main.tsx`. The repository `README.md` documents the live app, example flow, forecasts, model limits, and QA checks.
- Keep the conversation, allocation, forecast range, and next action legible through the same workflow on desktop and mobile.

## Capabilities and Constraints

- Ask for clarification only when it would materially change the plan. Present a single recommendation informed by Trend Scout, Influencer Intel, and Campaign Auditor. Explain consequential disagreements where the manager makes a decision.
- Influencer Intel uses a model trained on real posts. Recommendations respond to model predictions. The language model handles conversation and explanation. Figures must come from the manager, data, or models.
- Show the expected result, its 80% forecast range, per-creator spend, and material tradeoffs. Clearly label simulated fees and sample data. Use Indian rupee formatting.
- Keep creator identities anonymized. Describe unusual patterns as reasons to review.
- Preserve the manager's ability to revise the budget, pin or drop a creator, compare alternatives, and see what changed before approval.

## Brand Commitments

Keep the Spend It Right name and stay close to the current warm neutral palette and existing accent colors. Aim for a minimal interface with richness from typography, spacing, and clear hierarchy. Use subtle motion to show feedback or changes to the plan. Respect reduced-motion preferences.

## Product Principles

- Start with the campaign goal and make the next decision obvious.
- Put the recommendation first and make the supporting evidence easy to inspect.
- Show uncertainty and changes in terms the manager can act on.
- Keep the manager in control from the first brief through approval.
