import threading
from pydantic import BaseModel, Field
from typing import ClassVar
from itertools import count


class Question(BaseModel):
    _counter: ClassVar[count] = count(0)
    id: int = Field(default_factory=lambda : next(Question._counter))
    title: str
    body: str
    votes: int = 0

    def to_dict(self):
        return self.model_dump(mode='json')


class Answer(BaseModel):
    _counter: ClassVar[count] = count(0)
    id: int = Field(default_factory=lambda : next(Answer._counter))
    question: Question
    body: str
    votes: int = 0

    def to_dict(self):
        return self.model_dump(mode='json')


class InMemoryStore:
    _instance = None
    _lock = threading.Lock()
    _initialized = False

    def __new__(cls, *args, **kwargs):
        if not cls._instance:
            with cls._lock:
                if not cls._instance:
                    cls._instance = super().__new__(cls, *args, **kwargs)

        return cls._instance

    def __init__(self):
        if self._initialized:
            return

        self._initialized = True
        self.questions = {}
        self.answers = {}

    def post_question(self, title, body):
        question_obj = Question(title=title, body=body)
        self.questions[question_obj.id] = question_obj
        return question_obj.to_dict()

    def list_questions(self, sort_by=None):
        questions: list = list(self.questions.values())
        if sort_by == "upvotes":
            questions.sort(key=lambda x: x.votes, reverse=True)
        return [question.to_dict() for question in questions]

    def post_answer(self, question_id, body):
        question_obj = self.questions[question_id]
        answer_obj = Answer(question=question_obj, body=body)
        self.answers[answer_obj.id] = answer_obj
        return answer_obj.to_dict()

    def get_question(self, question_id):
        question_obj = self.questions[question_id]
        answers = [answer.to_dict() for answer in self.answers.values() if answer.question == question_obj]
        return {
            "question": question_obj.to_dict(),
            "answers": answers
        }

    def upvote(self, question_id=None, answer_id=None):
        if question_id and question_id in self.questions:
            question_obj = self.questions[question_id]
            question_obj.votes += 1
        elif answer_id and answer_id in self.answers:
            answer_obj = self.answers[answer_id]
            answer_obj.votes += 1


store = InMemoryStore()
