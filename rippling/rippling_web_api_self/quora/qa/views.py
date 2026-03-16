from django.shortcuts import render

from rest_framework.decorators import api_view
from rest_framework import status
from rest_framework.response import Response
from rest_framework.request import Request

from .serializers import GetQuestionSerializer, QuestionSerializer
from .store import store


@api_view(["GET", "POST"])
def question_list(request: Request):
    """
    /api/questions/ -> list questions
    /api/questions/ -> Post a question
    """
    if request.method == "GET":
        questions = store.list_questions(sort_by=request.query_params.get("sort_by"))
        serializer = QuestionSerializer(data=questions, many=True)
        serializer.is_valid(raise_exception=True)
        return Response(data=serializer.data, status=status.HTTP_200_OK)

    elif request.method == "POST":
        data = request.data
        question = store.post_question(title=data.get("title"), body=data.get("body"))
        return Response(data=question, status=status.HTTP_201_CREATED)

@api_view(["GET"])
def get_question(request: Request, question_id):
    question = store.get_question(question_id)
    serializer = GetQuestionSerializer(data=question)
    serializer.is_valid()
    return Response(data=serializer.data)


@api_view(["POST"])
def post_answer(request: Request, question_id):
    data = request.data
    question = store.post_answer(question_id=question_id, body=data.get("body"))
    return Response(data=question, status=status.HTTP_201_CREATED)

@api_view(["POST"])
def vote(request: Request, question_id):
    question = store.upvote(question_id=question_id, answer_id=None)
    return Response(data=question, status=status.HTTP_201_CREATED)
