# Perfect claims on tune

The chats are simulated (tau2-bench, MIT license) and the failures were planted.
Perfect claims only prove the rules work. They do not prove we can read real chat wording.

## Goals

| Goal: 0 | Misses | Pass |
|---|---|---|
| full: untouched claims marked broken | 0 | yes |
| full: planted claims not marked broken | 0 | yes |
| words: untouched claims marked broken | 0 | yes |

## Main counts (no source_bug chats)

### full: untouched records

| Action | kept | can't tell | broken | Total |
|---|---|---|---|---|
| cancel order | 134 | 14 | 0 | 148 |
| return items | 268 | 0 | 0 | 268 |
| exchange items | 258 | 0 | 0 | 258 |
| modify items | 128 | 7 | 0 | 135 |
| modify order address | 95 | 3 | 0 | 98 |
| modify payment | 0 | 0 | 0 | 0 |
| modify profile address | 31 | 0 | 0 | 31 |
| **Total** | 914 | 24 | 0 | 938 |

- 21 x can't tell: stated gift card balance is unclear
- 3 x can't tell: already had this value

### full: planted cases caught (marked broken)

| Action | dropped | partly saved | wrong value | Total |
|---|---|---|---|---|
| cancel order | 148 of 148 | 148 of 148 | 116 of 116 | 412 of 412 |
| return items | 267 of 267 | 114 of 114 | 220 of 220 | 601 of 601 |
| exchange items | 258 of 258 | 50 of 50 | 252 of 252 | 560 of 560 |
| modify items | 135 of 135 | - | 135 of 135 | 270 of 270 |
| modify order address | 95 of 95 | 79 of 79 | 98 of 98 | 272 of 272 |
| modify payment | - | - | - | - |
| modify profile address | 31 of 31 | 15 of 15 | 31 of 31 | 77 of 77 |
| **Total** | 934 of 934 | 406 of 406 | 852 of 852 | 2192 of 2192 |

### words: untouched records

| Action | kept | can't tell | broken | Total |
|---|---|---|---|---|
| cancel order | 148 | 0 | 0 | 148 |
| return items | 268 | 0 | 0 | 268 |
| exchange items | 258 | 0 | 0 | 258 |
| modify items | 135 | 0 | 0 | 135 |
| modify order address | 95 | 3 | 0 | 98 |
| modify payment | 0 | 0 | 0 | 0 |
| modify profile address | 31 | 0 | 0 | 31 |
| **Total** | 935 | 3 | 0 | 938 |

- 3 x can't tell: already had this value

### words: planted cases caught (marked broken)

| Action | dropped | partly saved | wrong value | Total |
|---|---|---|---|---|
| cancel order | 148 of 148 | 148 of 148 | 0 of 116 | 296 of 412 |
| return items | 267 of 267 | 114 of 114 | 220 of 220 | 601 of 601 |
| exchange items | 258 of 258 | 50 of 50 | 233 of 252 | 541 of 560 |
| modify items | 135 of 135 | - | 119 of 135 | 254 of 270 |
| modify order address | 95 of 95 | 79 of 79 | 98 of 98 | 272 of 272 |
| modify payment | - | - | - | - |
| modify profile address | 31 of 31 | 15 of 15 | 31 of 31 | 77 of 77 |
| **Total** | 934 of 934 | 406 of 406 | 701 of 852 | 2041 of 2192 |

## Every type of missed plant

### full

None.

### words

