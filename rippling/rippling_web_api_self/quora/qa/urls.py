from django.urls import path

from .views import post_answer, question_list, get_question, vote

urlpatterns = [
    path("questions/", question_list, name="Question-List"),
    path("questions/<int:question_id>/", get_question, name="Get Question"),
    path("questions/<int:question_id>/answers/", post_answer, name="Post Answer"),
    path("questions/<int:question_id>/upvote/", vote, name="Upvote Question")
]
