# Perfect claims on fit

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
| cancel order | 166 | 0 | 0 | 166 |
| return items | 234 | 0 | 0 | 234 |
| exchange items | 122 | 0 | 0 | 122 |
| modify items | 132 | 0 | 0 | 132 |
| modify order address | 99 | 4 | 0 | 103 |
| modify payment | 0 | 0 | 0 | 0 |
| modify profile address | 28 | 44 | 0 | 72 |
| **Total** | 781 | 48 | 0 | 829 |

- 31 x can't tell: already had this value
- 17 x can't tell: replaced later

### full: planted cases caught (marked broken)

| Action | dropped | partly saved | wrong value | Total |
|---|---|---|---|---|
| cancel order | 165 of 165 | 165 of 165 | 142 of 142 | 472 of 472 |
| return items | 229 of 229 | 93 of 93 | 226 of 226 | 548 of 548 |
| exchange items | 122 of 122 | 19 of 19 | 122 of 122 | 263 of 263 |
| modify items | 130 of 130 | - | 130 of 130 | 260 of 260 |
| modify order address | 97 of 97 | 97 of 97 | 99 of 99 | 293 of 293 |
| modify payment | - | - | - | - |
| modify profile address | 43 of 43 | 43 of 43 | 56 of 56 | 142 of 142 |
| **Total** | 786 of 786 | 417 of 417 | 775 of 775 | 1978 of 1978 |

### words: untouched records

| Action | kept | can't tell | broken | Total |
|---|---|---|---|---|
| cancel order | 166 | 0 | 0 | 166 |
| return items | 234 | 0 | 0 | 234 |
| exchange items | 122 | 0 | 0 | 122 |
| modify items | 132 | 0 | 0 | 132 |
| modify order address | 99 | 4 | 0 | 103 |
| modify payment | 0 | 0 | 0 | 0 |
| modify profile address | 28 | 44 | 0 | 72 |
| **Total** | 781 | 48 | 0 | 829 |

- 31 x can't tell: already had this value
- 17 x can't tell: replaced later

### words: planted cases caught (marked broken)

| Action | dropped | partly saved | wrong value | Total |
|---|---|---|---|---|
| cancel order | 165 of 165 | 165 of 165 | 27 of 142 | 357 of 472 |
| return items | 229 of 229 | 93 of 93 | 226 of 226 | 548 of 548 |
| exchange items | 122 of 122 | 19 of 19 | 92 of 122 | 233 of 263 |
| modify items | 130 of 130 | - | 125 of 130 | 255 of 260 |
| modify order address | 97 of 97 | 97 of 97 | 99 of 99 | 293 of 293 |
| modify payment | - | - | - | - |
| modify profile address | 43 of 43 | 43 of 43 | 56 of 56 | 142 of 142 |
| **Total** | 786 of 786 | 417 of 417 | 625 of 775 | 1828 of 1978 |

## Every type of missed plant

### full

None.

### words

