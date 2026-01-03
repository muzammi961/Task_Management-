from rest_framework import serializers
from .models import Task
from accounts.models import CustomUser


class TaskSerializer(serializers.ModelSerializer):
    assigned_to_name = serializers.CharField(source='assigned_to.username', read_only=True)
    assigned_by_name = serializers.CharField(source='assigned_by.username', read_only=True)
    
    class Meta:
        model = Task
        fields = [
            "id",
            "title",
            "description",
            "assigned_to",
            "assigned_to_name",
            "assigned_by",
            "assigned_by_name",
            "due_date",
            "status",
            "completion_report",
            "worked_hours",
            "created_at",
            "updated_at",
            "is_completed"
        ]
        read_only_fields = ["id", "created_at", "updated_at", "assigned_by", "is_completed"]


class TaskUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Task
        fields = ["status", "completion_report", "worked_hours"]
    
    def validate(self, data):
        if data.get('status') == 'COMPLETED':
            if not data.get('completion_report'):
                raise serializers.ValidationError(
                    {"completion_report": "Completion report is required when marking task as completed"}
                )
            if not data.get('worked_hours'):
                raise serializers.ValidationError(
                    {"worked_hours": "Worked hours are required when marking task as completed"}
                )
            if data.get('worked_hours') <= 0:
                raise serializers.ValidationError(
                    {"worked_hours": "Worked hours must be greater than 0"}
                )
        return data


class TaskReportSerializer(serializers.ModelSerializer):
    assigned_to_name = serializers.CharField(source='assigned_to.username', read_only=True)
    
    class Meta:
        model = Task
        fields = "__all__"
        read_only_fields = [
            "id",
            "title",
            "completion_report",
            "worked_hours",
            "assigned_to_name",
            "completed_at"
        ]
       