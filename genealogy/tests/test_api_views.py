"""
Тесты для API views (api_views.py) и утилиты приватности (privacy.py).
Покрывают TreeHierarchyAPI, TreeAncestorsAPI, UpcomingEventsAPI, TreeStatisticsAPI
и helper apply_privacy_filters.
"""

from datetime import date, timedelta

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from genealogy.models import (
    CollaboratorRoleEnum,
    Person,
    PrivacySettings,
    Relationship,
    RelationshipTypeEnum,
    Tree,
    TreeCollaborator,
)
from genealogy.utils.privacy import apply_privacy_filters


class APIAccessControlTest(TestCase):
    """Тесты контроля доступа для всех API endpoints."""

    def setUp(self) -> None:
        """Создаём пользователей и дерево для тестов доступа."""
        self.owner = User.objects.create_user(username="owner", password="pass123")
        self.viewer = User.objects.create_user(username="viewer", password="pass123")
        self.outsider = User.objects.create_user(username="outsider", password="pass123")

        self.tree = Tree.objects.create(name="Тестовое дерево")
        TreeCollaborator.objects.create(tree=self.tree, user=self.owner, role=CollaboratorRoleEnum.OWNER)
        TreeCollaborator.objects.create(tree=self.tree, user=self.viewer, role=CollaboratorRoleEnum.VIEWER)

        # Создаём тестовую персону
        self.person = Person.objects.create(
            tree=self.tree,
            first_name="Тест",
            last_name="Тестов",
            gender="male",
            birth_date=date(1990, 1, 1),
        )

    def test_hierarchy_api_requires_login(self) -> None:
        """TreeHierarchyAPI требует авторизации (редирект на логин)."""
        url = reverse("genealogy:tree_hierarchy_api", kwargs={"tree_pk": self.tree.pk})
        response = self.client.get(url)
        # LoginRequiredMixin возвращает 302 редирект на страницу логина
        self.assertEqual(response.status_code, 302)
        self.assertIn("/accounts/login/", response.url)

    def test_hierarchy_api_forbidden_for_outsider(self) -> None:
        """TreeHierarchyAPI возвращает 403 для пользователя без доступа к дереву."""
        self.client.login(username="outsider", password="pass123")
        url = reverse("genealogy:tree_hierarchy_api", kwargs={"tree_pk": self.tree.pk})
        response = self.client.get(url)
        self.assertEqual(response.status_code, 403)

    def test_ancestors_api_requires_login(self) -> None:
        """TreeAncestorsAPI требует авторизации (редирект на логин)."""
        url = reverse("genealogy:tree_ancestors_api", kwargs={"tree_pk": self.tree.pk})
        response = self.client.get(url)
        self.assertEqual(response.status_code, 302)
        self.assertIn("/accounts/login/", response.url)

    def test_upcoming_events_api_requires_login(self) -> None:
        """UpcomingEventsAPI требует авторизации (редирект на логин)."""
        url = reverse("genealogy:api_upcoming_events", kwargs={"tree_pk": self.tree.pk})
        response = self.client.get(url)
        self.assertEqual(response.status_code, 302)
        self.assertIn("/accounts/login/", response.url)

    def test_statistics_api_requires_login(self) -> None:
        """TreeStatisticsAPI требует авторизации (редирект на логин)."""
        url = reverse("genealogy:api_tree_statistics", kwargs={"tree_pk": self.tree.pk})
        response = self.client.get(url)
        self.assertEqual(response.status_code, 302)
        self.assertIn("/accounts/login/", response.url)


