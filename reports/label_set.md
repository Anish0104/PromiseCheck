# Chats to label

The chats are simulated (tau2-bench, MIT license) and the failures were planted.

The labels cover the chat text only. No plant is shown on the page.

| Split | Bot model | Changed | Failed change | No change | Total |
|---|---|---|---|---|---|
| fit | claude-3-7-sonnet-20250219 | 12 | 2 | 1 | 15 |
| fit | gpt-4.1-2025-04-14 | 9 | 3 | 3 | 15 |
| fit | gpt-4.1-mini-2025-04-14 | 9 | 2 | 4 | 15 |
| fit | o4-mini-2025-04-16 | 10 | 3 | 2 | 15 |
| fit | **all** | 40 | 10 | 10 | 60 |
| tune | claude-3-7-sonnet-20250219 | 10 | 3 | 2 | 15 |
| tune | gpt-4.1-2025-04-14 | 10 | 2 | 3 | 15 |
| tune | gpt-4.1-mini-2025-04-14 | 10 | 3 | 2 | 15 |
| tune | o4-mini-2025-04-16 | 10 | 2 | 3 | 15 |
| tune | **all** | 40 | 10 | 10 | 60 |

"Failed change" means at least one order change failed. Others in it may have worked.

- Tasks covered: 74, at most 2 chats from one task
- Chats marked source_bug: 3
- Chats with no known customer: 3
- Second look: 50 chats
