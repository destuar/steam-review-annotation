# Iterative prompt optimization · Round 15

Version 14 appears to give too much weight to topic specificity: a feature name, narrow context, or precise number can make a verdict sound like a finding. Version 12 usually resisted that inference but still overcredited a performance aside, an implied repetition complaint, and praise attached to named activities. Require specificity in what is asserted, not merely in what it is about.

Sol reviewed all 6 development misses from v14 and contrasting correct decisions. The classifier receives the frozen M1 rubric and the new generalized instructions. The optimizer and classifier use separate requests. The development F1 stopping rule remains strictly above 0.95. [All preceding errors](../sol-6.2-v14/errors.csv) · [Optimizer request](optimization/optimizer-request.json) · [Optimizer response](optimization/optimizer-response.json)
