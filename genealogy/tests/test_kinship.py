"""
Тесты для модуля genealogy.utils.kinship (Сеть родства).
Проверяют корректность обхода графа и отсутствие утечек в семьи супругов.
"""

from django.contrib.auth.models import User
from django.test import TestCase

from genealogy.models import Person, Relationship, RelationshipTypeEnum, Tree
from genealogy.utils.kinship import get_kinship_network


class KinshipNetworkTest(TestCase):
    """Тестирование алгоритма построения сети родства."""

    def setUp(self) -> None:
        """
        Создаём тестовое дерево и специфическую структуру семьи для проверки:

        [Отец] (P2)
           | (родитель)
        [Иван] (P1) <====> [Супруга Ивана] (P4)
           | (родитель)       |
        [Брат Ивана] (P3)     [Бывший супруг Супруги] (P5) <- ЦЕЛЬ: не должен попасть в сеть!
        """
        self.user = User.objects.create_user(username="testuser", password="pass123")
        self.tree = Tree.objects.create(name="Тестовое дерево родства")

        # Создаём персон
        self.p1_ivan = Person.objects.create(tree=self.tree, first_name="Иван", last_name="Иванов", gender="male")
        self.p2_father = Person.objects.create(tree=self.tree, first_name="Отец", last_name="Иванов", gender="male")
        self.p3_brother = Person.objects.create(tree=self.tree, first_name="Брат", last_name="Иванов", gender="male")
        self.p4_wife = Person.objects.create(tree=self.tree, first_name="Мария", last_name="Иванова", gender="female")
        self.p5_ex_husband = Person.objects.create(tree=self.tree, first_name="Экс", last_name="Сидоров", gender="male")

        # Создаём связи
        # 1. Отец -> Иван (BIOLOGICAL_PARENT)
        Relationship.objects.create(
            from_person=self.p2_father,
            to_person=self.p1_ivan,
            relationship_type=RelationshipTypeEnum.BIOLOGICAL_PARENT,
        )
        # 2. Отец -> Брат (BIOLOGICAL_PARENT)
        Relationship.objects.create(
            from_person=self.p2_father,
            to_person=self.p3_brother,
            relationship_type=RelationshipTypeEnum.BIOLOGICAL_PARENT,
        )
        # 3. Иван <-> Супруга (SPOUSE)
        Relationship.objects.create(
            from_person=self.p1_ivan,
            to_person=self.p4_wife,
            relationship_type=RelationshipTypeEnum.SPOUSE,
        )
        # 4. Супруга <-> Бывший супруг (EX_SPOUSE)
        Relationship.objects.create(
            from_person=self.p4_wife,
            to_person=self.p5_ex_husband,
            relationship_type=RelationshipTypeEnum.EX_SPOUSE,
        )

    def test_blood_relatives_only(self) -> None:
        """Проверка: только кровные родственники (без супругов и бывших супругов)."""
        network = get_kinship_network(center_person=self.p1_ivan, include_spouses=False, include_ex_spouses=False)

        # Должны быть в сети: Иван, Отец, Брат
        self.assertIn(self.p1_ivan.pk, network)
        self.assertIn(self.p2_father.pk, network)
        self.assertIn(self.p3_brother.pk, network)

        # НЕ должны быть в сети: Супруга и её бывший супруг
        self.assertNotIn(self.p4_wife.pk, network)
        self.assertNotIn(self.p5_ex_husband.pk, network)

    def test_include_spouses_no_leak(self) -> None:
        """
        ПРОВЕРКА КРИТИЧЕСКОГО БАГА:
        При include_spouses=True супруги добавляются, но их бывшие/новые супруги
        НЕ должны просачиваться в сеть родства.
        """
        network = get_kinship_network(center_person=self.p1_ivan, include_spouses=True, include_ex_spouses=False)

        # Должны быть в сети: Иван, Отец, Брат, Супруга
        self.assertIn(self.p1_ivan.pk, network)
        self.assertIn(self.p2_father.pk, network)
        self.assertIn(self.p3_brother.pk, network)
        self.assertIn(self.p4_wife.pk, network)

        # НЕ должен быть в сети: Бывший супруг Супруги (P5)
        # Если этот тест падает, значит баг с "утечкой" вернулся!
        self.assertNotIn(self.p5_ex_husband.pk, network)

    def test_include_adoptive_relatives(self) -> None:
        """Проверка: приёмные родители также считаются частью сети, если include_adoptive=True."""
        p_adoptive_father = Person.objects.create(
            tree=self.tree, first_name="Приёмный", last_name="Петров", gender="male"
        )
        Relationship.objects.create(
            from_person=p_adoptive_father,
            to_person=self.p1_ivan,
            relationship_type=RelationshipTypeEnum.ADOPTIVE_PARENT,
        )

        # С включёнными приёмными
        network_with_adoptive = get_kinship_network(center_person=self.p1_ivan, include_adoptive=True)
        self.assertIn(p_adoptive_father.pk, network_with_adoptive)

        # С выключенными приёмными
        network_blood_only = get_kinship_network(
            center_person=self.p1_ivan, include_adoptive=False, include_spouses=False, include_ex_spouses=False
        )
        self.assertNotIn(p_adoptive_father.pk, network_blood_only)

    def test_include_ex_spouses_only(self) -> None:
        """Проверка: при include_spouses=False, include_ex_spouses=True добавляются только бывшие супруги кровных родственников."""
        # Создаём бывшего супруга для Ивана (не для его супруги)
        p_ivan_ex_wife = Person.objects.create(
            tree=self.tree, first_name="Бывшая", last_name="Петрова", gender="female"
        )
        Relationship.objects.create(
            from_person=self.p1_ivan,
            to_person=p_ivan_ex_wife,
            relationship_type=RelationshipTypeEnum.EX_SPOUSE,
        )

        network = get_kinship_network(center_person=self.p1_ivan, include_spouses=False, include_ex_spouses=True)

        # Должны быть в сети: Иван, Отец, Брат, бывшая жена Ивана
        self.assertIn(self.p1_ivan.pk, network)
        self.assertIn(self.p2_father.pk, network)
        self.assertIn(self.p3_brother.pk, network)
        self.assertIn(p_ivan_ex_wife.pk, network)

        # НЕ должна быть в сети: текущая супруга Ивана (P4)
        self.assertNotIn(self.p4_wife.pk, network)

    def test_complex_family_structure(self) -> None:
        """Проверка: сложная структура с несколькими поколениями."""
        # Создаём дедушку
        p_grandfather = Person.objects.create(tree=self.tree, first_name="Дедушка", last_name="Иванов", gender="male")
        # Дедушка -> Отец
        Relationship.objects.create(
            from_person=p_grandfather,
            to_person=self.p2_father,
            relationship_type=RelationshipTypeEnum.BIOLOGICAL_PARENT,
        )
        # Иван -> Сын
        p_son = Person.objects.create(tree=self.tree, first_name="Сын", last_name="Иванов", gender="male")
        Relationship.objects.create(
            from_person=self.p1_ivan,
            to_person=p_son,
            relationship_type=RelationshipTypeEnum.BIOLOGICAL_PARENT,
        )

        network = get_kinship_network(center_person=self.p1_ivan, include_spouses=False, include_ex_spouses=False)

        # Должны быть: Дедушка, Отец, Иван, Брат, Сын
        self.assertIn(p_grandfather.pk, network)
        self.assertIn(self.p2_father.pk, network)
        self.assertIn(self.p1_ivan.pk, network)
        self.assertIn(self.p3_brother.pk, network)
        self.assertIn(p_son.pk, network)

        # НЕ должны быть: Супруга, бывший супруг супруги
        self.assertNotIn(self.p4_wife.pk, network)
        self.assertNotIn(self.p5_ex_husband.pk, network)
