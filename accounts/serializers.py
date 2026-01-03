from rest_framework import serializers
from django.contrib.auth import authenticate
from rest_framework.exceptions import AuthenticationFailed
from .models import CustomUser


class UserSerializer(serializers.ModelSerializer):
    assigned_admin_name = serializers.CharField(source='assigned_admin.username', read_only=True)
    
    class Meta:
        model = CustomUser
        fields = [
            "id",
            "email",
            "username",
            "role",
            "assigned_admin",
            "assigned_admin_name",
            "is_active",
            "date_joined"
        ]
        read_only_fields = ["id", "date_joined"]


class RegisterUserSerializer(serializers.ModelSerializer):
    password_two = serializers.CharField(write_only=True)

    class Meta:
        model = CustomUser
        fields = ["username", "email", "password", "password_two", "role"]
        extra_kwargs = {
            'password': {'write_only': True},
            'role': {'required': False}
        }

    def validate(self, data):
        if data["password"] != data["password_two"]:
            raise serializers.ValidationError("Passwords do not match")
        
        if CustomUser.objects.filter(username=data["username"]).exists():
            raise serializers.ValidationError("Username already exists")
        
        if CustomUser.objects.filter(email=data["email"]).exists():
            raise serializers.ValidationError("Email already exists")
        
        # Regular users cannot set their role
        if 'role' in data and data.get('role') not in ['USER', None]:
            raise serializers.ValidationError("Only admins can set roles")
        
        return data

    def create(self, validated_data):
        validated_data.pop("password_two")
        role = validated_data.pop('role', 'USER')
        user = CustomUser.objects.create_user(**validated_data)
        user.role = role
        user.save()
        return user


class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True)

    def validate(self, data):
        request = self.context.get("request")

        user = authenticate(
            request=request,
            email=data["email"],
            password=data["password"],)
        if not user:
            raise AuthenticationFailed("Invalid email or password")
        if not user.is_active:
            raise AuthenticationFailed("User account disabled")
        return {"user": user}


class AdminUserSerializer(serializers.ModelSerializer):
    class Meta:
        model = CustomUser
        fields = ["id", "username", "email", "role", "assigned_admin", "is_active"]
    
    def validate_role(self, value):
        request = self.context.get('request')
        if request and request.user.role != 'SUPERADMIN' and value == 'SUPERADMIN':
            raise serializers.ValidationError("Only Super Admin can create Super Admin")
        return value
    
    def validate_assigned_admin(self, value):
        if value and value.role != 'ADMIN':
            raise serializers.ValidationError("Assigned admin must have ADMIN role")
        return value