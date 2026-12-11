"""
Утилиты для применения настроек приватности.
"""

from genealogy.models import CollaboratorRoleEnum, TreeCollaborator


def apply_privacy_filters(person_data: dict, viewer, tree) -> dict:
    """
    Применяет настройки приватности владельца дерева к данным персоны.
    Если просмотрщик является редактором или владельцем, данные возвращаются без изменений.
    """
    # Редакторы и суперпользователи видят всё
    if viewer.is_superuser or tree.user_can_edit(viewer):
        return person_data

    # Получаем настройки приватности владельца дерева
    try:
        owner_collab = (
            TreeCollaborator.objects.filter(tree=tree, role=CollaboratorRoleEnum.OWNER)
            .select_related("user__privacy_settings")
            .first()
        )

        if not owner_collab or not hasattr(owner_collab.user, "privacy_settings"):
            return person_data

        settings = owner_collab.user.privacy_settings
    except Exception:
        return person_data  # Fallback: если что-то пошло не так, не ломаем интерфейс

    data = person_data.copy()

    if settings.hide_photos:
        data["photo_url"] = None
        if "gallery" in data:
            data["gallery"] = []

    if settings.hide_notes:
        data["notes"] = None

    if settings.hide_birth_date and data.get("birth_date"):
        data["birth_date"] = None
        data["is_birth_date_approx"] = False

    if settings.hide_death_date:
        data["death_date"] = None
        data["is_death_date_approx"] = False

    if settings.hide_birth_place:
        data["birth_place"] = None

    if settings.hide_death_place:
        data["death_place"] = None

    return data
