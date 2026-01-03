from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework import status
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.exceptions import TokenError
from django.shortcuts import render, redirect
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.contrib import messages
from django.db import transaction
from .models import CustomUser
from .serializers import (RegisterUserSerializer,LoginSerializer,UserSerializer,AdminUserSerializer,)
from django.db.models import Q



class UserRegistrationAPI(APIView):
    permission_classes = [AllowAny]
    def post(self, request):
        serializer = RegisterUserSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        return Response({"message": "User registered successfully","user": UserSerializer(user).data,},status=status.HTTP_201_CREATED,)





class UserLoginAPI(APIView):
    permission_classes = [AllowAny]
    def post(self, request):
        serializer = LoginSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        user = serializer.validated_data["user"]
        refresh = RefreshToken.for_user(user)
        return Response({"message": "Login successful","access": str(refresh.access_token),"refresh": str(refresh),"user": UserSerializer(user).data,},status=status.HTTP_200_OK,)



class UserLogoutAPI(APIView):
    permission_classes = [IsAuthenticated]
    def post(self, request):
        refresh_token = request.data.get("refresh")
        if not refresh_token:
            return Response({"error": "Refresh token required"},status=status.HTTP_400_BAD_REQUEST,)
        try:
            token = RefreshToken(refresh_token)
            token.blacklist()
            return Response({"message": "Logged out successfully"},status=status.HTTP_205_RESET_CONTENT,)
        except TokenError:
            return Response({"error": "Invalid or expired token"},status=status.HTTP_400_BAD_REQUEST,)


def register_view(request):
    if request.method == "POST":
        username = request.POST.get("username")
        email = request.POST.get("email")
        password = request.POST.get("password")
        password2 = request.POST.get("password2")

        if not all([username, email, password, password2]):
            return render(request,"accounts/register.html",{"error": "All required fields must be filled"},)
        if password != password2:
            return render(request,"accounts/register.html",{"error": "Passwords do not match"},)
        if CustomUser.objects.filter(username=username).exists():
            return render(request,"accounts/register.html",{"error": "Username already exists"},)
        if CustomUser.objects.filter(email=email).exists():
            return render(request,"accounts/register.html",{"error": "Email already exists"},)
        user = CustomUser.objects.create_user(username=username,email=email,password=password,)
        login(request, user)
        messages.success(request, "Registration successful!")
        return redirect("dashboard")
    return render(request, "accounts/register.html")



def login_view(request):
    if request.method == "POST":
        email = request.POST.get("email")
        password = request.POST.get("password")
        if not email or not password:
            return render(request,"accounts/login.html",{"error": "Email and password are required"},)
        user = authenticate(request, email=email, password=password)
        if user is None:
            return render(request,"accounts/login.html",{"error": "Invalid email or password"},)
        if not user.is_active:
            return render(request,"accounts/login.html",{"error": "Account is disabled"},)
        if user.role not in ["ADMIN", "SUPERADMIN"]:
            return render(request,"accounts/login.html",{"error": "You are not allowed to login here"},)
        login(request, user)
        messages.success(request, "Login successful!")
        return redirect("dashboard")
    return render(request, "accounts/login.html")


def logout_view(request):
    logout(request)
    messages.success(request, "Logged out successfully!")
    return redirect("login")


@login_required
def dashboard_view(request):
    user = request.user
    if user.is_superadmin:
        return redirect("superadmin_dashboard")
    elif user.is_admin:
        return redirect("admin_dashboard")
    else:
        return redirect("user_dashboard")
    
    
    
    
@login_required
def superadmin_dashboard(request):
    if not request.user.is_superadmin:
        messages.error(request, "Access denied!")
        return redirect("dashboard")
    total_users = CustomUser.objects.count()
    total_admins = CustomUser.objects.filter(role="ADMIN").count()
    total_superadmins = CustomUser.objects.filter(role="SUPERADMIN").count()
    
    context = {
        'total_users': total_users,
        'total_admins': total_admins,
        'total_superadmins': total_superadmins,
    }
    return render(request, 'accounts/superadmin_dashboard.html', context)


@login_required
def admin_dashboard(request):
    if not request.user.is_admin:
        messages.error(request, "Access denied!")
        return redirect("dashboard")
    assigned_users = CustomUser.objects.filter(assigned_admin=request.user, role="USER").count()

    context = {'assigned_users': assigned_users,}
    return render(request, 'accounts/admin_dashboard.html', context)


