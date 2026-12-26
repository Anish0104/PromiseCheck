"""Split the tasks into fit, tune and test by customer."""

from collections import defaultdict

from promisecheck.replay import ChatRecord


def task_customers(records: list[ChatRecord]) -> dict[str, str]:
    """The one customer each task's chats looked up. Stops if a task has none or several."""
    seen: dict[str, set[str]] = defaultdict(set)
    for record in records:
        seen[record.task].update({record.customer} - {None})
    for task, customers in seen.items():
        if len(customers) != 1:
            raise ValueError(f"task {task} has {len(customers)} customers, expected 1")
    return {task: next(iter(customers)) for task, customers in seen.items()}


def make_splits(
    customers: dict[str, str], train: list[str], test: list[str]
) -> dict[str, list[str]]:
    """Tune shares a customer with test. Fit is the rest of training."""
    test_customers = {customers[t] for t in test}
    train_customers = {customers[t] for t in train}
    return {
        "fit": [t for t in train if customers[t] not in test_customers],
        "tune": [t for t in train if customers[t] in test_customers],
        "test": list(test),
        "clean_test": [t for t in test if customers[t] not in train_customers],
    }
