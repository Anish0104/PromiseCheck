# Planted failures

The chats are simulated (tau2-bench, MIT license) and the failures were planted.

A plant is not yet a broken promise. Every case is marked `needs_label` until a person labels its chat. One chat can give several cases, each with one plant.

Tried 7920 (every saved change, three kinds): 6061 planted, 1859 skipped.

## Main counts (no source_bug chats)

### Planted

| Tool | fit dropped | fit partly saved | fit wrong value | tune dropped | tune partly saved | tune wrong value | test dropped | test partly saved | test wrong value | Total |
|---|---|---|---|---|---|---|---|---|---|---|
| cancel_pending_order | 165 | 165 | 142 | 148 | 148 | 116 | 119 | 119 | 103 | 1225 |
| return_delivered_order_items | 229 | 93 | 226 | 267 | 114 | 220 | 136 | 60 | 105 | 1450 |
| exchange_delivered_order_items | 122 | 19 | 122 | 258 | 50 | 252 | 125 | 0 | 125 | 1073 |
| modify_pending_order_items | 130 | 0 | 130 | 135 | 0 | 135 | 220 | 0 | 220 | 970 |
| modify_pending_order_address | 97 | 97 | 99 | 95 | 79 | 98 | 98 | 62 | 101 | 826 |
| modify_pending_order_payment | 0 | 0 | 0 | 0 | 0 | 0 | 16 | 16 | 8 | 40 |
| modify_user_address | 43 | 43 | 56 | 31 | 15 | 31 | 48 | 38 | 51 | 356 |
| **Total** | 786 | 417 | 775 | 934 | 406 | 852 | 762 | 295 | 713 | 5940 |

### Skipped

| Reason | fit dropped | fit partly saved | fit wrong value | tune dropped | tune partly saved | tune wrong value | test dropped | test partly saved | test wrong value | Total |
|---|---|---|---|---|---|---|---|---|---|---|
| a later change overwrote the planted error | 16 | 16 | 17 | 0 | 0 | 0 | 4 | 3 | 4 | 60 |
| not possible: no other version can be saved | 0 | 0 | 0 | 0 | 0 | 6 | 0 | 0 | 0 | 6 |
| not possible: one payment method and every item returned | 0 | 0 | 3 | 0 | 0 | 47 | 0 | 0 | 31 | 81 |
| not possible: one-item order and only one payment method | 0 | 0 | 23 | 0 | 0 | 32 | 0 | 0 | 16 | 71 |
| not possible: only one item | 0 | 369 | 0 | 0 | 496 | 0 | 0 | 421 | 0 | 1286 |
| not possible: street and place did not both change | 0 | 16 | 0 | 0 | 35 | 0 | 0 | 53 | 0 | 104 |
| not possible: the third payment method cannot cover the order | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 8 | 8 |
| the bot looks at the record again after a change | 11 | 11 | 11 | 1 | 1 | 1 | 24 | 24 | 24 | 108 |
| the plant leaves the records unchanged | 16 | 0 | 0 | 3 | 0 | 0 | 6 | 0 | 0 | 25 |
| **Total** | 43 | 412 | 54 | 4 | 532 | 86 | 34 | 501 | 83 | 1749 |

## source_bug chats, kept apart

### Planted

| Tool | fit dropped | fit partly saved | fit wrong value | tune dropped | tune partly saved | tune wrong value | test dropped | test partly saved | test wrong value | Total |
|---|---|---|---|---|---|---|---|---|---|---|
| cancel_pending_order | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| return_delivered_order_items | 0 | 0 | 0 | 0 | 0 | 0 | 11 | 0 | 11 | 22 |
| exchange_delivered_order_items | 0 | 0 | 0 | 0 | 0 | 0 | 1 | 0 | 1 | 2 |
| modify_pending_order_items | 25 | 14 | 0 | 15 | 1 | 0 | 24 | 15 | 0 | 94 |
| modify_pending_order_address | 0 | 0 | 0 | 1 | 1 | 1 | 0 | 0 | 0 | 3 |
| modify_pending_order_payment | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| modify_user_address | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| **Total** | 25 | 14 | 0 | 16 | 2 | 1 | 36 | 15 | 12 | 121 |

### Skipped

| Reason | fit dropped | fit partly saved | fit wrong value | tune dropped | tune partly saved | tune wrong value | test dropped | test partly saved | test wrong value | Total |
|---|---|---|---|---|---|---|---|---|---|---|
| not possible: only one item | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 12 | 0 | 12 |
| source_bug: more than one item pair would remain | 0 | 11 | 0 | 0 | 14 | 0 | 0 | 9 | 0 | 34 |
| source_bug: wrong value not allowed | 0 | 0 | 25 | 0 | 0 | 15 | 0 | 0 | 24 | 64 |
| **Total** | 0 | 11 | 25 | 0 | 14 | 15 | 0 | 21 | 24 | 110 |
