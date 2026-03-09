from rest_framework import serializers


class ListQuestionSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    title = serializers.CharField()
    body = serializers.CharField()
    votes = serializers.IntegerField()

