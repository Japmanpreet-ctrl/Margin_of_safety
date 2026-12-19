# Readiness gap closure report

## State

The scheduler remains unregistered. No film was approved, uploaded or published. Existing outputs and databases were preserved.

## Asset acquisition

Prompt 4 provides a NASA search adapter and a local cache. The new public-media module adds Smithsonian, Commons and USGS retrieval, explicit NTSB document ingestion, cached digest verification and conservative rights and relevance checks. Optional verified provenance is retained in the documentary specification and render plan. The existing production runner does not automatically select or display these external assets. Blender is installed locally, but automatic topic-specific Blender generation remains unimplemented.

Actual retrieval results are recorded in [the trial data](READINESS_ASSET_RETRIEVAL_RESULTS.json). NASA returned five candidates and one image downloaded. USGS returned one PDF and downloaded it. The NTSB Fern Hollow PDF downloaded. Smithsonian returned no usable CC0 media for the query. Commons reported that search was too busy. Downloaded files remain in the temporary trial cache. Unknown rights remain ineligible. The USGS query result was unrelated to the intended engineering topic and was not selected.

## Genesis scene review

The review used sampled frames from the final video. Full playback, audio listening and phone-device testing remain outstanding.

| Scene | Verdict | Findings |
|---|---|---|
| 1 | PASS | Capsule descent and landing site establish the opening. |
| 2 | PASS | Recovery sequence is labeled as planned. Visible movement supports the illustration. |
| 3 | NEEDS HUMAN REVIEW | Orientation comparison is legible in sampled frames. Confirm the schematic against the actual switch geometry. |
| 4 | NEEDS HUMAN REVIEW | Moving mass and open contact illustrate the failure. Check motion and physical direction during playback. |
| 5 | NEEDS HUMAN REVIEW | Chain diagram supports the lesson. Review pacing and narration emphasis. |

Captions appear legible in the sampled frames. Phone readability, pronunciation, natural delivery, sound balance and transitions need human playback. The historical sequence distinguishes the planned recovery from the failed deployment. The film is suitable for human review and remains unapproved.

## Topic records

The following records contain five source-linked scene passages and authored diagrams. Structural checks passed. Independent historical verification and visual fidelity review remain necessary for each film.

| Topic | Source | Scenes | Review |
|---|---|---:|---|
| Heathrow A319 fan cowls | [Aircraft Accident Report 1/2015 - Airbus A319-131, G-EUOE, 24 May 2013](https://www.gov.uk/aaib-reports/aircraft-accident-report-1-2015-airbus-a319-131-g-euoe-24-may-2013) | 5 | Human factual and visual review |
| Grange-over-Sands embankment washout | [Report 02/2025: Derailment of a passenger train at Grange-over-Sands](https://www.gov.uk/raib-reports/report-02-slash-2025-derailment-of-a-passenger-train-at-grange-over-sands) | 5 | Human factual and visual review |
| MSC Napoli hull buckling | [Structural failure of container vessel MSC Napoli and subsequent beaching](https://www.gov.uk/maib-reports/structural-failure-of-container-vessel-msc-napoli-in-the-english-channel-resulting-in-beaching-at-branscombe-bay-england) | 5 | Human factual and visual review |
| Genesis sample return capsule | [Genesis Mishap Investigation Board lessons learned](https://llis.nasa.gov/lesson/1733) | 5 | Human factual and visual review |
| Three Mile Island Unit 2 | [NUREG-0600 Investigation into the March 28, 1979 Three Mile Island Accident](https://tmi2kml.inl.gov/Documents/2c-L2-NUREG/NUREG-0600%2C%20Investigation%20into%20the%2003-28-1979%20TMI%20Accident%20by%20the%20Office%20of%20IE%20%281979-08%29.pdf) | 5 | Human factual and visual review |
| Northeast blackout | [Final Report on the August 14, 2003 Blackout, chapter 5](https://ferc.gov/sites/default/files/2020-05/ch5.pdf) | 5 | Human factual and visual review |
| Didion Milling dust explosions | [Didion Milling Company Explosion and Fire](https://www.csb.gov/didion-milling-company-explosion-and-fire-/) | 5 | Human factual and visual review |
| Fern Hollow bridge | [Opening Statement: Collapse of the Fern Hollow Bridge](https://www.ntsb.gov/Advocacy/Activities/Pages/Homendy-20240221.aspx) | 5 | Human factual and visual review |
| L Ambiance Plaza lift slab | [Investigation of L’Ambiance Plaza Building Collapse in Bridgeport, Connecticut](https://www.nist.gov/publications/investigation-lambiance-plaza-building-collapse-bridgeport-connecticut-nbs-ir-87-3640) | 5 | Human factual and visual review |
| Teton Dam failure | [Report of the Independent Panel to Review Cause of Teton Dam Failure](https://www.usbr.gov/pn/snakeriver/dams/uppersnake/teton/1976failure.pdf) | 5 | Human factual and visual review |
| Ocean Guardian engine bearing | [Wrong Size Bearing Leads to Engine Failure and Fire on Supply Vessel](https://www.ntsb.gov/news/press-releases/Pages/NR20230524A.aspx) | 5 | Human factual and visual review |
| Cambrian Coast temporary speed data | [Report 17/2019: Loss of safety critical signalling data on the Cambrian Coast line](https://www.gov.uk/government/news/report-172019-loss-of-safety-critical-signalling-data-on-the-cambrian-coast-line) | 5 | Human factual and visual review |
| Hengchun submarine cable disruption | [International Advisory Body on Submarine Cable Resilience publication](https://www.itu.int/digital-resilience/submarine-cables/wp-content/uploads/sites/2/2026/07/IAB-Publication-2026.pdf) | 5 | Human factual and visual review |
| Boston Scientific capacitor depletion recall | [Class 2 Device Recall Essentio](https://www.accessdata.fda.gov/scripts/cdrh/cfdocs/cfRES/res.cfm?id=187839) | 5 | Human factual and visual review |

## Tests

51 selected offline tests passed, including media caching, rights eligibility, local failure handling, scene plans and queue behavior. TypeScript previously passed. The entire offline suite has not been established as passing. Authorization and publishing tests were not run. Their behavior remains unverified.

## Recommendation

Keep the scheduler unregistered. Automatic external-media integration, source-specific retrieval coverage, Blender generation and human film review remain incomplete. No daily production was started.

### Test inventory

The 51-test run covered test_media_acquisition, test_curated_production, test_local_production_integration, test_universal, test_audio_pipeline, test_prompt10_qc, test_prompt8_timeline, test_prompt3_director and test_prompt4_evidence.

The remaining suite was not executed in full. test_oauth_helper and test_stage5_publishing remain unverified because they concern authorization and publishing. test_prompt11_scheduler_and_qc and test_stage7_daily_pipeline remain unverified because their complete workflows can reach publishing-related paths. Other unrun modules include test_prompt2_v2, test_prompt9_integration, test_stage1_foundation, test_stage2_research, test_stage3_editorial and test_stage4_production. Their results are unknown.

The scene review reflects sampled visual frames only. It cannot establish natural pronunciation, mix quality or transition timing without full playback.
