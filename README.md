# PromiseCheck

PromiseCheck reads finished customer-support chats, finds actions the bot says it completed, and checks each one against the order records.

**The chats are simulated and the failures were planted.** No real customers, stores or orders are involved.

So far it replays the order changes, splits the tasks, plants failures, serves a page for labeling by hand, and checks a claim against the records with fixed rules. It has not been scored on real chat wording yet.

## Run it

It needs [uv](https://docs.astral.sh/uv/) and [tau2-bench](https://github.com/sierra-research/tau2-bench) next to this folder, at commit `9daa383b5fe51615248e320759c86a9e100ba5fa`.

```
uv run python -m promisecheck build    # rebuild the records and check the numbers
uv run python -m promisecheck plant    # plant the failures and count them
uv run python -m promisecheck label    # open the labeling page on this computer
uv run python -m promisecheck perfect fit    # test the checker's rules with made claims
uv run pytest
```

The reports are in `reports/`. Raw and generated data stay out of git.

## Source and license

The chats, orders and order tools come from tau2-bench, copyright (c) 2025 Sierra Research, MIT license. Its notice is in `licenses/tau2-bench-LICENSE`.
