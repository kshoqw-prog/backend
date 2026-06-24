import re

from django.contrib.auth import authenticate
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db import transaction
from django.utils import timezone
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken

from .models import UserProfile


EMAIL_PATTERN = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]{2,}$")


def get_tokens_for_user(user):
    refresh = RefreshToken.for_user(user)
    return {
        "refresh": str(refresh),
        "access": str(refresh.access_token),
    }


def normalize_phone(phone):
    digits = re.sub(r"\D", "", phone or "")
    if len(digits) == 10:
        digits = "7" + digits
    elif len(digits) == 11 and digits[0] == "8":
        digits = "7" + digits[1:]

    if len(digits) != 11 or not digits.startswith("7"):
        raise ValueError("Введите телефон в формате +7 (999) 123-45-67")

    return f"+7 ({digits[1:4]}) {digits[4:7]}-{digits[7:9]}-{digits[9:11]}"


def is_valid_email_address(value):
    if not value or not EMAIL_PATTERN.match(value):
        return False
    try:
        validate_email(value)
    except ValidationError:
        return False
    return True


class RegisterView(APIView):
    """POST /api/auth/register/"""

    def post(self, request):
        data = request.data
        username = data.get("username", "").strip()
        email = data.get("email", "").strip().lower()
        phone = data.get("phone", "").strip()
        password = data.get("password", "")
        password2 = data.get("password2", "")
        accepted_policy = data.get("accepted_policy")

        errors = {}
        normalized_phone = ""

        if not username:
            errors["username"] = "Введите имя пользователя"
        elif User.objects.filter(username=username).exists():
            errors["username"] = "Пользователь с таким именем уже существует"

        if not email:
            errors["email"] = "Введите email"
        elif not is_valid_email_address(email):
            errors["email"] = "Введите корректный email, например name@example.com"
        elif User.objects.filter(email=email).exists():
            errors["email"] = "Этот email уже зарегистрирован"

        if not phone:
            errors["phone"] = "Введите телефон"
        else:
            try:
                normalized_phone = normalize_phone(phone)
            except ValueError as exc:
                errors["phone"] = str(exc)

        if accepted_policy is not True:
            errors["accepted_policy"] = "Нужно согласиться с политикой конфиденциальности"

        if not password:
            errors["password"] = "Введите пароль"
        elif len(password) < 6:
            errors["password"] = "Минимум 6 символов"

        if password != password2:
            errors["password2"] = "Пароли не совпадают"

        if errors:
            return Response(errors, status=status.HTTP_400_BAD_REQUEST)

        with transaction.atomic():
            user = User.objects.create_user(
                username=username,
                email=email,
                password=password,
            )
            UserProfile.objects.create(
                user=user,
                phone=normalized_phone,
                policy_accepted_at=timezone.now(),
            )

        tokens = get_tokens_for_user(user)
        return Response(
            {
                "user": {
                    "id": user.id,
                    "username": user.username,
                    "email": user.email,
                    "phone": normalized_phone,
                },
                **tokens,
            },
            status=status.HTTP_201_CREATED,
        )


class LoginView(APIView):
    """POST /api/auth/login/"""

    def post(self, request):
        username = request.data.get("username", "").strip()
        password = request.data.get("password", "")

        if not username or not password:
            return Response(
                {"detail": "Введите логин и пароль"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        user = authenticate(username=username, password=password)
        if not user:
            return Response(
                {"detail": "Неверный логин или пароль"},
                status=status.HTTP_401_UNAUTHORIZED,
            )

        profile = getattr(user, "profile", None)
        tokens = get_tokens_for_user(user)
        return Response(
            {
                "user": {
                    "id": user.id,
                    "username": user.username,
                    "email": user.email,
                    "phone": profile.phone if profile else "",
                },
                **tokens,
            }
        )


class ProfileView(APIView):
    """GET /api/auth/profile/"""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user
        profile = getattr(user, "profile", None)
        return Response(
            {
                "id": user.id,
                "username": user.username,
                "email": user.email,
                "phone": profile.phone if profile else "",
            }
        )
