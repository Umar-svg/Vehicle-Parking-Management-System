# Requirements and verification

The [traceability matrix](RTM.csv) connects 40 functional requirements, eight quality requirements and six inverse constraints to 54 acceptance cases. Another 15 rows describe supporting rules and two track formal reviews. Jira and Zephyr identifiers are retained so the team can reconcile the records without sharing private workspace links.

## Recorded results on 25 December 2026

| Check | Recorded outcome |
| --- | --- |
| Backend | 40 tests passed, including simultaneous booking, entry and payment attempts |
| Frontend | Four tests passed. Type check and production build completed |
| Availability | 200 of 200 requests within three seconds at 50 concurrent users. 95th percentile 609.9 ms |
| Recovery | Restore and integrity check completed in 1.08 seconds with zero orphan rows |
| Browser layouts | Chrome passed at 360 px and 1280 px. Edge launch was blocked in the test environment |

These are project-run results. Automated checks and SRS acceptance cases are counted separately. Cycle **VPMS-R1** recorded 52 passes, one blocked case and one unexecuted case.

## Reproduce the Peshawar demo

As administrator, create Hayatabad Parking (Demo) in Phase 7, Hayatabad, Peshawar at PKR 80/hour and University Road Parking (Demo) in University Town, Peshawar at PKR 100/hour. Give each area two car slots and one motorcycle slot. These are sample rates. For entry tests assign a test attendant to the selected area.

In the local admin check, the dashboard increased from 11 to 17 total slots. Each report showed three available slots and zero revenue. Repeating U-01 in University Road was rejected. In a separate driver check, the app rejected a duplicate of PSH-2601 and released Central Parking A-01 after cancellation.

## Open checks

- **TC-44** needs five first-time drivers and five attendants. Use the [study worksheet](USABILITY_WORKSHEET.md).
- **TC-47** needs a successful Edge run. Chrome alone does not complete this case.
- **VPMS-55** awaits formal review. **VPMS-56** is a proposed change. The default hold remains 15 minutes.