@login_required
def user_dashboard(request):
    return render(request, 'accounts/user_dashboard.html')



@login_required
def manage_users(request):
    if not request.user.is_superadmin:
        messages.error(request, "Access denied! SuperAdmin only.")
        return redirect("dashboard")
    if request.method == "POST":
        action = request.POST.get('action')
        user_id = request.POST.get('user_id')
        
        if not user_id:
            messages.error(request, "User ID is required!")
            return redirect('manage_users')
        try:
            user = CustomUser.objects.get(id=user_id)
            if action == 'delete':
                if user == request.user:
                    messages.error(request, "Cannot delete your own account!")
                else:
                    user.delete()
                    messages.success(request, f"User '{user.username}' deleted successfully!")
            elif action == 'toggle_active':
                user.is_active = not user.is_active
                user.save()
                status = "activated" if user.is_active else "deactivated"
                messages.success(request, f"User '{user.username}' {status} successfully!")
            
            elif action == 'change_role':
                new_role = request.POST.get('new_role')
                if new_role in ['USER', 'ADMIN', 'SUPERADMIN']:
                    if new_role == 'SUPERADMIN':
                        if request.user.role == 'SUPERADMIN':
                            user.role = new_role
                            user.is_staff = True
                            user.is_superuser = True
                        else:
                            messages.error(request, "Only SuperAdmins can create other SuperAdmins!")
                            return redirect('manage_users')
                    else:
                        user.role = new_role
                        if user.role == 'SUPERADMIN' and new_role != 'SUPERADMIN':
                            user.is_staff = False
                            user.is_superuser = False
                    user.save()
                    messages.success(request, f"User '{user.username}' role changed to {new_role}!")
            
            elif action == 'assign_admin':
                admin_id = request.POST.get('admin_id')
                if admin_id:
                
                    try:
                        admin = CustomUser.objects.get(id=admin_id, role='ADMIN')
                        user.assigned_admin = admin
                        user.save()
                        messages.success(request, f"User '{user.username}' assigned to {admin.username}!")
                    except CustomUser.DoesNotExist:
                        messages.error(request, "Selected admin not found!")
                else:
                    user.assigned_admin = None
                    user.save()
                    messages.success(request, f"Admin assignment removed for '{user.username}'!")
            
            else:
                messages.error(request, "Invalid action!")
            params = request.GET.urlencode()
            if params:
                return redirect(f'{request.path}?{params}')
            return redirect('manage_users')
        
        except CustomUser.DoesNotExist:
            messages.error(request, "User not found!")
            return redirect('manage_users')
    users = CustomUser.objects.all().order_by('-date_joined')
    search_query = request.GET.get('search', '')
    if search_query:
        users = users.filter(Q(username__icontains=search_query) | Q(email__icontains=search_query))
    role_filter = request.GET.get('role', '')
    if role_filter:
        users = users.filter(role=role_filter)
    paginator = Paginator(users, 10)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)
    admins = CustomUser.objects.filter(role='ADMIN')
    context = {'page_obj': page_obj,'admins': admins,'search_query': search_query,'role_filter': role_filter,}
    return render(request, 'accounts/manage_users.html', context)





@login_required
def create_user(request):
    if not request.user.is_superadmin:
        messages.error(request, "Access denied! Only SuperAdmins can create users.")
        return redirect("dashboard")

    if request.method == "POST":
        username = request.POST.get("username", "").strip()
        email = request.POST.get("email", "").strip()
        password = request.POST.get("password", "").strip()
        role = request.POST.get("role", "").strip()
        assigned_admin_id = request.POST.get("assigned_admin", "").strip()
        errors = []
        if not username:
            errors.append("Username is required")
        if not email:
            errors.append("Email is required")
        if not password:
            errors.append("Password is required")
        if not role:
            errors.append("Role is required")
        if CustomUser.objects.filter(username=username).exists():
            errors.append("Username already exists")
        if CustomUser.objects.filter(email=email).exists():
            errors.append("Email already exists")
        if errors:
            for error in errors:
                messages.error(request, error)
            return redirect("create_user")
        try:
            with transaction.atomic():
                assigned_admin = None
                if role == "USER" and assigned_admin_id:
                    try:
                        assigned_admin = CustomUser.objects.get(id=assigned_admin_id, role="ADMIN")
                    except CustomUser.DoesNotExist:
                        messages.warning(request, "Selected admin not found or not an Admin")
                user = CustomUser.objects.create_user(username=username,email=email,password=password,role=role,assigned_admin=assigned_admin,)
                if role == "SUPERADMIN":
                    user.is_staff = True
                    user.is_superuser = True
                    messages.success(request, f"✅ SuperAdmin '{username}' created successfully with full system access!")
                elif role == "ADMIN":
                    user.is_staff = True
                    user.is_superuser = False
                    messages.success(request, f"✅ Admin '{username}' created successfully!")
                else:  
                    user.is_staff = False
                    user.is_superuser = False
                    if assigned_admin:
                        messages.success(request, f"✅ User '{username}' created successfully and assigned to {assigned_admin.username}!")
                    else:
                        messages.success(request, f"✅ User '{username}' created successfully!")
                user.save()
                return redirect("manage_users")
        except Exception as e:
            messages.error(request, f"Error creating user: {str(e)}")
            return redirect("create_user")
    admins = CustomUser.objects.filter(role="ADMIN", is_active=True)
    context = {'admins': admins}
    return render(request, "accounts/create_user.html", context)







