# Iterative prompt optimization · Round 11

The highest-F1 prompt already preserves recall. Add one explicit claim-versus-cue check: the review must itself report an outcome or pattern, identify a design choice worth preserving or changing, or connect an approach to a particular experience. Do not supply that missing relationship from a topic reference, metaphor, aside, or rhetorical implication. This is not a requirement for more detail: a clear claim about scope or a direct requirement can be enough.

Sol reviewed all 5 development misses from v10 and contrasting correct decisions. The classifier receives the frozen M1 rubric and the new generalized instructions. The optimizer and classifier use separate requests. The development F1 stopping rule remains strictly above 0.95. [All preceding errors](../sol-6.2-v10/errors.csv) · [Optimizer request](optimization/optimizer-request.json) · [Optimizer response](optimization/optimizer-response.json)
