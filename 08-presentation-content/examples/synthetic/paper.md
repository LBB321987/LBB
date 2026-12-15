# SYNTHETIC MINIMAL EXAMPLE — A Toy Queue Scheduling Study

This is fabricated teaching material for interface testing only, not a formal competition case or a scientific claim about real systems.

## Problem

Synthetic service queues need a scheduling rule that reduces waiting without adding computing resources. The study asks whether a size-aware rule can reduce median queue time relative to first-in-first-out scheduling.

## Method

The toy method ranks synthetic jobs by estimated service size and arrival order. The comparison uses first-in-first-out as the baseline. Both rules are evaluated on the same 20 synthetic runs with identical arrival traces. No real user data are used.

## Results

The toy method reduced median queue time from 12.0 s to 9.0 s in 20 synthetic runs. The synthetic experiment reports a 25.0% reduction relative to the baseline. These observations apply only to the supplied toy generator.

## Limitations

The generator assumes independent job arrivals and known service sizes. The study does not establish performance on production workloads, and the small synthetic design does not support causal claims beyond this setup.

## Conclusion

Within this synthetic setup, size-aware scheduling is associated with lower median queue time. A justified next step is evaluation on independently held-out workload traces.
