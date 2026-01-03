from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from rest_framework import status
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Q
from django.utils import timezone
from django.db import models 

from .models import Task
from .serializers import TaskSerializer, TaskUpdateSerializer, TaskReportSerializer
from accounts.models import CustomUser
# API Views
class TaskListAPI(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        # Users can only see their own tasks
        if request.user.role == 'USER':
            tasks = Task.objects.filter(assigned_to=request.user)
        # Admins can see tasks assigned to their users
        elif request.user.role == 'ADMIN':
            assigned_users = CustomUser.objects.filter(assigned_admin=request.user)
            tasks = Task.objects.filter(
                Q(assigned_to__in=assigned_users) | Q(assigned_by=request.user)
            )
        # Superadmins can see all tasks
        else:
            tasks = Task.objects.all()
        
        serializer = TaskSerializer(tasks.order_by('-created_at'), many=True)
        return Response(serializer.data)


class TaskUpdateAPI(APIView):
    permission_classes = [IsAuthenticated]

    def put(self, request, task_id):
        try:
            task = Task.objects.get(id=task_id)
            
            # Check permissions
            if request.user.role == 'USER' and task.assigned_to != request.user:
                return Response(
                    {"error": "You can only update your own tasks"},
                    status=status.HTTP_403_FORBIDDEN
                )
            
            serializer = TaskUpdateSerializer(task, data=request.data, partial=True)
            serializer.is_valid(raise_exception=True)
            
            # If marking as completed, set completion time
            if serializer.validated_data.get('status') == 'COMPLETED':
                task.completed_at = timezone.now()
            
            serializer.save()
            
            return Response(
                {
                    "message": "Task updated successfully",
                    "task": TaskSerializer(task).data
                },
                status=status.HTTP_200_OK
            )
        
        except Task.DoesNotExist:
            return Response(
                {"error": "Task not found"},
                status=status.HTTP_404_NOT_FOUND
            )


class TaskReportAPI(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, task_id):
        try:
            task = Task.objects.get(id=task_id)
            
            # Check if task is completed
            if not task.is_completed:
                return Response(
                    {"error": "Task is not completed yet"},
                    status=status.HTTP_400_BAD_REQUEST
                )
            
            # Check permissions
            if request.user.role == 'USER' and task.assigned_to != request.user:
                return Response(
                    {"error": "Access denied"},
                    status=status.HTTP_403_FORBIDDEN
                )
            
            if request.user.role == 'ADMIN':
                assigned_users = CustomUser.objects.filter(assigned_admin=request.user)
                if task.assigned_to not in assigned_users and task.assigned_by != request.user:
                    return Response(
                        {"error": "Access denied"},
                        status=status.HTTP_403_FORBIDDEN
                    )
            
            serializer = TaskReportSerializer(task)
            return Response(serializer.data)
        
        except Task.DoesNotExist:
            return Response(
                {"error": "Task not found"},
                status=status.HTTP_404_NOT_FOUND
            )


# Web Views
@login_required
def task_list(request):
    user = request.user
    
    if user.role == 'USER':
        tasks = Task.objects.filter(assigned_to=user)
    elif user.role == 'ADMIN':
        assigned_users = CustomUser.objects.filter(assigned_admin=user)
        tasks = Task.objects.filter(
            Q(assigned_to__in=assigned_users) | Q(assigned_by=user)
        )
    else:  # SUPERADMIN
        tasks = Task.objects.all()
    
    # Filter by status
    status_filter = request.GET.get('status', '')
    if status_filter:
        tasks = tasks.filter(status=status_filter)
    
    # Search
    search_query = request.GET.get('search', '')
    if search_query:
        tasks = tasks.filter(
            Q(title__icontains=search_query) |
            Q(description__icontains=search_query)
        )
    
    # Pagination
    paginator = Paginator(tasks.order_by('-created_at'), 10)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)
    
    context = {
        'page_obj': page_obj,
        'status_filter': status_filter,
        'search_query': search_query,
    }
    
    if user.role == 'USER':
        template = 'tasks/user_task_list.html'
    elif user.role == 'ADMIN':
        template = 'tasks/admin_task_list.html'
    else:
        template = 'tasks/superadmin_task_list.html'
    
    return render(request, template, context)


@login_required
def create_task(request):
    if request.user.role not in ['ADMIN', 'SUPERADMIN']:
        messages.error(request, "Only admins can create tasks!")
        return redirect("task_list")
    
    if request.method == "POST":
        title = request.POST.get("title")
        description = request.POST.get("description")
        assigned_to_id = request.POST.get("assigned_to")
        due_date = request.POST.get("due_date")
        
        if not all([title, description, assigned_to_id, due_date]):
            messages.error(request, "All fields are required!")
            return redirect("create_task")
        
        try:
            assigned_to = CustomUser.objects.get(id=assigned_to_id)
            
            # Check if admin can assign to this user
            if request.user.role == 'ADMIN' and assigned_to.assigned_admin != request.user:
                messages.error(request, "You can only assign tasks to your assigned users!")
                return redirect("create_task")
            
            task = Task.objects.create(
                title=title,
                description=description,
                assigned_to=assigned_to,
                assigned_by=request.user,
                due_date=due_date
            )
            
            messages.success(request, "Task created successfully!")
            return redirect("task_list")
        
        except CustomUser.DoesNotExist:
            messages.error(request, "User not found!")
    
    # Get users this admin can assign tasks to
    if request.user.role == 'ADMIN':
        users = CustomUser.objects.filter(assigned_admin=request.user, role='USER')
    else:  # SUPERADMIN
        users = CustomUser.objects.filter(role='USER')
    
    context = {'users': users}
    return render(request, 'tasks/create_task.html', context)