class TreeHierarchyAPITest(TestCase):
    """Тесты TreeHierarchyAPI."""

    def setUp(self) -> None:
        """Создаём структуру дерева для тестов."""
        self.user = User.objects.create_user(username="testuser", password="pass123")
        self.tree = Tree.objects.create(name="Тестовое дерево")
        TreeCollaborator.objects.create(tree=self.tree, user=self.user, role=CollaboratorRoleEnum.OWNER)

        # Создаём персон
        self.p1_father = Person.objects.create(tree=self.tree, first_name="Отец", last_name="Иванов", gender="male")
        self.p2_mother = Person.objects.create(tree=self.tree, first_name="Мать", last_name="Иванова", gender="female")
        self.p3_child = Person.objects.create(tree=self.tree, first_name="Ребёнок", last_name="Иванов", gender="male")

        # Создаём связи
        Relationship.objects.create(
            from_person=self.p1_father,
            to_person=self.p3_child,
            relationship_type=RelationshipTypeEnum.BIOLOGICAL_PARENT,
        )
        Relationship.objects.create(
            from_person=self.p2_mother,
            to_person=self.p3_child,
            relationship_type=RelationshipTypeEnum.BIOLOGICAL_PARENT,
        )
        Relationship.objects.create(
            from_person=self.p1_father,
            to_person=self.p2_mother,
            relationship_type=RelationshipTypeEnum.SPOUSE,
        )

    def test_hierarchy_api_returns_nodes_and_links(self) -> None:
        """TreeHierarchyAPI возвращает корректные nodes и links."""
        self.client.login(username="testuser", password="pass123")
        url = reverse("genealogy:tree_hierarchy_api", kwargs={"tree_pk": self.tree.pk})
        response = self.client.get(url)

        self.assertEqual(response.status_code, 200)
        data = response.json()

        self.assertIn("center_person", data)
        self.assertIn("nodes", data)
        self.assertIn("links", data)

        # Проверяем, что все персоны возвращены
        self.assertEqual(len(data["nodes"]), 3)
        # Проверяем, что все связи возвращены
        self.assertEqual(len(data["links"]), 3)

    def test_hierarchy_api_with_scope_all(self) -> None:
        """TreeHierarchyAPI с scope=all возвращает всех персон."""
        self.client.login(username="testuser", password="pass123")
        url = reverse("genealogy:tree_hierarchy_api", kwargs={"tree_pk": self.tree.pk})
        response = self.client.get(url, {"scope": "all"})

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(len(data["nodes"]), 3)

    def test_hierarchy_api_with_scope_blood_only(self) -> None:
        """TreeHierarchyAPI с scope=blood_only возвращает только кровных родственников."""
        self.client.login(username="testuser", password="pass123")
        url = reverse("genealogy:tree_hierarchy_api", kwargs={"tree_pk": self.tree.pk})
        response = self.client.get(url, {"scope": "blood_only", "center_person": self.p3_child.pk})

        self.assertEqual(response.status_code, 200)
        data = response.json()

        # Должны быть: Ребёнок, Отец, Мать (все кровные)
        node_ids = {int(node["id"]) for node in data["nodes"]}
        self.assertIn(self.p1_father.pk, node_ids)
        self.assertIn(self.p2_mother.pk, node_ids)
        self.assertIn(self.p3_child.pk, node_ids)

    def test_hierarchy_api_invalid_center_person(self) -> None:
        """TreeHierarchyAPI возвращает 400 при некорректном center_person."""
        self.client.login(username="testuser", password="pass123")
        url = reverse("genealogy:tree_hierarchy_api", kwargs={"tree_pk": self.tree.pk})
        response = self.client.get(url, {"center_person": "invalid"})

        self.assertEqual(response.status_code, 400)


class TreeAncestorsAPITest(TestCase):
    """Тесты TreeAncestorsAPI."""

    def setUp(self) -> None:
        """Создаём структуру с несколькими поколениями."""
        self.user = User.objects.create_user(username="testuser", password="pass123")
        self.tree = Tree.objects.create(name="Тестовое дерево")
        TreeCollaborator.objects.create(tree=self.tree, user=self.user, role=CollaboratorRoleEnum.OWNER)

        # Создаём 3 поколения
        self.p1_grandfather = Person.objects.create(
            tree=self.tree, first_name="Дедушка", last_name="Иванов", gender="male"
        )
        self.p2_father = Person.objects.create(tree=self.tree, first_name="Отец", last_name="Иванов", gender="male")
        self.p3_child = Person.objects.create(tree=self.tree, first_name="Ребёнок", last_name="Иванов", gender="male")

        # Связи: Дедушка -> Отец -> Ребёнок
        Relationship.objects.create(
            from_person=self.p1_grandfather,
            to_person=self.p2_father,
            relationship_type=RelationshipTypeEnum.BIOLOGICAL_PARENT,
        )
        Relationship.objects.create(
            from_person=self.p2_father,
            to_person=self.p3_child,
            relationship_type=RelationshipTypeEnum.BIOLOGICAL_PARENT,
        )

    def test_ancestors_api_returns_generations(self) -> None:
        """TreeAncestorsAPI возвращает поколения предков."""
        self.client.login(username="testuser", password="pass123")
        url = reverse("genealogy:tree_ancestors_api", kwargs={"tree_pk": self.tree.pk})
        response = self.client.get(url, {"center_person": self.p3_child.pk})

        self.assertEqual(response.status_code, 200)
        data = response.json()

        self.assertIn("center_person", data)
        self.assertIn("generations", data)

        # Должно быть минимум 2 поколения (Отец и Дедушка)
        self.assertGreaterEqual(len(data["generations"]), 2)

    def test_ancestors_api_max_6_generations(self) -> None:
        """TreeAncestorsAPI ограничивает до 6 поколений."""
        self.client.login(username="testuser", password="pass123")
        url = reverse("genealogy:tree_ancestors_api", kwargs={"tree_pk": self.tree.pk})
        response = self.client.get(url, {"center_person": self.p3_child.pk})

        self.assertEqual(response.status_code, 200)
        data = response.json()

        # Не должно быть больше 6 поколений
        self.assertLessEqual(len(data["generations"]), 6)


