# Golddigger V2 | WP00 owner decisions

All six items from OPUS-BRIEF-extracted.txt §0.4 (lines 46–65) remain open. Interim positions are specification defaults for review. No configuration changed.

|ID|Owner question|Interim position|Evidence needed for resolution|
|---|---|---|---|
|1|How should ₹10,000 daily and ₹15,000 weekly loss limits interact with the 5% peak drawdown objective?|Preserve approved baseline. Compare profiles separately.|WP04/13, G07. Confirm baseline version and binding limits. Compare breaches, equity paths and isolated risk changes.|
|2|Which events start the 30-minute ordinary and 15-minute handover cooldowns, and how do overlapping clocks apply?|Keep separate rules. Do not infer a general shorter cooldown.|WP06, G01/G07. Review timestamped boundary cases, expired intents and confirmed switches.|
|3|How does three-loss strategy suspension interact with two losses per side per day?|Stricter existing cap prevails. Keep distinct counters.|WP04, G07. Confirm reset scope using net losses, an intervening win, side changes and day rollover.|
|4|Should the simulator exit at 15:30 IST or adopt a 15:25 safety cutoff?|Retain 15:30 pending comparison of both.|WP03/13, G01/G06. Compare executable quotes, costs and unresolved exposure near close.|
|5|Which drawdown definition binds each gate?|Report closed-trade and marked-to-market drawdown separately. Label the series used by each check.|WP04/13, G07. Approve gate mapping after comparing open losses, peaks and missing marks.|
|6|Do provider terms permit derived market information to reach an external model?|Astra disabled. No transmission. Only sanitized derived aggregates could be considered after terms and authorization are confirmed.|WP11, G13–15. Require field-level licensing review, privacy checks, owner authorization and failure-isolation evidence.|

Record any future resolution with owner, date, scope, evidence and affected version. Silence leaves the question open.