@login_required
def task_detail(request, task_id):
    try:
        task = Task.objects.get(id=task_id)
        user = request.user
        
        # Check permissions
        if user.role == 'USER' and task.assigned_to != user:
            messages.error(request, "Access denied!")
            return redirect("task_list")
        
        if user.role == 'ADMIN':
            assigned_users = CustomUser.objects.filter(assigned_admin=user)
            if task.assigned_to not in assigned_users and task.assigned_by != user:
                messages.error(request, "Access denied!")
                return redirect("task_list")
        
        context = {'task': task}
        return render(request, 'tasks/task_detail.html', context)
    
    except Task.DoesNotExist:
        messages.error(request, "Task not found!")
        return redirect("task_list")


@login_required
def update_task(request, task_id):
    try:
        task = Task.objects.get(id=task_id)
        user = request.user
        
        # Check permissions
        if user.role == 'USER' and task.assigned_to != user:
            messages.error(request, "You can only update your own tasks!")
            return redirect("task_list")
        
        if user.role == 'ADMIN':
            assigned_users = CustomUser.objects.filter(assigned_admin=user)
            if task.assigned_to not in assigned_users and task.assigned_by != user:
                messages.error(request, "Access denied!")
                return redirect("task_list")
        
        if request.method == "POST":
            status_value = request.POST.get("status")
            completion_report = request.POST.get("completion_report")
            worked_hours = request.POST.get("worked_hours")
            
            if status_value == "COMPLETED":
                if not completion_report or not worked_hours:
                    messages.error(request, "Completion report and worked hours are required when marking as completed!")
                    return redirect("update_task", task_id=task_id)
                
                try:
                    worked_hours = float(worked_hours)
                    if worked_hours <= 0:
                        messages.error(request, "Worked hours must be greater than 0!")
                        return redirect("update_task", task_id=task_id)
                except ValueError:
                    messages.error(request, "Invalid worked hours value!")
                    return redirect("update_task", task_id=task_id)
            
            task.status = status_value
            if status_value == "COMPLETED":
                task.completion_report = completion_report
                task.worked_hours = worked_hours
                task.completed_at = timezone.now()
            
            task.save()
            messages.success(request, "Task updated successfully!")
            return redirect("task_detail", task_id=task_id)
        
        context = {'task': task}
        
        if user.role == 'USER':
            template = 'tasks/user_update_task.html'
        else:
            template = 'tasks/admin_update_task.html'
        
        return render(request, template, context)
    
    except Task.DoesNotExist:
        messages.error(request, "Task not found!")
        return redirect("task_list")


@login_required
def task_reports(request):
    if request.user.role not in ['ADMIN', 'SUPERADMIN']:
        messages.error(request, "Access denied!")
        return redirect("dashboard")
    
    if request.user.role == 'ADMIN':
        assigned_users = CustomUser.objects.filter(assigned_admin=request.user)
        tasks = Task.objects.filter(
            assigned_to__in=assigned_users,
            status='COMPLETED'
        )
    else:  # SUPERADMIN
        tasks = Task.objects.filter(status='COMPLETED')
    
    # Filter by date range
    start_date = request.GET.get('start_date')
    end_date = request.GET.get('end_date')
    
    if start_date:
        tasks = tasks.filter(completed_at__date__gte=start_date)
    if end_date:
        tasks = tasks.filter(completed_at__date__lte=end_date)
    
    # Search
    search_query = request.GET.get('search', '')
    if search_query:
        tasks = tasks.filter(
            Q(title__icontains=search_query) |
            Q(assigned_to__username__icontains=search_query)
        )
    
    # Calculate statistics
    total_tasks = tasks.count()
    total_hours = tasks.aggregate(models.Sum('worked_hours'))['worked_hours__sum'] or 0
    
    # Pagination
    paginator = Paginator(tasks.order_by('-completed_at'), 10)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)
    
    context = {
        'page_obj': page_obj,
        'total_tasks': total_tasks,
        'total_hours': total_hours,
        'search_query': search_query,
        'start_date': start_date,
        'end_date': end_date,
    }
    
    return render(request, 'tasks/task_reports.html', context)


@login_required
def view_report(request, task_id):
    try:
        task = Task.objects.get(id=task_id)
        
        if not task.is_completed:
            messages.error(request, "Task is not completed yet!")
            return redirect("task_reports")
        
        # Check permissions
        if request.user.role == 'ADMIN':
            assigned_users = CustomUser.objects.filter(assigned_admin=request.user)
            if task.assigned_to not in assigned_users:
                messages.error(request, "Access denied!")
                return redirect("task_reports")
        
        context = {'task': task}
        return render(request, 'tasks/view_report.html', context)
    
    except Task.DoesNotExist:
        messages.error(request, "Task not found!")
        return redirect("task_reports")


@login_required
def delete_task(request, task_id):
    if request.user.role not in ['ADMIN', 'SUPERADMIN']:
        messages.error(request, "Access denied!")
        return redirect("task_list")
    
    try:
        task = Task.objects.get(id=task_id)
        
        # Check permissions
        if request.user.role == 'ADMIN' and task.assigned_by != request.user:
            messages.error(request, "You can only delete tasks you created!")
            return redirect("task_list")
        
        task.delete()
        messages.success(request, "Task deleted successfully!")
    
    except Task.DoesNotExist:
        messages.error(request, "Task not found!")
    
    return redirect("task_list")