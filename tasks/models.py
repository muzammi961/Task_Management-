from django.db import models
from django.utils import timezone
from accounts.models import CustomUser


class Task(models.Model):
    STATUS_CHOICES = (
        ("PENDING", "Pending"),
        ("IN_PROGRESS", "In Progress"),
        ("COMPLETED", "Completed"),
    )

    title = models.CharField(max_length=200)
    description = models.TextField()
    assigned_to = models.ForeignKey(
        CustomUser, 
        on_delete=models.CASCADE, 
        related_name="tasks",
        limit_choices_to={'role': 'USER'}
    )
    assigned_by = models.ForeignKey(
        CustomUser, 
        on_delete=models.CASCADE, 
        related_name="assigned_tasks",
        limit_choices_to={'role__in': ['ADMIN', 'SUPERADMIN']}
    )
    due_date = models.DateTimeField()
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="PENDING")
    completion_report = models.TextField(blank=True, null=True)
    worked_hours = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    completed_at = models.DateTimeField(null=True, blank=True)  # ADD THIS FIELD

    def __str__(self):
        return f"{self.title} - {self.assigned_to.username}"

    @property
    def is_completed(self):
        return self.status == "COMPLETED"