from rest_framework import serializers


class QuestionCreateSerializer(serializers.Serializer):
    title = serializers.CharField(max_length=300)
    body = serializers.CharField()


class QuestionSerializer(serializers.Serializer):
    id = serializers.CharField(read_only=True)
    title = serializers.CharField()
    body = serializers.CharField()
    upvotes = serializers.IntegerField(read_only=True)
    created_at = serializers.CharField(read_only=True)


class AnswerCreateSerializer(serializers.Serializer):
    body = serializers.CharField()


class AnswerSerializer(serializers.Serializer):
    id = serializers.CharField(read_only=True)
    question_id = serializers.CharField(read_only=True)
    body = serializers.CharField()
    upvotes = serializers.IntegerField(read_only=True)
    created_at = serializers.CharField(read_only=True)
