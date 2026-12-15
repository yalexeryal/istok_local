"""
Унифицированный модуль поиска дубликатов персон.
Использует скоринг по полям + проверку родственных связей как отрицательный/положительный сигнал.
"""

from django.db.models import Prefetch, Q

from genealogy.models import Person, Relationship, RelationshipTypeEnum


def find_duplicates(
    tree,
    first_name: str,
    last_name: str = "",
    middle_name: str = "",
    birth_date=None,
    birth_place: str = "",
    exclude_pk: int | None = None,
    incoming_relations: dict | None = None,
) -> list[tuple]:
    """
    Ищет потенциальные дубликаты в дереве.

    :param tree: Дерево для поиска
    :param first_name: Имя (обязательно для базового фильтра)
    :param last_name: Фамилия
    :param middle_name: Отчество
    :param birth_date: Дата рождения (объект date)
    :param birth_place: Место рождения
    :param exclude_pk: ID персоны для исключения (при редактировании)
    :param incoming_relations: dict с ключами 'father_id', 'mother_id', 'spouse_ids' (опционально)
    :return: list of tuples (Person, score, matched_fields)
    """
    if not first_name:
        return []

    # Базовый фильтр: только персоны с таким же именем в этом дереве
    candidates = Person.objects.filter(tree=tree, first_name__iexact=first_name)
    if exclude_pk:
        candidates = candidates.exclude(pk=exclude_pk)

    # Исключаем совсем пустые записи (мусор)
    candidates = candidates.exclude(Q(first_name="") & Q(last_name=""))

    # 🔒 ОПТИМИЗАЦИЯ: Предзагружаем родителей и супругов кандидатов, чтобы избежать N+1 запросов в цикле
    candidates = candidates.prefetch_related(
        Prefetch(
            "relationships_to",
            queryset=Relationship.objects.filter(
                relationship_type__in=[
                    RelationshipTypeEnum.BIOLOGICAL_PARENT,
                    RelationshipTypeEnum.ADOPTIVE_PARENT,
                    RelationshipTypeEnum.STEP_PARENT,
                ]
            ).select_related("from_person"),
            to_attr="_prefetched_parents",
        ),
        Prefetch(
            "relationships_from",
            queryset=Relationship.objects.filter(relationship_type=RelationshipTypeEnum.SPOUSE).select_related(
                "to_person"
            ),
            to_attr="_prefetched_spouses_from",
        ),
        Prefetch(
            "relationships_to",
            queryset=Relationship.objects.filter(relationship_type=RelationshipTypeEnum.SPOUSE).select_related(
                "from_person"
            ),
            to_attr="_prefetched_spouses_to",
        ),
    )

    duplicates = []

    for person in candidates:
        score = 0
        matched_fields = []

        # 1. Имя
        if person.first_name and first_name:
            if person.first_name.lower() == first_name.lower():
                score += 3
                matched_fields.append("first_name")
            elif person.first_name[0].lower() == first_name[0].lower():
                score += 1

        # 2. Фамилия
        if person.last_name and last_name:
            if person.last_name.lower() == last_name.lower():
                score += 3
                matched_fields.append("last_name")
            elif person.last_name[0].lower() == last_name[0].lower():
                score += 1
        elif not person.last_name and not last_name:
            score += 1  # 🔒 НОВОЕ: Совпадение пустых фамилий (важно для неполных записей)
            matched_fields.append("last_name_empty")

        # 3. Отчество
        if person.middle_name and middle_name:
            if person.middle_name.lower() == middle_name.lower():
                score += 2
                matched_fields.append("middle_name")
            elif person.middle_name[0].lower() == middle_name[0].lower():
                score += 1
        elif not person.middle_name and not middle_name:
            score += 1  # 🔒 НОВОЕ: Совпадение пустых отчеств
            matched_fields.append("middle_name_empty")

        # 4. Дата рождения
        if person.birth_date and birth_date:
            p_bd_str = (
                person.birth_date.strftime("%Y-%m-%d")
                if hasattr(person.birth_date, "strftime")
                else str(person.birth_date)
            )
            bd_str = birth_date.strftime("%Y-%m-%d") if hasattr(birth_date, "strftime") else str(birth_date)

            if p_bd_str == bd_str:
                score += 4
                matched_fields.append("birth_date_exact")
            else:
                try:
                    p_year = int(p_bd_str[:4])
                    b_year = int(bd_str[:4])
                    if p_year == b_year:
                        score += 1
                        matched_fields.append("birth_date_year")
                    else:
                        score -= 5
                except (ValueError, IndexError):
                    score -= 5
        elif not person.birth_date and not birth_date:
            score += 1  # Уже было, но теперь работает в связке с пустыми фамилией/отчеством
            matched_fields.append("birth_date_empty")

        # 5. Место рождения
        if person.birth_place and birth_place:
            if person.birth_place.lower() == birth_place.lower():
                score += 2
                matched_fields.append("birth_place")
            elif any(word.lower() in person.birth_place.lower() for word in birth_place.split() if len(word) > 3):
                score += 1
                matched_fields.append("birth_place_partial")

        # 6. 🔒 ПРОВЕРКА СВЯЗЕЙ (Отрицательный и положительный сигнал)
        if incoming_relations:
            # Собираем родителей кандидата из предзагруженных данных
            cand_father_id = None
            cand_mother_id = None
            for rel in getattr(person, "_prefetched_parents", []):
                if rel.from_person.gender == "male":
                    cand_father_id = rel.from_person.pk
                elif rel.from_person.gender == "female":
                    cand_mother_id = rel.from_person.pk

            inc_father_id = incoming_relations.get("father_id")
            inc_mother_id = incoming_relations.get("mother_id")

            # Проверка отца
            if inc_father_id and cand_father_id:
                if inc_father_id == cand_father_id:
                    score += 5
                    matched_fields.append("same_father")
                else:
                    score -= 10  # РАЗНЫЕ отцы = разные люди! (Сильный отрицательный сигнал)
                    matched_fields.append("different_father")

            # Проверка матери
            if inc_mother_id and cand_mother_id:
                if inc_mother_id == cand_mother_id:
                    score += 5
                    matched_fields.append("same_mother")
                else:
                    score -= 10  # РАЗНЫЕ матери = разные люди!
                    matched_fields.append("different_mother")

            # Проверка супругов
            inc_spouse_ids = set(incoming_relations.get("spouse_ids", []))
            if inc_spouse_ids:
                cand_spouse_ids = set()
                for rel in getattr(person, "_prefetched_spouses_from", []):
                    cand_spouse_ids.add(rel.to_person.pk)
                for rel in getattr(person, "_prefetched_spouses_to", []):
                    cand_spouse_ids.add(rel.from_person.pk)

                if inc_spouse_ids & cand_spouse_ids:
                    score += 4
                    matched_fields.append("same_spouse")
                elif cand_spouse_ids:  # Если у обоих есть супруги, но они разные
                    score -= 8
                    matched_fields.append("different_spouses")

        # Порог срабатывания (6 баллов)
        if score >= 6:
            duplicates.append((person, score, matched_fields))

    # Сортируем по убыванию скора (самые вероятные дубликаты в начале)
    duplicates.sort(key=lambda x: x[1], reverse=True)
    return duplicates