@login_required
def edit_user(request, user_id):
    print('request.user.is_superadmin  ',request.user.is_superadmin)
    if not request.user.is_superadmin:
        messages.error(request, "Access denied! SuperAdmin only.")
        return redirect("dashboard")
    try:
        user = CustomUser.objects.get(id=user_id)
    except CustomUser.DoesNotExist:
        messages.error(request, "User not found!")
        return redirect("manage_users")
    if user == request.user and not request.user.is_superadmin:
        messages.error(request, "You cannot edit your own account!")
        return redirect("manage_users")
    if request.method == "POST":
        username = request.POST.get("username", "").strip()
        email = request.POST.get("email", "").strip()
        password = request.POST.get("password", "").strip()
        role = request.POST.get("role", "").strip()
        assigned_admin_id = request.POST.get("assigned_admin", "").strip()
        is_active = request.POST.get("is_active") == 'on'
        errors = []
        if not username:
            errors.append("Username is required")
        if not email:
            errors.append("Email is required")
        if not role:
            errors.append("Role is required")
        if CustomUser.objects.filter(username=username).exclude(id=user_id).exists():
            errors.append("Username already taken by another user")
        if CustomUser.objects.filter(email=email).exclude(id=user_id).exists():
            errors.append("Email already taken by another user")
        if errors:
            for error in errors:
                messages.error(request, error)
            return redirect("edit_user", user_id=user_id)
        
        try:
            with transaction.atomic():
                old_role = user.role
                old_username = user.username
            
                user.username = username
                user.email = email
                user.role = role
                user.is_active = is_active
                
                if password:
                    user.set_password(password)
                    messages.info(request, "Password has been updated")
                
                if role == 'SUPERADMIN':
                    user.is_staff = True
                    user.is_superuser = True
                    if old_role != 'SUPERADMIN':
                        messages.warning(request, f"⚠️ User '{username}' has been promoted to SuperAdmin with full system access!")
                else:
                    if old_role == 'SUPERADMIN' and role != 'SUPERADMIN':
                        user.is_staff = False
                        user.is_superuser = False
                        messages.warning(request, f"⚠️ User '{username}' has been demoted from SuperAdmin!")
                    else:
                    
                        user.is_staff = (role == 'ADMIN')
                        user.is_superuser = False
              
                if role == 'USER':
                    if assigned_admin_id:
                        try:
                            assigned_admin = CustomUser.objects.get(id=assigned_admin_id, role='ADMIN')
                            user.assigned_admin = assigned_admin
                        except CustomUser.DoesNotExist:
                            messages.error(request, "Selected admin not found!")
                            return redirect("edit_user", user_id=user_id)
                    else:
                        user.assigned_admin = None
                else:
                    user.assigned_admin = None
                    if assigned_admin_id:
                        messages.info(request, "Admin assignment cleared (not applicable for this role)")
                user.save()
                if old_username != username:
                    messages.success(request, f"✅ User '{old_username}' updated to '{username}' successfully!")
                else:
                    messages.success(request, f"✅ User '{username}' updated successfully!")
                
                return redirect("manage_users")
                
        except Exception as e:
            messages.error(request, f"Error updating user: {str(e)}")
            return redirect("edit_user", user_id=user_id)
    admins = CustomUser.objects.filter(role='ADMIN', is_active=True)
    context = {'user': user,'admins': admins}
    return render(request, 'accounts/edit_user.html', context)