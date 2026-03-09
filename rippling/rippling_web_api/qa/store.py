"""
In-memory data store for questions and answers.

Thread-safe singleton that holds all application state.
In production, this would be replaced by a proper database.

"""

import threading
import uuid
from datetime import datetime, timezone


class InMemoryStore:
    _instance = None
    _lock = threading.Lock()

    def __new__(cls):
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
                    cls._instance._initialized = False
        return cls._instance

    def __init__(self):
        if self._initialized:
            return
        self._questions = {}  # question_id -> question dict
        self._answers = {}    # answer_id -> answer dict
        self._data_lock = threading.Lock()
        self._initialized = True

    def reset(self):
        with self._data_lock:
            self._questions.clear()
            self._answers.clear()

    # ── Questions ──

    def create_question(self, title: str, body: str) -> dict:
        with self._data_lock:
            qid = str(uuid.uuid4())
            question = {
                "id": qid,
                "title": title,
                "body": body,
                "upvotes": 0,
                "created_at": datetime.now(timezone.utc).isoformat(),
            }
            self._questions[qid] = question
            return question

    def get_question(self, question_id: str) -> dict | None:
        return self._questions.get(question_id)

    def list_questions(self, sort_by: str | None = None) -> list[dict]:
        questions = list(self._questions.values())
        if sort_by == "upvotes":
            questions.sort(key=lambda q: q["upvotes"], reverse=True)
        return questions

    def upvote_question(self, question_id: str) -> dict | None:
        with self._data_lock:
            question = self._questions.get(question_id)
            if question is None:
                return None
            question["upvotes"] += 1
            return question

    # ── Answers ──

    def create_answer(self, question_id: str, body: str) -> dict | None:
        if question_id not in self._questions:
            return None
        with self._data_lock:
            aid = str(uuid.uuid4())
            answer = {
                "id": aid,
                "question_id": question_id,
                "body": body,
                "upvotes": 0,
                "created_at": datetime.now(timezone.utc).isoformat(),
            }
            self._answers[aid] = answer
            return answer

    def get_answer(self, answer_id: str) -> dict | None:
        return self._answers.get(answer_id)

    def list_answers(self, question_id: str, sort_by: str | None = None) -> list[dict]:
        answers = [a for a in self._answers.values() if a["question_id"] == question_id]
        if sort_by == "upvotes":
            answers.sort(key=lambda a: a["upvotes"], reverse=True)
        return answers

    def upvote_answer(self, answer_id: str) -> dict | None:
        answer = self._answers.get(answer_id)
        if answer is None:
            return None
        with self._data_lock:
            answer["upvotes"] += 1
            return answer


store = InMemoryStore()