class UpcomingEventsAPITest(TestCase):
    """Тесты UpcomingEventsAPI."""

    def setUp(self) -> None:
        """Создаём персон с датами рождения и смерти."""
        self.user = User.objects.create_user(username="testuser", password="pass123")
        self.tree = Tree.objects.create(name="Тестовое дерево")
        TreeCollaborator.objects.create(tree=self.tree, user=self.user, role=CollaboratorRoleEnum.OWNER)

        # Персона с днём рождения через 5 дней
        today = date.today()
        birthday_in_5_days = today + timedelta(days=5)
        self.p1 = Person.objects.create(
            tree=self.tree,
            first_name="Именинник",
            last_name="Тестов",
            gender="male",
            birth_date=birthday_in_5_days.replace(year=1990),
        )

    def test_upcoming_events_api_returns_events(self) -> None:
        """UpcomingEventsAPI возвращает ближайшие события."""
        self.client.login(username="testuser", password="pass123")
        url = reverse("genealogy:api_upcoming_events", kwargs={"tree_pk": self.tree.pk})
        response = self.client.get(url)

        self.assertEqual(response.status_code, 200)
        data = response.json()

        self.assertIn("events", data)
        # Должен быть хотя бы один день рождения
        self.assertGreaterEqual(len(data["events"]), 1)

        # Проверяем структуру события
        event = data["events"][0]
        self.assertIn("type", event)
        self.assertIn("emoji", event)
        self.assertIn("date", event)
        self.assertIn("years", event)
        self.assertIn("person_id", event)
        self.assertIn("person_name", event)


class TreeStatisticsAPITest(TestCase):
    """Тесты TreeStatisticsAPI."""

    def setUp(self) -> None:
        """Создаём дерево с персон для статистики."""
        self.user = User.objects.create_user(username="testuser", password="pass123")
        self.tree = Tree.objects.create(name="Тестовое дерево")
        TreeCollaborator.objects.create(tree=self.tree, user=self.user, role=CollaboratorRoleEnum.OWNER)

        # Создаём живых и умерших персон
        self.p1_alive = Person.objects.create(
            tree=self.tree,
            first_name="Живой",
            last_name="Тестов",
            gender="male",
            birth_date=date(1990, 1, 1),
        )
        self.p2_deceased = Person.objects.create(
            tree=self.tree,
            first_name="Умерший",
            last_name="Тестов",
            gender="male",
            birth_date=date(1950, 1, 1),
            death_date=date(2020, 1, 1),
        )

    def test_statistics_api_returns_basic_stats(self) -> None:
        """TreeStatisticsAPI возвращает базовую статистику."""
        self.client.login(username="testuser", password="pass123")
        url = reverse("genealogy:api_tree_statistics", kwargs={"tree_pk": self.tree.pk})
        response = self.client.get(url)

        self.assertEqual(response.status_code, 200)
        data = response.json()

        self.assertIn("basic", data)
        self.assertIn("total", data["basic"])
        self.assertIn("alive", data["basic"])
        self.assertIn("deceased", data["basic"])

        # Проверяем корректность подсчёта
        self.assertEqual(data["basic"]["total"], 2)
        self.assertEqual(data["basic"]["alive"], 1)
        self.assertEqual(data["basic"]["deceased"], 1)

    def test_statistics_api_returns_gender_distribution(self) -> None:
        """TreeStatisticsAPI возвращает распределение по полу."""
        self.client.login(username="testuser", password="pass123")
        url = reverse("genealogy:api_tree_statistics", kwargs={"tree_pk": self.tree.pk})
        response = self.client.get(url)

        self.assertEqual(response.status_code, 200)
        data = response.json()

        self.assertIn("gender", data)
        self.assertIn("male", data["gender"])
        self.assertIn("female", data["gender"])
        self.assertIn("unknown", data["gender"])

    def test_statistics_api_with_scope_filter(self) -> None:
        """TreeStatisticsAPI работает с фильтром scope."""
        self.client.login(username="testuser", password="pass123")
        url = reverse("genealogy:api_tree_statistics", kwargs={"tree_pk": self.tree.pk})
        response = self.client.get(url, {"scope": "all"})

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["basic"]["total"], 2)


