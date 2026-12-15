"""
Утилита для безопасного слияния дубликатов персон (merge_subgraph).
Реализует перепривязку графа, защиту от дублей связей и двунаправленное обогащение данных.
"""

from django.core.exceptions import ValidationError
from django.db import transaction

from genealogy.models import LifeEvent, Person, PersonPhoto, Relationship


def merge_persons(main_person: Person, duplicate_person: Person, user) -> dict:
    """
    Безопасно объединяет duplicate_person в main_person.
    Возвращает словарь с результатами операции.
    """
    if main_person.tree != duplicate_person.tree:
        raise ValidationError("Нельзя объединять персоны из разных деревьев.")

    if main_person.pk == duplicate_person.pk:
        raise ValidationError("Нельзя объединить персону саму с собой.")

    with transaction.atomic():
        merged_relationships = 0
        merged_events = 0
        merged_photos = 0

        # 1. ПЕРЕПРИВЯЗКА СВЯЗЕЙ (Исправленная, безопасная логика)
        # Используем list(), чтобы избежать ошибок при удалении элементов из queryset во время итерации

        # Исходящие связи дубликата (где он был "от кого", например, он был отцом)
        for rel in list(Relationship.objects.filter(from_person=duplicate_person)):
            # Проверяем, есть ли УЖЕ такая связь у основной персоны
            exists = Relationship.objects.filter(
                from_person=main_person, to_person=rel.to_person, relationship_type=rel.relationship_type
            ).exists()

            if not exists:
                # Создаем новую связь только если её нет
                Relationship.objects.create(
                    from_person=main_person,
                    to_person=rel.to_person,
                    relationship_type=rel.relationship_type,
                    start_date=rel.start_date,
                    end_date=rel.end_date,
                    is_current=rel.is_current,
                    description=rel.description,
                )
            # В любом случае удаляем старую связь дубликата
            rel.delete()
            merged_relationships += 1

        # Входящие связи дубликата (где он был "к кому", например, он был сыном)
        for rel in list(Relationship.objects.filter(to_person=duplicate_person)):
            exists = Relationship.objects.filter(
                from_person=rel.from_person, to_person=main_person, relationship_type=rel.relationship_type
            ).exists()

            if not exists:
                Relationship.objects.create(
                    from_person=rel.from_person,
                    to_person=main_person,
                    relationship_type=rel.relationship_type,
                    start_date=rel.start_date,
                    end_date=rel.end_date,
                    is_current=rel.is_current,
                    description=rel.description,
                )
            rel.delete()
            merged_relationships += 1

        # 2. ПЕРЕНОС СОБЫТИЙ ЖИЗНИ
        events_count = LifeEvent.objects.filter(person=duplicate_person).update(person=main_person)
        merged_events += events_count

        # 3. ПЕРЕНОС ФОТОГРАФИЙ
        photos_count = PersonPhoto.objects.filter(person=duplicate_person).update(person=main_person)
        merged_photos += photos_count

        # 4. ДВУНАПРАВЛЕННОЕ ОБОГАЩЕНИЕ ДАННЫХ
        fields_to_enrich = [
            "middle_name",
            "maiden_name",
            "birth_date",
            "is_birth_date_approx",
            "death_date",
            "is_death_date_approx",
            "birth_place",
            "death_place",
            "burial_place",
            "culture",
            "notes",
            "photo",
        ]

        enriched_fields = []
        for field in fields_to_enrich:
            main_val = getattr(main_person, field)
            dup_val = getattr(duplicate_person, field)

            if not main_val and dup_val:
                setattr(main_person, field, dup_val)
                enriched_fields.append(field)
            elif field == "photo" and not main_person.photo and duplicate_person.photo:
                main_person.photo = duplicate_person.photo
                enriched_fields.append(field)

        if enriched_fields:
            main_person.save(update_fields=enriched_fields)

        # 5. АУДИТ
        try:
            from genealogy.models import AuditLog

            AuditLog.objects.create(
                user=user,
                action="MERGE_PERSON",
                target_model="Person",
                target_id=main_person.pk,
                details=f"Объединена с дубликатом ID {duplicate_person.pk} ({duplicate_person.full_name_display}). Перенесено связей: {merged_relationships}, событий: {merged_events}, фото: {merged_photos}. Обогащены поля: {', '.join(enriched_fields) or 'нет'}",
            )
        except Exception:
            pass

        # 6. УДАЛЕНИЕ ДУБЛИКАТА
        duplicate_name = duplicate_person.full_name_display
        duplicate_pk = duplicate_person.pk
        duplicate_person.delete()

        return {
            "success": True,
            "main_pk": main_person.pk,
            "duplicate_pk": duplicate_pk,
            "duplicate_name": duplicate_name,
            "merged_relationships": merged_relationships,
            "merged_events": merged_events,
            "merged_photos": merged_photos,
            "enriched_fields": enriched_fields,
        }
