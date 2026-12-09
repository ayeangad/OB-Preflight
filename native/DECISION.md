# What result would change a decision (written before results)

The run is only worth sending if it changes something Openbenchmarks would do before its v2 private run. Two outcomes qualify:

1. **Opacity check.** The no-search arm passes a ticket in at least 2 of 3 repeats. That ticket's route is guessable from memory for this model, contrary to its own `why_opaque` note, so the question set needs revising before the paid run. Threshold to report as a finding: at least 3 such tickets out of 30. With fewer, it is listed as an observation.
2. **Native-search gap.** Native search improves on no-search by at least 6 tickets (paired, sign test p < 0.05). Or it fails a cluster of tickets for one identifiable reason, such as JS-rendered docs or wrong-version pages. Either would justify a separately labelled native-search arm in a later v2 release.

If neither happens, the honest outcome is "exploratory check, no decision changes". N is then not the flagship, and that is reported plainly.
