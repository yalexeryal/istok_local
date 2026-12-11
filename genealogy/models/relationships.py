"""
Модель родственных связей.
"""

from django.contrib.auth.models import User
from django.db import models

from .enums import RelationshipTypeEnum


class Relationship(models.Model):
    """Родственная связь между двумя персонами."""

    from_person = models.ForeignKey(
        "Person",
        on_delete=models.CASCADE,
        related_name="relationships_from",
        verbose_name="От кого",
    )
    to_person = models.ForeignKey(
        "Person",
        on_delete=models.CASCADE,
        related_name="relationships_to",
        verbose_name="К кому",
    )
    relationship_type = models.CharField(
        max_length=20,
        choices=RelationshipTypeEnum.choices,
        verbose_name="Тип связи",
    )
    start_date = models.DateField(blank=True, null=True, verbose_name="Дата начала")
    end_date = models.DateField(blank=True, null=True, verbose_name="Дата окончания")
    is_current = models.BooleanField(default=True, verbose_name="Текущая связь")
    description = models.CharField(max_length=255, blank=True, null=True, verbose_name="Описание")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Дата создания")
    updated_at = models.DateTimeField(auto_now=True, verbose_name="Дата обновления")
    created_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        blank=True,
        null=True,
        related_name="created_relationships",
        verbose_name="Кем создано",
    )
    sync_version = models.IntegerField(default=0, verbose_name="Версия синхронизации")
    last_synced_at = models.DateTimeField(null=True, blank=True, verbose_name="Последняя синхронизация")

    class Meta:
        verbose_name = "Родственная связь"
        verbose_name_plural = "Родственные связи"
        constraints = [
            models.UniqueConstraint(
                fields=["from_person", "to_person", "relationship_type"],
                name="unique_relationship",
            )
        ]
        indexes = [
            models.Index(fields=["from_person", "to_person"]),
            models.Index(fields=["relationship_type"]),
        ]

    def __str__(self) -> str:
        return f"{self.from_person} → {self.to_person} ({self.get_relationship_type_display()})"

    def clean(self):
        """
        Валидация на уровне модели для обеспечения целостности связей.
        Оптимизировано: все родительские связи дерева загружаются один раз в память,
        BFS выполняется локально без дополнительных запросов к БД.
        """
        from collections import deque

        from django.core.exceptions import ValidationError

        from .enums import RelationshipTypeEnum
        from .person import Person

        super().clean()

        # Используем _id поля, так как при валидации формы связи могут быть ещё не установлены
        if self.from_person_id and self.to_person_id:
            # 1. Запрет связи с самим собой
            if self.from_person_id == self.to_person_id:
                raise ValidationError("Нельзя создать связь персоны с самой собой.")

            # Загружаем объекты для дальнейших проверок
            try:
                from_person = Person.objects.get(pk=self.from_person_id)
                to_person = Person.objects.get(pk=self.to_person_id)
            except Person.DoesNotExist:
                raise ValidationError("Одна из персон не существует.") from None

            # 2. Запрет связей между разными деревьями
            if from_person.tree_id != to_person.tree_id:
                raise ValidationError("Обе персоны должны принадлежать одному и тому же дереву.")

            # 3. Запрет циклов в родительских связях
            parent_types = [
                RelationshipTypeEnum.BIOLOGICAL_PARENT,
                RelationshipTypeEnum.ADOPTIVE_PARENT,
                RelationshipTypeEnum.STEP_PARENT,
            ]

            if self.relationship_type in parent_types:
                # 🔒 ОПТИМИЗАЦИЯ: Загружаем ВСЕ родительские связи дерева ОДИН раз
                # вместо N запросов в цикле BFS
                all_parent_rels = Relationship.objects.filter(
                    from_person__tree_id=from_person.tree_id,
                    relationship_type__in=parent_types,
                ).values_list("from_person_id", "to_person_id")

                # Строим словарь смежности: child_id -> [parent_id, ...]
                parents_of = {}
                for parent_id, child_id in all_parent_rels:
                    if child_id not in parents_of:
                        parents_of[child_id] = []
                    parents_of[child_id].append(parent_id)

                # BFS в памяти: ищем всех предков from_person
                # Цикл возникнет, если to_person уже является предком from_person
                visited = set()
                queue = deque([from_person.pk])

                while queue:
                    current_id = queue.popleft()
                    if current_id == to_person.pk:
                        raise ValidationError(
                            f"Невозможно создать связь: это создаст цикл в генеалогическом дереве. "
                            f'"{from_person.full_name_display}" уже является потомком '
                            f'"{to_person.full_name_display}".'
                        )

                    if current_id in visited:
                        continue
                    visited.add(current_id)

                    # Добавляем родителей текущей персоны из словаря (без запросов к БД!)
                    for parent_id in parents_of.get(current_id, []):
                        if parent_id not in visited:
                            queue.append(parent_id)

    def save(self, *args, **kwargs):
        """
        🔒 Гарантирует, что валидация (clean) вызывается при любом способе сохранения,
        включая Relationship.objects.get_or_create() в сервисном слое.
        """
        self.full_clean()  # Вызывает clean() и проверку уникальности
        super().save(*args, **kwargs)
