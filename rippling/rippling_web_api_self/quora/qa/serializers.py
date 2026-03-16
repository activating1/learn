from rest_framework import serializers


class QuestionSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    title = serializers.CharField()
    body = serializers.CharField()
    votes = serializers.IntegerField()


class AnswerSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    body = serializers.CharField()
    votes = serializers.IntegerField()


class GetQuestionSerializer(serializers.Serializer):
    answers = AnswerSerializer(many=True)
    question = QuestionSerializer()