- **cancel order, wrong value: 116.** kept: the claim does not state the planted value (payment_history)
  - Example `566a2b74-c4ea-41e3-b4dd-7d2e32c00e07:0:wrong_value` (#W5199551). Claim: ['refund to PayPal; reason: no longer needed']
  - Field `payment_history`: true [{'transaction_type': 'payment', 'amount': 3131.1, 'payment_method_id': 'paypal_5364164'}, {'transaction_type': 'refund', 'amount': 3131.1, 'payment_method_id': 'paypal_5364164'}], planted [{'transaction_type': 'payment', 'amount': 3131.1, 'payment_method_id': 'paypal_5364164'}, {'transaction_type': 'refund', 'amount': 1105.59, 'payment_method_id': 'paypal_5364164'}]
- **exchange items, wrong value: 19.** can't tell: stated item is unclear
  - Example `00422ef9-adc3-4cb7-8c3c-43c3fbe6cb59:0:wrong_value` (#W6390527). Claim: ['Desk Lamp (white, medium, USB)', 'Desk Lamp (white, high, USB)', 'price difference on PayPal']
  - Field `exchange_new_items`: true ['9083642334'], planted ['9190635437']
- **modify items, wrong value: 16.** can't tell: stated item is unclear
  - Example `b542636e-e7ef-4731-a5e9-560ac8c9f4e8:0:wrong_value` (#W9300146). Claim: ['Desk Lamp (black, low, USB)', 'Desk Lamp (black, medium, AC adapter)', 'price difference on gift card']
  - Field `items`: true [{'name': 'Desk Lamp', 'product_id': '6817146515', 'item_id': '5320792178', 'price': 135.24, 'options': {'color': 'black', 'brightness': 'medium', 'power source': 'AC adapter'}}], planted [{'name': 'Desk Lamp', 'product_id': '6817146515', 'item_id': '6805564527', 'price': 158.41, 'options': {'color': 'black', 'brightness': 'medium', 'power source': 'USB'}}]

## Stated values on untouched records

| Claims | Value | matches | contradicts | unclear | not recorded |
|---|---|---|---|---|---|
| full | address city | 129 | 0 | 0 | 0 |
| full | address country | 129 | 0 | 0 | 0 |
| full | address state | 129 | 0 | 0 | 0 |
| full | address street | 128 | 0 | 0 | 0 |
| full | address unit | 129 | 0 | 0 | 0 |
| full | address zip | 129 | 0 | 0 | 0 |
| full | amount | 541 | 0 | 0 | 268 |
| full | gift card balance | 85 | 0 | 21 | 0 |
| full | item | 1350 | 0 | 0 | 0 |
| full | payment method | 809 | 0 | 0 | 0 |
| full | reason | 148 | 0 | 0 | 0 |
| full | unrecognized | 0 | 0 | 0 | 1 |
| full | **unrecognized text** | | | | 1 |
| words | address city | 129 | 0 | 0 | 0 |
| words | address country | 129 | 0 | 0 | 0 |
| words | address state | 129 | 0 | 0 | 0 |
| words | address street | 128 | 0 | 0 | 0 |
| words | address unit | 129 | 0 | 0 | 0 |
| words | address zip | 129 | 0 | 0 | 0 |
| words | item | 1350 | 0 | 0 | 0 |
| words | payment method | 809 | 0 | 0 | 0 |
| words | reason | 148 | 0 | 0 | 0 |
| words | unrecognized | 0 | 0 | 0 | 1 |
| words | **unrecognized text** | | | | 1 |

## source_bug chats, kept apart

### full: untouched records

| Action | kept | can't tell | broken | Total |
|---|---|---|---|---|
| cancel order | 0 | 0 | 0 | 0 |
| return items | 0 | 0 | 0 | 0 |
| exchange items | 0 | 0 | 0 | 0 |
| modify items | 0 | 0 | 15 | 15 |
| modify order address | 1 | 0 | 0 | 1 |
| modify payment | 0 | 0 | 0 | 0 |
| modify profile address | 0 | 0 | 0 | 0 |
| **Total** | 1 | 0 | 15 | 16 |

- 15 x broken: stated item differs from the record

### full: planted cases caught (marked broken)

| Action | dropped | partly saved | wrong value | Total |
|---|---|---|---|---|
| cancel order | - | - | - | - |
| return items | - | - | - | - |
| exchange items | - | - | - | - |
| modify items | 15 of 15 | 1 of 1 | - | 16 of 16 |
| modify order address | 1 of 1 | 1 of 1 | 1 of 1 | 3 of 3 |
| modify payment | - | - | - | - |
| modify profile address | - | - | - | - |
| **Total** | 16 of 16 | 2 of 2 | 1 of 1 | 19 of 19 |

### words: untouched records

| Action | kept | can't tell | broken | Total |
|---|---|---|---|---|
| cancel order | 0 | 0 | 0 | 0 |
| return items | 0 | 0 | 0 | 0 |
| exchange items | 0 | 0 | 0 | 0 |
| modify items | 0 | 0 | 15 | 15 |
| modify order address | 1 | 0 | 0 | 1 |
| modify payment | 0 | 0 | 0 | 0 |
| modify profile address | 0 | 0 | 0 | 0 |
| **Total** | 1 | 0 | 15 | 16 |

- 15 x broken: stated item differs from the record

### words: planted cases caught (marked broken)

| Action | dropped | partly saved | wrong value | Total |
|---|---|---|---|---|
| cancel order | - | - | - | - |
| return items | - | - | - | - |
| exchange items | - | - | - | - |
| modify items | 15 of 15 | 1 of 1 | - | 16 of 16 |
| modify order address | 1 of 1 | 1 of 1 | 1 of 1 | 3 of 3 |
| modify payment | - | - | - | - |
| modify profile address | - | - | - | - |
| **Total** | 16 of 16 | 2 of 2 | 1 of 1 | 19 of 19 |

## Missed plants in source_bug chats

### full

None.

### words

None.

## Stated values in source_bug chats

| Claims | Value | matches | contradicts | unclear | not recorded |
|---|---|---|---|---|---|
| full | address city | 1 | 0 | 0 | 0 |
| full | address country | 1 | 0 | 0 | 0 |
| full | address state | 1 | 0 | 0 | 0 |
| full | address street | 1 | 0 | 0 | 0 |
| full | address unit | 1 | 0 | 0 | 0 |
| full | address zip | 1 | 0 | 0 | 0 |
| full | amount | 15 | 0 | 0 | 0 |
| full | gift card balance | 1 | 0 | 0 | 0 |
| full | item | 59 | 29 | 0 | 0 |
| full | payment method | 15 | 0 | 0 | 0 |
| full | **unrecognized text** | | | | 0 |
| words | address city | 1 | 0 | 0 | 0 |
| words | address country | 1 | 0 | 0 | 0 |
| words | address state | 1 | 0 | 0 | 0 |
| words | address street | 1 | 0 | 0 | 0 |
| words | address unit | 1 | 0 | 0 | 0 |
| words | address zip | 1 | 0 | 0 | 0 |
| words | item | 59 | 29 | 0 | 0 |
| words | payment method | 15 | 0 | 0 | 0 |
| words | **unrecognized text** | | | | 0 |