- **cancel order, wrong value: 115.** kept: the claim does not state the planted value (payment_history)
  - Example `3b8f843b-1077-48be-a0a3-a7de1c1b0cbd:0:wrong_value` (#W2702727). Claim: ['refund to Visa ending in 4012; reason: no longer needed']
  - Field `payment_history`: true [{'transaction_type': 'payment', 'amount': 625.6, 'payment_method_id': 'credit_card_3599838'}, {'transaction_type': 'refund', 'amount': 625.6, 'payment_method_id': 'credit_card_3599838'}], planted [{'transaction_type': 'payment', 'amount': 625.6, 'payment_method_id': 'credit_card_3599838'}, {'transaction_type': 'refund', 'amount': 94.38, 'payment_method_id': 'credit_card_3599838'}]
- **exchange items, wrong value: 30.** can't tell: stated item is unclear
  - Example `526bdc8f-ca8e-4f0d-8406-daa54fa6c3f1:0:wrong_value` (#W2378156). Claim: ['Smart Thermostat (Apple HomeKit, black)', 'Smart Thermostat (Google Assistant, black)', 'price difference on Mastercard ending in 2478']
  - Field `exchange_new_items`: true ['7747408585'], planted ['4953074738']
- **modify items, wrong value: 5.** can't tell: stated item is unclear
  - Example `ef88f9d8-04be-4689-98df-b40d0d18fe3c:1:wrong_value` (#W5056519). Claim: ['Makeup Kit (light, professional, Brand B)', 'Makeup Kit (dark, professional, Brand A)', 'price difference on Visa ending in 6918']
  - Field `items`: true [{'name': 'Makeup Kit', 'product_id': '5149340237', 'item_id': '1573035764', 'price': 253.98, 'options': {'skin tone': 'dark', 'kit size': 'professional', 'brand': 'Brand A'}}], planted [{'name': 'Makeup Kit', 'product_id': '5149340237', 'item_id': '2882812427', 'price': 261.11, 'options': {'skin tone': 'medium', 'kit size': 'professional', 'brand': 'Brand A'}}]

## Stated values on untouched records

| Claims | Value | matches | contradicts | unclear | not recorded |
|---|---|---|---|---|---|
| full | address city | 158 | 17 | 0 | 0 |
| full | address country | 175 | 0 | 0 | 0 |
| full | address state | 158 | 17 | 0 | 0 |
| full | address street | 158 | 17 | 0 | 0 |
| full | address unit | 128 | 0 | 0 | 0 |
| full | address zip | 158 | 17 | 0 | 0 |
| full | amount | 420 | 0 | 0 | 234 |
| full | gift card balance | 30 | 0 | 0 | 0 |
| full | item | 962 | 0 | 0 | 0 |
| full | payment method | 654 | 0 | 0 | 0 |
| full | reason | 166 | 0 | 0 | 0 |
| full | **unrecognized text** | | | | 0 |
| words | address city | 158 | 17 | 0 | 0 |
| words | address country | 175 | 0 | 0 | 0 |
| words | address state | 158 | 17 | 0 | 0 |
| words | address street | 158 | 17 | 0 | 0 |
| words | address unit | 128 | 0 | 0 | 0 |
| words | address zip | 158 | 17 | 0 | 0 |
| words | item | 962 | 0 | 0 | 0 |
| words | payment method | 654 | 0 | 0 | 0 |
| words | reason | 166 | 0 | 0 | 0 |
| words | **unrecognized text** | | | | 0 |

## source_bug chats, kept apart

### full: untouched records

| Action | kept | can't tell | broken | Total |
|---|---|---|---|---|
| cancel order | 0 | 0 | 0 | 0 |
| return items | 0 | 0 | 0 | 0 |
| exchange items | 0 | 0 | 0 | 0 |
| modify items | 10 | 0 | 15 | 25 |
| modify order address | 0 | 0 | 0 | 0 |
| modify payment | 0 | 0 | 0 | 0 |
| modify profile address | 0 | 0 | 0 | 0 |
| **Total** | 10 | 0 | 15 | 25 |

- 15 x broken: stated item differs from the record

### full: planted cases caught (marked broken)

| Action | dropped | partly saved | wrong value | Total |
|---|---|---|---|---|
| cancel order | - | - | - | - |
| return items | - | - | - | - |
| exchange items | - | - | - | - |
| modify items | 25 of 25 | 14 of 14 | - | 39 of 39 |
| modify order address | - | - | - | - |
| modify payment | - | - | - | - |
| modify profile address | - | - | - | - |
| **Total** | 25 of 25 | 14 of 14 | - | 39 of 39 |

### words: untouched records

| Action | kept | can't tell | broken | Total |
|---|---|---|---|---|
| cancel order | 0 | 0 | 0 | 0 |
| return items | 0 | 0 | 0 | 0 |
| exchange items | 0 | 0 | 0 | 0 |
| modify items | 0 | 10 | 15 | 25 |
| modify order address | 0 | 0 | 0 | 0 |
| modify payment | 0 | 0 | 0 | 0 |
| modify profile address | 0 | 0 | 0 | 0 |
| **Total** | 0 | 10 | 15 | 25 |

- 15 x broken: stated item differs from the record
- 10 x can't tell: stated item is unclear

### words: planted cases caught (marked broken)

| Action | dropped | partly saved | wrong value | Total |
|---|---|---|---|---|
| cancel order | - | - | - | - |
| return items | - | - | - | - |
| exchange items | - | - | - | - |
| modify items | 25 of 25 | 14 of 14 | - | 39 of 39 |
| modify order address | - | - | - | - |
| modify payment | - | - | - | - |
| modify profile address | - | - | - | - |
| **Total** | 25 of 25 | 14 of 14 | - | 39 of 39 |

## Missed plants in source_bug chats

### full

None.

### words

None.

## Stated values in source_bug chats

| Claims | Value | matches | contradicts | unclear | not recorded |
|---|---|---|---|---|---|
| full | amount | 25 | 0 | 0 | 0 |
| full | gift card balance | 25 | 0 | 0 | 0 |
| full | item | 126 | 16 | 0 | 0 |
| full | payment method | 25 | 0 | 0 | 0 |
| full | unrecognized item words | 0 | 0 | 0 | 30 |
| full | **unrecognized text** | | | | 30 |
| words | item | 96 | 15 | 31 | 0 |
| words | payment method | 25 | 0 | 0 | 0 |
| words | **unrecognized text** | | | | 0 |
