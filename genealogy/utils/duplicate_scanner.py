"""
Утилита для сканирования дерева на наличие возможных дубликатов.
Использует группировку по имени и скоринг с учётом семейного контекста.
ИСПРАВЛЕНО: Ослаблены отрицательные сигналы для работы с "грязными" данными после импорта.
"""

from collections import defaultdict

from genealogy.models import Person, RelationshipTypeEnum


def get_family_context(person: Person) -> dict:
    """
    Строит 'семейный отпечаток' персоны для быстрого сравнения.
    Возвращает словари с ID родителей и супругов.
    """
    parents = set()
    spouses = set()

    # Входящие связи
    for rel in person.relationships_to.all():
        if rel.relationship_type in [
            RelationshipTypeEnum.BIOLOGICAL_PARENT,
            RelationshipTypeEnum.ADOPTIVE_PARENT,
            RelationshipTypeEnum.STEP_PARENT,
        ]:
            parents.add(rel.from_person_id)
        elif rel.relationship_type == RelationshipTypeEnum.SPOUSE:
            spouses.add(rel.from_person_id)

    # Исходящие связи (супруги)
    for rel in person.relationships_from.all():
        if rel.relationship_type == RelationshipTypeEnum.SPOUSE:
            spouses.add(rel.to_person_id)

    return {
        "parent_ids": parents,
        "spouse_ids": spouses,
    }


def calculate_duplicate_score(p1: Person, p2: Person, ctx1: dict, ctx2: dict) -> tuple[int, list[str]]:
    """
    Вычисляет скоринг для пары персон с учётом полей и семейного контекста.
    Возвращает (score, list_of_matched_reasons).
    """
    score = 0
    reasons = []

    # 1. Базовый скоринг по полям
    if p1.first_name and p2.first_name:
        if p1.first_name.lower() == p2.first_name.lower():
            score += 3
            reasons.append("Совпадает имя")
        elif p1.first_name[0].lower() == p2.first_name[0].lower():
            score += 1

    if p1.last_name and p2.last_name:
        if p1.last_name.lower() == p2.last_name.lower():
            score += 3
            reasons.append("Совпадает фамилия")
        elif p1.last_name[0].lower() == p2.last_name[0].lower():
            score += 1
    elif not p1.last_name and not p2.last_name:
        score += 1
        reasons.append("Обе фамилии отсутствуют")

    if p1.birth_date and p2.birth_date:
        if p1.birth_date == p2.birth_date:
            score += 4
            reasons.append("Совпадает дата рождения")
        elif p1.birth_date.year == p2.birth_date.year:
            score += 1
            reasons.append("Совпадает год рождения")
        else:
            score -= 3  # ← ОСЛАБЛЕНО: было -5
            reasons.append("Разные годы рождения")
    elif not p1.birth_date and not p2.birth_date:
        score += 1
        reasons.append("Обе даты рождения отсутствуют")

    # 2. 🔒 СЕМЕЙНЫЙ КОНТЕКСТ (Ослабленные отрицательные сигналы)
    parents1, parents2 = ctx1["parent_ids"], ctx2["parent_ids"]
    spouses1, spouses2 = ctx1["spouse_ids"], ctx2["spouse_ids"]

    # Проверка родителей
    if parents1 and parents2:
        common_parents = parents1 & parents2
        if common_parents:
            score += 5
            reasons.append(f"Общие родители ({len(common_parents)})")
        else:
            # ← ОСЛАБЛЕНО: было -10, стало -3
            # Это позволяет находить дубликаты даже если их родители в базе записаны по-разному
            score -= 3
            reasons.append("Разные родители (возможно, разные записи)")
    # Если у одного есть родители, а у другого нет — НЕ штрафуем

    # Проверка супругов
    if spouses1 and spouses2:
        common_spouses = spouses1 & spouses2
        if common_spouses:
            score += 4
            reasons.append("Общие супруги")
        else:
            # ← ОСЛАБЛЕНО: было -8, стало -2
            score -= 2
            reasons.append("Разные супруги (возможно, разные записи)")

    return score, reasons


def scan_tree_for_duplicates(tree) -> list[dict]:
    """
    Сканирует всё дерево и возвращает список групп возможных дубликатов.
    """
    # Загружаем всех персон дерева с предзагрузкой связей
    persons = Person.objects.filter(tree=tree).prefetch_related(
        "relationships_to__from_person", "relationships_from__to_person"
    )

    # Группируем по нормализованному ключу: first_name + last_name (в нижнем регистре)
    groups = defaultdict(list)
    for p in persons:
        key = f"{(p.first_name or '').strip().lower()}_{(p.last_name or '').strip().lower()}"
        # Игнорируем совсем пустые ключи
        if key.strip("_"):
            groups[key].append(p)

    duplicate_groups = []

    # Сравниваем персон внутри каждой группы
    for key, group in groups.items():
        if len(group) < 2:
            continue

        group_duplicates = []
        # Сравниваем все пары в группе
        for i in range(len(group)):
            for j in range(i + 1, len(group)):
                p1, p2 = group[i], group[j]

                ctx1 = get_family_context(p1)
                ctx2 = get_family_context(p2)

                score, reasons = calculate_duplicate_score(p1, p2, ctx1, ctx2)

                # Порог срабатывания: 6 и выше
                if score >= 6:
                    group_duplicates.append(
                        {
                            "person1": p1,
                            "person2": p2,
                            "score": score,
                            "reasons": reasons,
                        }
                    )

        if group_duplicates:
            # Сортируем пары внутри группы по убыванию скора
            group_duplicates.sort(key=lambda x: x["score"], reverse=True)
            duplicate_groups.append(
                {
                    "key": key,
                    "pairs": group_duplicates,
                }
            )

    # Сортируем группы по максимальному скору внутри них
    duplicate_groups.sort(key=lambda x: max(p["score"] for p in x["pairs"]), reverse=True)

    return duplicate_groups