class ApplyPrivacyFiltersTest(TestCase):
    """Тесты helper'а apply_privacy_filters."""

    def setUp(self) -> None:
        """Создаём пользователей с разными ролями и настройки приватности."""
        self.owner = User.objects.create_user(username="owner", password="pass123")
        self.viewer = User.objects.create_user(username="viewer", password="pass123")
        self.editor = User.objects.create_user(username="editor", password="pass123")
        self.superuser = User.objects.create_superuser(username="admin", password="pass123")

        self.tree = Tree.objects.create(name="Тестовое дерево")
        TreeCollaborator.objects.create(tree=self.tree, user=self.owner, role=CollaboratorRoleEnum.OWNER)
        TreeCollaborator.objects.create(tree=self.tree, user=self.viewer, role=CollaboratorRoleEnum.VIEWER)
        TreeCollaborator.objects.create(tree=self.tree, user=self.editor, role=CollaboratorRoleEnum.EDITOR)

        # Настраиваем приватность для владельца
        self.privacy_settings = PrivacySettings.objects.get(user=self.owner)
        self.privacy_settings.hide_birth_date = True
        self.privacy_settings.hide_photos = True
        self.privacy_settings.hide_notes = True
        self.privacy_settings.save()

    def test_editor_sees_all_data(self) -> None:
        """Редактор видит все данные без ограничений."""
        person_data = {
            "birth_date": "1990-01-01",
            "photo_url": "/media/photo.jpg",
            "notes": "Секретные заметки",
        }

        filtered = apply_privacy_filters(person_data, self.editor, self.tree)

        # Редактор должен видеть всё
        self.assertEqual(filtered["birth_date"], "1990-01-01")
        self.assertEqual(filtered["photo_url"], "/media/photo.jpg")
        self.assertEqual(filtered["notes"], "Секретные заметки")

    def test_superuser_sees_all_data(self) -> None:
        """Суперпользователь видит все данные без ограничений."""
        person_data = {
            "birth_date": "1990-01-01",
            "photo_url": "/media/photo.jpg",
            "notes": "Секретные заметки",
        }

        filtered = apply_privacy_filters(person_data, self.superuser, self.tree)

        # Суперпользователь должен видеть всё
        self.assertEqual(filtered["birth_date"], "1990-01-01")
        self.assertEqual(filtered["photo_url"], "/media/photo.jpg")
        self.assertEqual(filtered["notes"], "Секретные заметки")

    def test_viewer_data_is_filtered(self) -> None:
        """Наблюдатель видит данные с учётом настроек приватности."""
        person_data = {
            "birth_date": "1990-01-01",
            "photo_url": "/media/photo.jpg",
            "notes": "Секретные заметки",
        }

        filtered = apply_privacy_filters(person_data, self.viewer, self.tree)

        # Наблюдатель не должен видеть скрытые данные
        self.assertIsNone(filtered["birth_date"])
        self.assertIsNone(filtered["photo_url"])
        self.assertIsNone(filtered["notes"])

    def test_fallback_when_no_privacy_settings(self) -> None:
        """Fallback: если нет PrivacySettings, данные не фильтруются."""
        # Удаляем настройки приватности
        self.privacy_settings.delete()

        person_data = {
            "birth_date": "1990-01-01",
            "photo_url": "/media/photo.jpg",
        }

        filtered = apply_privacy_filters(person_data, self.viewer, self.tree)

        # Без PrivacySettings данные не должны фильтроваться
        self.assertEqual(filtered["birth_date"], "1990-01-01")
        self.assertEqual(filtered["photo_url"], "/media/photo.jpg")
