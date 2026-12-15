"""
View для импорта GEDCOM-файлов.
"""

import os
import tempfile

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import ValidationError
from django.db import transaction
from django.shortcuts import redirect, render
from django.utils import timezone
from django.views import View

from genealogy.forms.export_import_forms import GedcomImportForm
from genealogy.models import (
    CollaboratorRoleEnum,
    GenderEnum,
    Person,
    Relationship,
    RelationshipTypeEnum,
    Tree,
    TreeCollaborator,
)
from genealogy.utils.duplicates import find_duplicates
from genealogy.utils.gedcom_parser import parse_gedcom_file


class GedcomImportView(LoginRequiredMixin, View):
    """View для загрузки и импорта GEDCOM-файла."""

    template_name = "genealogy/gedcom_import.html"

    def get(self, request):
        # 🔥 Передаем request.user, чтобы форма заполнила список доступных деревьев
        form = GedcomImportForm(user=request.user)
        return render(request, self.template_name, {"form": form})

    def post(self, request):
        # Передаем request.user для валидации и фильтрации деревьев
        form = GedcomImportForm(request.POST, request.FILES, user=request.user)

        if not form.is_valid():
            return render(request, self.template_name, {"form": form})

        gedcom_file = form.cleaned_data["gedcom_file"]
        import_mode = form.cleaned_data["import_mode"]
        target_tree = form.cleaned_data.get("target_tree")
        custom_tree_name = form.cleaned_data.get("tree_name", "").strip()

        # 🔒 ЛИМИТ РАЗМЕРА GEDCOM (20 МБ) для защиты от исчерпания памяти
        MAX_GEDCOM_SIZE = 20 * 1024 * 1024
        if gedcom_file.size > MAX_GEDCOM_SIZE:
            messages.error(request, f"Файл слишком большой. Максимальный размер: {MAX_GEDCOM_SIZE // (1024 * 1024)} МБ")
            return render(request, self.template_name, {"form": form})

        # Проверяем расширение файла
        if not gedcom_file.name.lower().endswith((".ged", ".gedcom")):
            messages.error(request, "Пожалуйста, выберите файл в формате .ged или .gedcom")
            return render(request, self.template_name, {"form": form})

        # Сохраняем файл во временное хранилище
        with tempfile.NamedTemporaryFile(delete=False, suffix=".ged") as tmp_file:
            for chunk in gedcom_file.chunks():
                tmp_file.write(chunk)
            tmp_path = tmp_file.name

        try:
            # Парсим GEDCOM
            parsed_data = parse_gedcom_file(tmp_path)

            if not parsed_data["persons"]:
                error_msg = "В файле не найдено ни одной персоны."
                if parsed_data["errors"]:
                    error_msg += f" Ошибки парсинга: {'; '.join(parsed_data['errors'][:3])}"
                messages.error(request, error_msg)
                return render(request, self.template_name, {"form": form})

            # === ЛОГИКА ВЫБОРА ДЕРЕВА ===
            if import_mode == "merge" and target_tree:
                tree = target_tree
                tree_name = tree.name
            else:
                # Создаём новое дерево
                tree_name = custom_tree_name
                if not tree_name:
                    timestamp = timezone.now().strftime("%Y%m%d_%H%M%S")
                    tree_name = f"Импорт из GEDCOM ({gedcom_file.name})_{timestamp}"

                # Защита от дубликатов имени
                if Tree.objects.filter(name=tree_name).exists():
                    counter = 1
                    base_name = tree_name
                    while Tree.objects.filter(name=f"{base_name}_{counter}").exists():
                        counter += 1
                    tree_name = f"{base_name}_{counter}"

                tree = Tree.objects.create(name=tree_name, description=f"Импортировано из файла {gedcom_file.name}")
                TreeCollaborator.objects.create(
                    tree=tree, user=request.user, role=CollaboratorRoleEnum.OWNER, can_invite=True
                )

            # Импортируем данные
            result = self._import_data(tree, parsed_data)

            # 🔒 НОВОЕ: Сохраняем детальный лог в сессию для страницы отчёта
            request.session["gedcom_import_report"] = result["import_log"]
            request.session["gedcom_import_stats"] = {
                "persons_created": result["persons_created"],
                "relationships_created": result["relationships_created"],
                "duplicates_skipped": result["duplicates_skipped"],
                "relationships_skipped": result["relationships_skipped"],
            }

            messages.success(
                request,
                f"✅ Импорт завершён! Создано: {result['persons_created']} персон, "
                f"{result['relationships_created']} связей. Пропущено дубликатов: {result['duplicates_skipped']}.",
            )

            if result["warnings"]:
                for warning in result["warnings"][:5]:
                    messages.warning(request, warning)

            # 🔒 НОВОЕ: Перенаправляем на страницу детального отчёта вместо tree_detail
            return redirect("genealogy:gedcom_import_result", tree_pk=tree.pk)

        except Exception as e:
            messages.error(request, f"Ошибка при импорте: {e!s}")
            return render(request, self.template_name, {"form": form})

        finally:
            if os.path.exists(tmp_path):
                os.unlink(tmp_path)

    @transaction.atomic
    def _import_data(self, tree: Tree, parsed_data: dict) -> dict:
        """
        Импортирует распарсенные данные в базу данных.
        Возвращает статистику и детальный лог импорта.
        """
        persons_created = 0
        relationships_created = 0
        duplicates_skipped = 0
        skipped_relationships = 0
        warnings = []

        # 🔒 НОВОЕ: Детальный лог для отчёта
        import_log = {
            "created": [],
            "duplicates": [],
        }

        # Маппинг: GEDCOM ID -> Django Person ID
        gedcom_to_person = {}

        # === 1. Создаём персон ===
        for person_data in parsed_data["persons"]:
            fam_context = None
            for fam in parsed_data["families"]:
                if (
                    fam["husband_gedcom_id"] == person_data["gedcom_id"]
                    or fam["wife_gedcom_id"] == person_data["gedcom_id"]
                ):
                    fam_context = {
                        "husband_id": fam["husband_gedcom_id"],
                        "wife_id": fam["wife_gedcom_id"],
                        "children_parent_ids": fam["children_gedcom_ids"],
                    }
                    break

            existing = self._find_duplicate(
                tree,
                person_data["first_name"],
                person_data["last_name"],
                person_data["middle_name"],
                person_data["birth_date"],
                person_data.get("maiden_name", ""),
                family_context=fam_context,
            )

            imported_name = f"{person_data['first_name']} {person_data.get('last_name', '')}".strip()

            if existing:
                gedcom_to_person[person_data["gedcom_id"]] = existing.pk
                duplicates_skipped += 1
                # 🔒 НОВОЕ: Записываем в лог пропущенного дубликата
                import_log["duplicates"].append(
                    {
                        "gedcom_id": person_data["gedcom_id"],
                        "imported_name": imported_name,
                        "existing_name": existing.full_name_display,
                        "existing_pk": existing.pk,
                    }
                )
                continue

            # Определяем пол
            gender_map = {"M": GenderEnum.MALE, "F": GenderEnum.FEMALE, "U": GenderEnum.UNKNOWN}
            gender = gender_map.get(person_data["gender"], GenderEnum.UNKNOWN)

            # Создаём персону
            person = Person.objects.create(
                tree=tree,
                first_name=person_data["first_name"],
                last_name=person_data["last_name"],
                middle_name=person_data["middle_name"],
                maiden_name=person_data.get("maiden_name", ""),
                gender=gender,
                birth_date=person_data["birth_date"],
                is_birth_date_approx=person_data.get("birth_date_approx", False),
                birth_place=person_data["birth_place"],
                death_date=person_data["death_date"],
                is_death_date_approx=person_data.get("death_date_approx", False),
                death_place=person_data["death_place"],
                burial_place=person_data["burial_place"],
                notes=person_data["notes"],
            )

            gedcom_to_person[person_data["gedcom_id"]] = person.pk
            persons_created += 1
            # 🔒 НОВОЕ: Записываем в лог созданную персону
            import_log["created"].append(
                {
                    "gedcom_id": person_data["gedcom_id"],
                    "name": person.full_name_display,
                    "pk": person.pk,
                }
            )

        # === 2. Создаём связи ===
        for family_data in parsed_data["families"]:
            husband_id = gedcom_to_person.get(family_data["husband_gedcom_id"])
            wife_id = gedcom_to_person.get(family_data["wife_gedcom_id"])

            if (
                husband_id
                and wife_id
                and husband_id != wife_id
                and not Relationship.objects.filter(
                    from_person_id=husband_id, to_person_id=wife_id, relationship_type=RelationshipTypeEnum.SPOUSE
                ).exists()
            ):
                try:
                    Relationship.objects.create(
                        from_person_id=husband_id,
                        to_person_id=wife_id,
                        relationship_type=RelationshipTypeEnum.SPOUSE,
                        start_date=family_data["marriage_date"],
                    )
                    relationships_created += 1
                except ValidationError:
                    skipped_relationships += 1

            children_ids = [
                gedcom_to_person.get(cid) for cid in family_data["children_gedcom_ids"] if gedcom_to_person.get(cid)
            ]

            for child_id in children_ids:
                if (
                    husband_id
                    and husband_id != child_id
                    and not Relationship.objects.filter(
                        from_person_id=husband_id,
                        to_person_id=child_id,
                        relationship_type=RelationshipTypeEnum.BIOLOGICAL_PARENT,
                    ).exists()
                ):
                    try:
                        Relationship.objects.create(
                            from_person_id=husband_id,
                            to_person_id=child_id,
                            relationship_type=RelationshipTypeEnum.BIOLOGICAL_PARENT,
                        )
                        relationships_created += 1
                    except ValidationError:
                        skipped_relationships += 1

                if (
                    wife_id
                    and wife_id != child_id
                    and not Relationship.objects.filter(
                        from_person_id=wife_id,
                        to_person_id=child_id,
                        relationship_type=RelationshipTypeEnum.BIOLOGICAL_PARENT,
                    ).exists()
                ):
                    try:
                        Relationship.objects.create(
                            from_person_id=wife_id,
                            to_person_id=child_id,
                            relationship_type=RelationshipTypeEnum.BIOLOGICAL_PARENT,
                        )
                        relationships_created += 1
                    except ValidationError:
                        skipped_relationships += 1

        return {
            "persons_created": persons_created,
            "relationships_created": relationships_created,
            "duplicates_skipped": duplicates_skipped,
            "relationships_skipped": skipped_relationships,
            "warnings": warnings,
            "import_log": import_log,  # 🔒 НОВОЕ: Возвращаем детальный лог
        }

    def _find_duplicate(
        self,
        tree: Tree,
        first_name: str,
        last_name: str,
        middle_name: str,
        birth_date: str,
        maiden_name: str = "",
        family_context: dict | None = None,
    ) -> Person | None:
        """
        Ищет дубликаты с использованием унифицированного алгоритма.
        Для GEDCOM-импорта проверка связей не используется (GEDCOM ID ≠ Django ID).
        """
        # 🔒 ИСПРАВЛЕНИЕ: Ищем дубликаты даже для персон без фамилии (по имени + дате рождения)
        if not first_name:
            return None

        # 🔒 УПРОЩЕНИЕ: Не передаём incoming_relations для GEDCOM,
        # так как GEDCOM ID (строки) не совпадают с Django ID (числа)
        duplicates_with_scores = find_duplicates(
            tree=tree,
            first_name=first_name,
            last_name=last_name or "",
            middle_name=middle_name or "",
            birth_date=birth_date,  # Строка из парсера или None
            birth_place="",
            incoming_relations=None,  # ← КЛЮЧЕВОЕ ИЗМЕНЕНИЕ: отключаем проверку связей
        )

        # Возвращаем самый вероятный дубликат (с наивысшим скором), если он есть
        if duplicates_with_scores:
            return duplicates_with_scores[0][0]

        return None


class GedcomImportResultView(LoginRequiredMixin, View):
    """View для отображения детального отчёта об импорте GEDCOM."""

    template_name = "genealogy/gedcom_import_result.html"

    def get(self, request, tree_pk):
        # Извлекаем данные из сессии и сразу удаляем их, чтобы не засорять память
        report = request.session.pop("gedcom_import_report", None)
        stats = request.session.pop("gedcom_import_stats", None)

        # Если данных в сессии нет (например, пользователь обновил страницу),
        # просто перенаправляем его в дерево
        if not report or not stats:
            return redirect("genealogy:tree_detail", pk=tree_pk)

        return render(
            request,
            self.template_name,
            {
                "tree_pk": tree_pk,
                "stats": stats,
                "report": report,
            },
        )
