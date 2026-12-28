# Liam Wraxall

I work in dealership operations and build tools to catch mistakes as information moves between people and software. I also write about a question behind these projects. When can we trust a tool enough to stop checking its work?

## Story Maker

[Read the project overview](story-maker/Story_Maker_Preview.md) · [View the battery replacement demo (PDF)](story-maker/Story_Maker_Dealership_Demo.pdf)

## All Father

Here are three small experiments from my personal automation project, All Father. Everything you need to read them is on this page.

## 1. Can a report add up and still leave records out?

A job search scanned 2,544 listings and excluded 2,180. That left 364 for review. The file delivered to the reviewer contained only 79.

I wanted to know where the other 285 went. Comparing each group narrowed the search.

| Group | Reported | Received | Difference |
| --- | ---: | ---: | ---: |
| United States | 256 | 25 | 231 |
| Other exceptional locations | 79 | 25 | 54 |
| Japan | 18 | 18 | 0 |
| Canada | 11 | 11 | 0 |
| **Total** | **364** | **79** | **285** |

Both groups with a shortfall stopped at 25. That suggests a limit worth investigating. The file alone cannot establish why those rows were absent.

The Python and SQLite checker compares group totals and can check each ID against an independent list. Imagine expecting A, B and C but receiving A, B and D. The count still looks right. Comparing the IDs reveals both the missing C and the unexpected D.

**Decision** · Label the file as a sample. Hold any ranking of the full set until the export can be reconciled.

## 2. What happens when an approved task changes?

Brokkr is a local prototype for searching Python source files. A user can preview a search, approve it and inspect the result. A small change to the search after approval raises a question about what the user actually agreed to.

The queue records the revision that received approval. Revising the task retires the earlier result and requires fresh approval. An interrupted job is marked as failed on restart so the user can decide whether to retry it.

## 3. Can a worker finish the wrong job?

A research step can return a company profile when the next step needs a specific vacancy. A successful return from the first step tells us little about whether the second step has what it needs.

The handoff prototype checks the type, identity, count and required fields of records. A compensation field marked unknown tells the reviewer that the value is unavailable. A missing field leaves open the possibility that the step was skipped.

These checks establish whether the record has the expected structure. A person still needs to evaluate the evidence behind it.

---

**Test scope** · The standalone examples passed 15 export checks, 8 local worker tests and 7 handoff tests. These results cover the prototypes only. The live system requires separate verification.

**Methods** · AI-assisted development and writing. The examples use aggregate counts and fictional identifiers. The working code and underlying personal records are kept separately.
