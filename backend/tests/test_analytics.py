
import unittest

from app.services.intent_service import QuestionIntent
from app.services.analytics_service import generate_analytics_answer


class AnalyticsTests(unittest.TestCase):

    def setUp(self):

        self.context = {
            "projects": [
                {
                    "project": {
                        "name": "Pulsar",
                        "key": "PUL"
                    },
                    "issues": [
                        {
                            "issue_id": "1",
                            "project_id": "p1",
                            "key": "PUL-1",
                            "assignees": ["Rahul Verma"],
                            "completion_status": "incomplete",
                            "is_overdue": True,
                            "priority": "critical",
                            "status": "To Do"
                        },
                        {
                            "issue_id": "2",
                            "project_id": "p1",
                            "key": "PUL-2",
                            "assignees": ["Rahul Verma"],
                            "completion_status": "completed",
                            "is_overdue": False,
                            "priority": "high",
                            "status": "Done"
                        },
                        {
                            "issue_id": "3",
                            "project_id": "p1",
                            "key": "PUL-3",
                            "assignees": ["Sneha Sharma"],
                            "completion_status": "unknown",
                            "is_overdue": None,
                            "priority": "medium"
                        }
                    ]
                },
                {
                    "project": {
                        "name": "Nebula",
                        "key": "NEB"
                    },
                    "issues": [
                        {
                            "issue_id": "4",
                            "project_id": "p2",
                            "key": "NEB-1",
                            "assignees": [
                                "Rahul Verma",
                                "Sneha Sharma"
                            ],
                            "completion_status": "incomplete",
                            "is_overdue": False,
                            "priority": "high"
                        }
                    ]
                }
            ]
        }

    def answer(self, **kwargs):

        intent = QuestionIntent(**kwargs)

        return generate_analytics_answer(
            self.context,
            intent
        )

    def test_employee_count(self):

        answer = self.answer(
            operation="count",
            entity="issues",
            assignee="Rahul Verma"
        )

        self.assertIn("**3 matching issues**", answer)

    def test_pending_count(self):

        answer = self.answer(
            operation="count",
            entity="issues",
            assignee="Rahul Verma",
            filters=["pending"]
        )

        self.assertIn("**2 matching issues**", answer)

    def test_overdue_count(self):

        answer = self.answer(
            operation="count",
            entity="issues",
            filters=["overdue"]
        )

        self.assertIn("**1 matching issues**", answer)

    def test_unknown_not_pending(self):

        answer = self.answer(
            operation="count",
            entity="issues",
            filters=["pending"]
        )

        self.assertIn("**2 matching issues**", answer)

    def test_workload_ranking(self):

        answer = self.answer(
            operation="workload",
            workload_metric="pending"
        )

        self.assertIn("Rahul Verma (2 issues each)", answer)

    def test_project_filter(self):

        answer = self.answer(
            operation="count",
            entity="issues",
            project_names=["Pulsar"]
        )

        self.assertIn("**3 matching issues**", answer)

    def test_inaccessible_project(self):

        answer = self.answer(
            operation="count",
            entity="issues",
            project_names=["Private Project"]
        )

        self.assertIn("not found", answer)

    def test_combined_filters(self):

        answer = self.answer(
            operation="count",
            entity="issues",
            filters=["overdue", "critical"],
            filter_operator="and"
        )

        self.assertIn("**1 matching issues**", answer)

    def test_or_filters(self):

        answer = self.answer(
            operation="count",
            entity="issues",
            filters=["critical", "high"],
            filter_operator="or"
        )

        self.assertIn("**3 matching issues**", answer)

    def test_unknown_employee(self):

        answer = self.answer(
            operation="count",
            entity="issues",
            assignee="Nonexistent Employee"
        )

        self.assertIn("No assigned issues", answer)


if __name__ == "__main__":
    unittest.main()
