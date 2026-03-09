from django.urls import path

from . import views

urlpatterns = [
    path("questions/", views.question_list, name="question-list"),
    path("questions/<str:question_id>/", views.question_detail, name="question-detail"),
    path("questions/<str:question_id>/upvote/", views.question_upvote, name="question-upvote"),
    path("questions/<str:question_id>/answers/", views.answer_list, name="answer-list"),
    path(
        "questions/<str:question_id>/answers/<str:answer_id>/upvote/",
        views.answer_upvote,
        name="answer-upvote",
    ),
]
