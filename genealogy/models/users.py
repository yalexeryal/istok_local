"""
Модели пользователей и настроек приватности.
"""

from django.contrib.auth.models import User
from django.db import models


class UserProfile(models.Model):
    """Профиль пользователя."""

    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="profile", verbose_name="Пользователь")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Дата создания")
    updated_at = models.DateTimeField(auto_now=True, verbose_name="Дата обновления")

    class Meta:
        verbose_name = "Профиль пользователя"
        verbose_name_plural = "Профили пользователей"

    def __str__(self) -> str:
        return f"Профиль {self.user.username}"


class PrivacySettings(models.Model):
    """Настройки приватности пользователя."""

    user = models.OneToOneField(
        User, on_delete=models.CASCADE, related_name="privacy_settings", verbose_name="Пользователь"
    )
    hide_birth_date = models.BooleanField(default=False, verbose_name="Скрывать дату рождения")
    hide_death_date = models.BooleanField(default=False, verbose_name="Скрывать дату смерти")
    hide_birth_place = models.BooleanField(default=False, verbose_name="Скрывать место рождения")
    hide_death_place = models.BooleanField(default=False, verbose_name="Скрывать место смерти")
    hide_notes = models.BooleanField(default=True, verbose_name="Скрывать заметки")
    hide_photos = models.BooleanField(default=False, verbose_name="Скрывать фотографии")
    full_data_min_degree = models.IntegerField(
        default=2,
        verbose_name="Минимальная степень родства для полных данных",
    )
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Дата создания")
    updated_at = models.DateTimeField(auto_now=True, verbose_name="Дата обновления")

    class Meta:
        verbose_name = "Настройки приватности"
        verbose_name_plural = "Настройки приватности"

    def __str__(self) -> str:
        return f"Настройки приватности для {self.user.username}"
