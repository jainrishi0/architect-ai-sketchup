import unittest

from archcad.orchestrator import PlannedOperation, SerializedCommandQueue


class QueueTests(unittest.TestCase):
    def test_duplicate_operation_id_is_not_executed_twice(self):
        queue = SerializedCommandQueue[str]()
        operation = PlannedOperation("op-1", "autocad", "draw", dry_run=True)
        calls = []

        def execute(item):
            calls.append(item.operation_id)
            return "ok"

        self.assertEqual(queue.dispatch(operation, execute), "ok")
        self.assertEqual(queue.dispatch(operation, execute), "ok")
        self.assertEqual(calls, ["op-1"])


if __name__ == "__main__":
    unittest.main()
