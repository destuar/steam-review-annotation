# Iterative prompt optimization · Round 8

We reviewed all nine false positives and two false negatives from v7. The extra rule asks what role a detail plays in the writer’s claim. Details used to narrate a play session, make a joke or qualify an overall verdict provide weak evidence. A technical configuration linked to the reported limitation, or a design choice linked to a lost experience, can supply useful evidence. Separate synthetic examples illustrate these distinctions. The team’s majority codes, original M1 text, model and settings are fixed. [All v7 errors](../sol-6.2-v7/errors.csv)

Stop at the first complete development run whose useful F1 exceeds 0.95. Measure false positives and false negatives on the original 100 after the prediction lock. V8 has no access to validation inputs or labels.
