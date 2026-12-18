import unittest
from unittest.mock import patch, Mock

from app.services.question_service import (
    detect_question_intent,
    prepare_task_context
)

from app.services.context_service import (
    serialize_prompt_context,
    ContextLimitError
)

from app.services.batch_service import (
    create_workspace_batches,
    generate_batched_workspace_answer
)

from app.services.workspace_rag_service import (
    build_workspace_hybrid_context,
    generate_workspace_answer
)

from app.services.project_rag_service import (
    build_hybrid_context
)


def make_project(project_id, key):

    return {
        "project_id": project_id,
        "project": {
            "id": project_id,
            "name": key,
            "status": "active"
        },
        "issue_summary": {
            "total": 1,
            "completed": 0,
            "incomplete": 1,
            "unknown": 0
        },
        "issues": [
            {
                "issue_id": f"{project_id}-issue",
                "project_id": project_id,
                "key": f"{key}-1",
                "title": "Fix login",
                "completion_status": "incomplete",
                "priority": "critical",
                "is_overdue": True,
                "assignees": ["Rahul"],
                "description": "a" * 1200
            }
        ]
    }


def make_workspace():

    return {
        "workspace": {
            "id": "demo-workspace",
            "name": "Demo Workspace"
        },
        "total_accessible_projects": 2,
        "issue_summary": {
            "total": 2,
            "completed": 0,
            "incomplete": 2,
            "unknown": 0
        },
        "projects": [
            make_project("p1", "DEMO"),
            make_project("p2", "TEST")
        ],
        "relevant_documents": []
    }


class BackendTests(unittest.TestCase):

    def test_statistics_routing(self):

        result = detect_question_intent(
            "How many tasks are pending?"
        )

        self.assertEqual(result, "statistics")


    def test_task_routing(self):

        result = detect_question_intent(
            "Which tasks are overdue?"
        )

        self.assertEqual(result, "tasks")


    def test_hybrid_routing(self):

        result = detect_question_intent(
            "Why is DEMO-1 blocked?"
        )

        self.assertEqual(result, "hybrid")


    def test_workspace_task_filter(self):

        result = prepare_task_context(
            make_workspace(),
            "Which tasks are overdue?"
        )

        self.assertEqual(
            result["matched_issue_count"],
            2
        )


    @patch(
        "app.services.context_service.MAX_CONTEXT_CHARS",
        100
    )
    def test_large_context_rejected(self):

        with self.assertRaises(ContextLimitError):

            serialize_prompt_context({
                "text": "a" * 200
            })


    @patch(
        "app.services.context_service.MAX_CONTEXT_CHARS",
        2500
    )
    def test_workspace_batch_creation(self):

        batches = create_workspace_batches(
            make_workspace()
        )

        self.assertEqual(len(batches), 2)

        project_ids = [
            project["project_id"]
            for batch in batches
            for project in batch["projects"]
        ]

        self.assertEqual(
            project_ids,
            ["p1", "p2"]
        )


    @patch(
        "app.services.context_service.MAX_CONTEXT_CHARS",
        2500
    )
    def test_batch_answer_aggregation(self):

        model = Mock()

        model.invoke.side_effect = [
            Mock(content="DEMO-1 is overdue."),
            Mock(content="TEST-1 is overdue."),
            Mock(
                content="Both projects have overdue tasks."
            )
        ]

        answer = generate_batched_workspace_answer(
            "Summarize overdue tasks",
            make_workspace(),
            model
        )

        self.assertEqual(
            model.invoke.call_count,
            3
        )

        self.assertIn("Both projects", answer)


    @patch.dict(
        "os.environ",
        {"ENABLE_NAVIK_LLM": "true"}
    )
    @patch(
        "app.services.workspace_rag_service.build_hybrid_context"
    )
    @patch(
        "app.services.workspace_rag_service.build_workspace_context"
    )
    def test_workspace_skips_hybrid(
        self,
        mock_workspace,
        mock_hybrid
    ):

        mock_workspace.return_value = make_workspace()

        result = build_workspace_hybrid_context(
            "dummy-token",
            "demo-workspace",
            "Which tasks are overdue?"
        )

        mock_hybrid.assert_not_called()

        self.assertEqual(
            result["matched_issue_count"],
            2
        )


    @patch.dict(
        "os.environ",
        {"ENABLE_NAVIK_LLM": "true"}
    )
    @patch(
        "app.services.project_rag_service.get_authorized_project_documents"
    )
    @patch(
        "app.services.project_rag_service.validate_project_access"
    )
    def test_project_skips_documents(
        self,
        mock_access,
        mock_documents
    ):

        mock_access.return_value = {
            "workspace_id": "demo-workspace",
            "project_id": "p1",
            "workspace": {
                "id": "demo-workspace"
            },
            "project": {
                "id": "p1"
            }
        }

        result = build_hybrid_context(
            "dummy-token",
            "demo-workspace",
            "p1",
            "Which tasks are overdue?",
            existing_context=make_project(
                "p1",
                "DEMO"
            )
        )

        mock_documents.assert_not_called()

        self.assertEqual(
            result["matched_issue_count"],
            1
        )


    @patch.dict(
        "os.environ",
        {"ENABLE_NAVIK_LLM": "true"}
    )
    @patch(
        "app.services.project_rag_service.validate_project_access"
    )
    def test_project_access_denied(
        self,
        mock_access
    ):

        mock_access.side_effect = PermissionError(
            "Project access denied"
        )

        with self.assertRaises(PermissionError):

            build_hybrid_context(
                "dummy-token",
                "demo-workspace",
                "unauthorized-project",
                "Show project details"
            )


    @patch(
        "app.services.workspace_rag_service.get_chat_model"
    )
    @patch(
        "app.services.workspace_rag_service.build_workspace_hybrid_context"
    )
    def test_workspace_answer_pipeline(
        self,
        mock_context,
        mock_model
    ):

        mock_context.return_value = prepare_task_context(
            make_workspace(),
            "Which tasks are overdue?"
        )

        mock_model.return_value.invoke.return_value = Mock(
            content="DEMO-1 and TEST-1 are overdue."
        )

        result = generate_workspace_answer(
            "dummy-token",
            "demo-workspace",
            "Which tasks are overdue?"
        )

        self.assertIn(
            "DEMO-1",
            result["answer"]
        )

        self.assertEqual(
            result["sources"],
            []
        )


if __name__ == "__main__":
    unittest.main()