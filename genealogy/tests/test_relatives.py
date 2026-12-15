"""
Тесты для утилиты близких родственников (relatives.py).
"""

from django.contrib.auth.models import User
from django.test import TestCase

from genealogy.models import Person, Relationship, RelationshipTypeEnum, Tree
from genealogy.utils.relatives import get_close_relatives, get_close_relatives_for_pdf


class GetCloseRelativesTest(TestCase):
    """Тесты функции get_close_relatives."""

    def setUp(self) -> None:
        """Создаём структуру семьи для тестов."""
        self.user = User.objects.create_user(username="testuser", password="pass123")
        self.tree = Tree.objects.create(name="Тестовое дерево")

        # Создаём персон
        self.father = Person.objects.create(tree=self.tree, first_name="Отец", last_name="Иванов", gender="male")
        self.mother = Person.objects.create(tree=self.tree, first_name="Мать", last_name="Иванова", gender="female")
        self.person = Person.objects.create(tree=self.tree, first_name="Ребёнок", last_name="Иванов", gender="male")
        self.brother = Person.objects.create(tree=self.tree, first_name="Брат", last_name="Иванов", gender="male")
        self.sister = Person.objects.create(tree=self.tree, first_name="Сестра", last_name="Иванова", gender="female")
        self.wife = Person.objects.create(tree=self.tree, first_name="Жена", last_name="Иванова", gender="female")
        self.son = Person.objects.create(tree=self.tree, first_name="Сын", last_name="Иванов", gender="male")

        # Создаём связи
        # Родители
        Relationship.objects.create(
            from_person=self.father,
            to_person=self.person,
            relationship_type=RelationshipTypeEnum.BIOLOGICAL_PARENT,
        )
        Relationship.objects.create(
            from_person=self.mother,
            to_person=self.person,
            relationship_type=RelationshipTypeEnum.BIOLOGICAL_PARENT,
        )
        # Братья и сёстры (общие родители)
        Relationship.objects.create(
            from_person=self.father,
            to_person=self.brother,
            relationship_type=RelationshipTypeEnum.BIOLOGICAL_PARENT,
        )
        Relationship.objects.create(
            from_person=self.mother,
            to_person=self.sister,
            relationship_type=RelationshipTypeEnum.BIOLOGICAL_PARENT,
        )
        # Супруга
        Relationship.objects.create(
            from_person=self.person,
            to_person=self.wife,
            relationship_type=RelationshipTypeEnum.SPOUSE,
        )
        # Сын
        Relationship.objects.create(
            from_person=self.person,
            to_person=self.son,
            relationship_type=RelationshipTypeEnum.BIOLOGICAL_PARENT,
        )

    def test_get_close_relatives_returns_parents(self) -> None:
        """get_close_relatives возвращает родителей."""
        _close_relatives, father, mother = get_close_relatives(self.person)

        # Проверяем, что father и mother найдены
        self.assertIsNotNone(father)
        self.assertIsNotNone(mother)
        self.assertEqual(father.pk, self.father.pk)
        self.assertEqual(mother.pk, self.mother.pk)

    def test_get_close_relatives_returns_children(self) -> None:
        """get_close_relatives возвращает детей."""
        close_relatives, _, _ = get_close_relatives(self.person)

        # Проверяем, что сын в списке
        child_rels = [r for r in close_relatives if r["relation"] in ("Сын", "Дочь")]
        self.assertEqual(len(child_rels), 1)
        self.assertEqual(child_rels[0]["person"].pk, self.son.pk)

    def test_get_close_relatives_returns_spouse(self) -> None:
        """get_close_relatives возвращает супругу."""
        close_relatives, _, _ = get_close_relatives(self.person)

        # Проверяем, что жена в списке
        spouse_rels = [r for r in close_relatives if "жена" in r["relation"].lower() or "муж" in r["relation"].lower()]
        self.assertEqual(len(spouse_rels), 1)
        self.assertEqual(spouse_rels[0]["person"].pk, self.wife.pk)

    def test_get_close_relatives_returns_siblings(self) -> None:
        """get_close_relatives возвращает братьев и сестёр."""
        close_relatives, _, _ = get_close_relatives(self.person)

        # Проверяем, что брат и сестра в списке
        sibling_rels = [
            r for r in close_relatives if "брат" in r["relation"].lower() or "сестра" in r["relation"].lower()
        ]
        self.assertEqual(len(sibling_rels), 2)
        sibling_pks = {r["person"].pk for r in sibling_rels}
        self.assertIn(self.brother.pk, sibling_pks)
        self.assertIn(self.sister.pk, sibling_pks)

    def test_get_close_relatives_for_pdf(self) -> None:
        """get_close_relatives_for_pdf возвращает упрощённый список."""
        close_relatives = get_close_relatives_for_pdf(self.person)

        # Должно быть хотя бы 5 родственников (2 родителя + 1 жена + 1 сын + 2 брата/сестры)
        self.assertGreaterEqual(len(close_relatives), 5)

        # Проверяем структуру
        for rel in close_relatives:
            self.assertIn("person", rel)
            self.assertIn("relation", rel)
            # В PDF-версии нет rel_obj
            self.assertNotIn("rel_obj", rel)
