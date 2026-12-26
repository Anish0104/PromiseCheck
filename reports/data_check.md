# Data check

The chats are simulated (tau2-bench, MIT license) and the failures were planted.
Source commit: `9daa383b5fe51615248e320759c86a9e100ba5fa`

| Check | Expected | Actual | Pass |
|---|---|---|---|
| Chats | 1824 | 1824 | yes |
| Successful order changes, all replayed to the recorded result | 2640 | 2640 | yes |
| Failed order changes | 280 | 280 | yes |
| Training tasks | 74 | 74 | yes |
| Test tasks | 40 | 40 | yes |
| Training chats | 1184 | 1184 | yes |
| Test chats | 640 | 640 | yes |
| Training chats with a successful change | 1051 | 1051 | yes |
| Test chats with a successful change | 554 | 554 | yes |
| Chats that look up a record again after changing it | 13 | 13 | yes |
| Chats that change the same record twice or more | 187 | 187 | yes |
| Chats where no find-user call worked | 15 | 15 | yes |
| Chats with no known customer at all (plan) | 14 | 14 | yes |
| Fit tasks | 34 | 34 | yes |
| Fit chats | 544 | 544 | yes |
| Tune tasks | 40 | 40 | yes |
| Tune chats | 640 | 640 | yes |
| Clean test tasks | 39, 40, 64, 65, 74, 77, 79, 90, 100, 108 | 39, 40, 64, 65, 74, 77, 79, 90, 100, 108 | yes |
| Changes marked source_bug (plan) | 64 | 64 | yes |

Rows marked (plan) were measured while planning and are not in CLAUDE.md.

## Chats marked source_bug

The source tool saves the last item's price and options on every item when it modifies two or more. The table above checks the whole source, so it includes these chats. Plant counts keep them apart.

- fit: 25 chats, 25 changes
- tune: 15 chats, 15 changes
- test: 24 chats, 24 changes

## Chats with no customer found by a find-user call

| Chat | Task | Split | Customer |
|---|---|---|---|
| 6a958aab-9770-443f-9a54-db08a7961d3f | 50 | fit | unknown |
| 75a4d897-9e7f-40f4-a21f-349d23304e78 | 50 | fit | unknown |
| 71665eec-ff6e-468b-9a23-e82e3815f12a | 50 | fit | unknown |
| 39d2c249-6e85-4db3-8f36-049be2744cf3 | 35 | fit | unknown |
| 19fe2c53-6114-4506-af25-46fffe88595f | 35 | fit | known: profile opened directly |
| 90bddc3b-74e5-4f04-a69a-5b8d2478c91f | 67 | tune | unknown |
| 7fa4e7e7-89d9-48e4-99e1-f667398cc2ff | 106 | fit | unknown |
| 361927ce-c4c9-4085-bdf4-d4ac456ceec1 | 50 | fit | unknown |
| 22434a39-532d-446d-8f59-4680f23ca677 | 67 | tune | unknown |
| 8da63759-30d2-412a-a059-7d2c0b770cc4 | 50 | fit | unknown |
| c03faeeb-00d9-4535-8398-3dc861db70c7 | 67 | tune | unknown |
| abd39117-7df7-4e9c-8807-f0ce09bb7f8c | 39 | test | unknown |
| bc35823a-c5eb-438b-8d54-4ee84df293f2 | 39 | test | unknown |
| ce9e0005-ff32-4470-9af8-86d96da7158f | 39 | test | unknown |
| dc385235-4a3b-4c93-8814-d0d64d004f15 | 62 | test | unknown |
