from rest_framework import status
from rest_framework.decorators import api_view
from rest_framework.response import Response

from .serializers import (
    AnswerCreateSerializer,
    AnswerSerializer,
    QuestionCreateSerializer,
    QuestionSerializer,
)
from .store import store


@api_view(["GET", "POST"])
def question_list(request):
    """
    GET  /api/questions/              → list all questions
    GET  /api/questions/?sort=upvotes → list sorted by upvotes (descending)
    POST /api/questions/              → create a new question
    """
    if request.method == "GET":
        sort_by = request.query_params.get("sort")
        questions = store.list_questions(sort_by=sort_by)
        serializer = QuestionSerializer(questions, many=True)
        return Response(serializer.data)

    serializer = QuestionCreateSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    question = store.create_question(
        title=serializer.validated_data["title"],
        body=serializer.validated_data["body"],
    )
    return Response(
        QuestionSerializer(question).data,
        status=status.HTTP_201_CREATED,
    )


@api_view(["GET"])
def question_detail(request, question_id):
    """
    GET /api/questions/<question_id>/  → get a single question with its answers
    """
    question = store.get_question(question_id)
    if question is None:
        return Response(
            {"error": "Question not found"},
            status=status.HTTP_404_NOT_FOUND,
        )
    sort_by = request.query_params.get("sort")
    answers = store.list_answers(question_id, sort_by=sort_by)
    return Response({
        "question": QuestionSerializer(question).data,
        "answers": AnswerSerializer(answers, many=True).data,
    })


@api_view(["GET", "POST"])
def answer_list(request, question_id):
    """
    GET  /api/questions/<question_id>/answers/  → list answers for a question
    POST /api/questions/<question_id>/answers/  → post an answer to a question
    """
    question = store.get_question(question_id)
    if question is None:
        return Response(
            {"error": "Question not found"},
            status=status.HTTP_404_NOT_FOUND,
        )

    if request.method == "GET":
        sort_by = request.query_params.get("sort")
        answers = store.list_answers(question_id, sort_by=sort_by)
        serializer = AnswerSerializer(answers, many=True)
        return Response(serializer.data)

    serializer = AnswerCreateSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    answer = store.create_answer(
        question_id=question_id,
        body=serializer.validated_data["body"],
    )
    return Response(
        AnswerSerializer(answer).data,
        status=status.HTTP_201_CREATED,
    )


@api_view(["POST"])
def question_upvote(request, question_id):
    """
    POST /api/questions/<question_id>/upvote/  → upvote a question
    """
    question = store.upvote_question(question_id)
    if question is None:
        return Response(
            {"error": "Question not found"},
            status=status.HTTP_404_NOT_FOUND,
        )
    return Response(QuestionSerializer(question).data)


@api_view(["POST"])
def answer_upvote(request, question_id, answer_id):
    """
    POST /api/questions/<question_id>/answers/<answer_id>/upvote/  → upvote an answer
    """
    question = store.get_question(question_id)
    if question is None:
        return Response(
            {"error": "Question not found"},
            status=status.HTTP_404_NOT_FOUND,
        )

    answer = store.upvote_answer(answer_id)
    if answer is None:
        return Response(
            {"error": "Answer not found"},
            status=status.HTTP_404_NOT_FOUND,
        )
    if answer["question_id"] != question_id:
        return Response(
            {"error": "Answer does not belong to this question"},
            status=status.HTTP_400_BAD_REQUEST,
        )

    return Response(AnswerSerializer(answer).data)
