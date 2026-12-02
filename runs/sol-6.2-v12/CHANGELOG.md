# Iterative prompt optimization · Round 12

Retain the best earlier prompt's strongest-candidate test, but make explicit that the candidate must stand on its own as feedback about the game or how it is offered. This should reduce false positives from incidental detail without requiring incident-level evidence when a design contrast already explains a particular shortfall.

Sol reviewed all 7 development misses from v11 and contrasting correct decisions. The classifier receives the frozen M1 rubric and the new generalized instructions. The optimizer and classifier use separate requests. The development F1 stopping rule remains strictly above 0.95. [All preceding errors](../sol-6.2-v11/errors.csv) · [Optimizer request](optimization/optimizer-request.json) · [Optimizer response](optimization/optimizer-response.json)
