"""
Views для инструмента поиска и объединения дубликатов.
"""

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.shortcuts import get_object_or_404, redirect, render
from django.views import View

from genealogy.models import Person, Tree
from genealogy.utils.duplicate_merger import merge_persons
from genealogy.utils.duplicate_scanner import scan_tree_for_duplicates


class DuplicateReviewView(LoginRequiredMixin, View):
    """
    View для отображения результатов сканирования дерева на дубликаты.
    Запускает сканер и показывает список найденных пар с возможностью объединить или игнорировать.
    """

    template_name = "genealogy/duplicate_review.html"

    def get(self, request, tree_pk):
        tree = get_object_or_404(Tree, pk=tree_pk)

        # 🔒 Проверка прав: только владельцы и редакторы могут запускать сканирование
        if not tree.user_can_edit(request.user):
            messages.error(request, "У вас нет прав для запуска сканирования этого дерева.")
            return redirect("genealogy:tree_detail", pk=tree_pk)

        # Запускаем сканер
        duplicate_groups = scan_tree_for_duplicates(tree)

        # Подсчитываем общее количество пар
        total_pairs = sum(len(group["pairs"]) for group in duplicate_groups)

        return render(
            request,
            self.template_name,
            {
                "tree": tree,
                "duplicate_groups": duplicate_groups,
                "total_groups": len(duplicate_groups),
                "total_pairs": total_pairs,
            },
        )


class DuplicateMergeView(LoginRequiredMixin, View):
    """
    View для выполнения слияния двух персон.
    Принимает POST-запрос с main_pk и duplicate_pk.
    """

    def post(self, request, tree_pk):
        tree = get_object_or_404(Tree, pk=tree_pk)

        if not tree.user_can_edit(request.user):
            messages.error(request, "У вас нет прав для изменения этого дерева.")
            return redirect("genealogy:duplicate_review", tree_pk=tree_pk)

        main_pk = request.POST.get("main_pk")
        duplicate_pk = request.POST.get("duplicate_pk")

        if not main_pk or not duplicate_pk:
            messages.error(request, "Некорректные данные для слияния.")
            return redirect("genealogy:duplicate_review", tree_pk=tree_pk)

        try:
            main_person = get_object_or_404(Person, pk=main_pk, tree=tree)
            duplicate_person = get_object_or_404(Person, pk=duplicate_pk, tree=tree)

            # Выполняем слияние
            result = merge_persons(main_person, duplicate_person, request.user)

            messages.success(
                request,
                f"✅ Успешно объединено: '{result['duplicate_name']}' → '{main_person.full_name_display}'. "
                f"Перенесено связей: {result['merged_relationships']}, событий: {result['merged_events']}.",
            )

        except Person.DoesNotExist:
            messages.error(request, "Одна из персон не найдена.")
        except Exception as e:
            messages.error(request, f"Ошибка при слиянии: {e}")

        # Перенаправляем обратно на страницу проверки, чтобы обновить список
        return redirect("genealogy:duplicate_review", tree_pk=tree_pk)
