from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from .store import store


@override_settings(ROOT_URLCONF="quora_api.urls")
class QuoraAPITests(TestCase):
    def setUp(self):
        self.client = APIClient()
        store.reset()

    def tearDown(self):
        store.reset()

    # ── Questions ──

    def test_create_question(self):
        resp = self.client.post(
            "/api/questions/",
            {"title": "What is Django?", "body": "Explain Django framework."},
            format="json",
        )
        self.assertEqual(resp.status_code, 201)
        data = resp.json()
        self.assertEqual(data["title"], "What is Django?")
        self.assertIn("id", data)
        self.assertIn("created_at", data)

    def test_create_question_validation(self):
        resp = self.client.post("/api/questions/", {}, format="json")
        self.assertEqual(resp.status_code, 400)

    def test_list_questions(self):
        self.client.post(
            "/api/questions/",
            {"title": "Q1", "body": "Body 1"},
            format="json",
        )
        self.client.post(
            "/api/questions/",
            {"title": "Q2", "body": "Body 2"},
            format="json",
        )
        resp = self.client.get("/api/questions/")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(len(resp.json()), 2)

    def test_get_question_detail(self):
        create_resp = self.client.post(
            "/api/questions/",
            {"title": "Q1", "body": "Body 1"},
            format="json",
        )
        qid = create_resp.json()["id"]
        resp = self.client.get(f"/api/questions/{qid}/")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()["question"]["title"], "Q1")
        self.assertIn("answers", resp.json())

    def test_get_question_not_found(self):
        resp = self.client.get("/api/questions/nonexistent/")
        self.assertEqual(resp.status_code, 404)

    # ── Answers ──

    def test_create_answer(self):
        q = self.client.post(
            "/api/questions/",
            {"title": "Q1", "body": "Body"},
            format="json",
        ).json()
        resp = self.client.post(
            f"/api/questions/{q['id']}/answers/",
            {"body": "This is my answer."},
            format="json",
        )
        self.assertEqual(resp.status_code, 201)
        data = resp.json()
        self.assertEqual(data["body"], "This is my answer.")
        self.assertEqual(data["upvotes"], 0)

    def test_create_answer_question_not_found(self):
        resp = self.client.post(
            "/api/questions/nonexistent/answers/",
            {"body": "Answer"},
            format="json",
        )
        self.assertEqual(resp.status_code, 404)

    def test_list_answers(self):
        q = self.client.post(
            "/api/questions/",
            {"title": "Q1", "body": "Body"},
            format="json",
        ).json()
        self.client.post(
            f"/api/questions/{q['id']}/answers/",
            {"body": "Answer 1"},
            format="json",
        )
        self.client.post(
            f"/api/questions/{q['id']}/answers/",
            {"body": "Answer 2"},
            format="json",
        )
        resp = self.client.get(f"/api/questions/{q['id']}/answers/")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(len(resp.json()), 2)

    # ── Upvotes ──

    def test_upvote_answer(self):
        q = self.client.post(
            "/api/questions/",
            {"title": "Q1", "body": "Body"},
            format="json",
        ).json()
        a = self.client.post(
            f"/api/questions/{q['id']}/answers/",
            {"body": "Answer"},
            format="json",
        ).json()

        resp = self.client.post(
            f"/api/questions/{q['id']}/answers/{a['id']}/upvote/"
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()["upvotes"], 1)

        self.client.post(
            f"/api/questions/{q['id']}/answers/{a['id']}/upvote/"
        )
        resp = self.client.post(
            f"/api/questions/{q['id']}/answers/{a['id']}/upvote/"
        )
        self.assertEqual(resp.json()["upvotes"], 3)

    def test_upvote_answer_not_found(self):
        q = self.client.post(
            "/api/questions/",
            {"title": "Q1", "body": "Body"},
            format="json",
        ).json()
        resp = self.client.post(
            f"/api/questions/{q['id']}/answers/nonexistent/upvote/"
        )
        self.assertEqual(resp.status_code, 404)

    # ── Question Upvotes ──

    def test_upvote_question(self):
        q = self.client.post(
            "/api/questions/",
            {"title": "Q1", "body": "Body"},
            format="json",
        ).json()
        self.assertEqual(q["upvotes"], 0)

        resp = self.client.post(f"/api/questions/{q['id']}/upvote/")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()["upvotes"], 1)

        self.client.post(f"/api/questions/{q['id']}/upvote/")
        resp = self.client.post(f"/api/questions/{q['id']}/upvote/")
        self.assertEqual(resp.json()["upvotes"], 3)

    def test_upvote_question_not_found(self):
        resp = self.client.post("/api/questions/nonexistent/upvote/")
        self.assertEqual(resp.status_code, 404)

    # ── Sorting ──

    def test_list_questions_sorted_by_upvotes(self):
        q1 = self.client.post(
            "/api/questions/",
            {"title": "Low votes", "body": "Body"},
            format="json",
        ).json()
        q2 = self.client.post(
            "/api/questions/",
            {"title": "High votes", "body": "Body"},
            format="json",
        ).json()

        self.client.post(f"/api/questions/{q2['id']}/upvote/")
        self.client.post(f"/api/questions/{q2['id']}/upvote/")
        self.client.post(f"/api/questions/{q1['id']}/upvote/")

        resp = self.client.get("/api/questions/?sort=upvotes")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(len(data), 2)
        self.assertEqual(data[0]["title"], "High votes")
        self.assertEqual(data[0]["upvotes"], 2)
        self.assertEqual(data[1]["title"], "Low votes")
        self.assertEqual(data[1]["upvotes"], 1)

    def test_list_questions_unsorted_default(self):
        self.client.post(
            "/api/questions/",
            {"title": "Q1", "body": "Body"},
            format="json",
        )
        self.client.post(
            "/api/questions/",
            {"title": "Q2", "body": "Body"},
            format="json",
        )
        resp = self.client.get("/api/questions/")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(len(resp.json()), 2)

    def test_list_answers_sorted_by_upvotes(self):
        q = self.client.post(
            "/api/questions/",
            {"title": "Q1", "body": "Body"},
            format="json",
        ).json()
        a1 = self.client.post(
            f"/api/questions/{q['id']}/answers/",
            {"body": "Low votes answer"},
            format="json",
        ).json()
        a2 = self.client.post(
            f"/api/questions/{q['id']}/answers/",
            {"body": "High votes answer"},
            format="json",
        ).json()

        self.client.post(f"/api/questions/{q['id']}/answers/{a2['id']}/upvote/")
        self.client.post(f"/api/questions/{q['id']}/answers/{a2['id']}/upvote/")
        self.client.post(f"/api/questions/{q['id']}/answers/{a1['id']}/upvote/")

        resp = self.client.get(f"/api/questions/{q['id']}/answers/?sort=upvotes")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(len(data), 2)
        self.assertEqual(data[0]["body"], "High votes answer")
        self.assertEqual(data[0]["upvotes"], 2)
        self.assertEqual(data[1]["body"], "Low votes answer")
        self.assertEqual(data[1]["upvotes"], 1)

    def test_question_detail_answers_sorted_by_upvotes(self):
        q = self.client.post(
            "/api/questions/",
            {"title": "Q1", "body": "Body"},
            format="json",
        ).json()
        a1 = self.client.post(
            f"/api/questions/{q['id']}/answers/",
            {"body": "Few votes"},
            format="json",
        ).json()
        a2 = self.client.post(
            f"/api/questions/{q['id']}/answers/",
            {"body": "Many votes"},
            format="json",
        ).json()

        for _ in range(5):
            self.client.post(f"/api/questions/{q['id']}/answers/{a2['id']}/upvote/")
        self.client.post(f"/api/questions/{q['id']}/answers/{a1['id']}/upvote/")

        resp = self.client.get(f"/api/questions/{q['id']}/?sort=upvotes")
        self.assertEqual(resp.status_code, 200)
        answers = resp.json()["answers"]
        self.assertEqual(answers[0]["body"], "Many votes")
        self.assertEqual(answers[0]["upvotes"], 5)
        self.assertEqual(answers[1]["body"], "Few votes")
        self.assertEqual(answers[1]["upvotes"], 1)
