"""
Тесты для GEDCOM-парсера и импорта.
Покрывают gedcom_parser.py и GedcomImportView.
"""

import os
import tempfile

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from genealogy.models import CollaboratorRoleEnum, Tree, TreeCollaborator
from genealogy.utils.gedcom_parser import parse_date, parse_gedcom_file


class ParseDateTest(TestCase):
    """Тесты функции parse_date."""

    def test_parse_date_dd_mmm_yyyy(self) -> None:
        """Парсинг даты в формате DD MMM YYYY."""
        self.assertEqual(parse_date("15 JAN 1990"), "1990-01-15")
        self.assertEqual(parse_date("3 DEC 2000"), "2000-12-03")

    def test_parse_date_with_approx_markers(self) -> None:
        """Парсинг приближённых дат (ABT, BEF, AFT и т.д.)."""
        self.assertEqual(parse_date("ABT 1990"), "1990-01-01")
        self.assertEqual(parse_date("BEF 15 JAN 1990"), "1990-01-15")
        self.assertEqual(parse_date("~1990"), "1990-01-01")

    def test_parse_date_year_only(self) -> None:
        """Парсинг только года."""
        self.assertEqual(parse_date("1990"), "1990-01-01")

    def test_parse_date_empty(self) -> None:
        """Парсинг пустой даты."""
        self.assertIsNone(parse_date(""))
        self.assertIsNone(parse_date(None))

    def test_parse_date_invalid(self) -> None:
        """Парсинг некорректной даты."""
        self.assertIsNone(parse_date("invalid date"))


class ParseGedcomFileTest(TestCase):
    """Тесты функции parse_gedcom_file."""

    def setUp(self) -> None:
        """Создаём минимальный тестовый GEDCOM-файл."""
        self.gedcom_content = """0 HEAD
1 SOUR TEST
1 GEDC
2 VERS 5.5.1
0 @I1@ INDI
1 NAME Иван /Иванов/
1 SEX M
1 BIRT
2 DATE 15 JAN 1990
2 PLAC Москва, Россия
1 DEAT
2 DATE 20 DEC 2020
2 PLAC Санкт-Петербург, Россия
0 @I2@ INDI
1 NAME Мария /Петрова/
1 SEX F
1 BIRT
2 DATE ABT 1992
0 @F1@ FAM
1 HUSB @I1@
1 WIFE @I2@
1 MARR
2 DATE 10 JUN 2015
2 PLAC Москва
"""
        # Создаём временную директорию и файл внутри неё (работает на Windows)
        self.temp_dir = tempfile.TemporaryDirectory()
        self.temp_path = os.path.join(self.temp_dir.name, "test.ged")
        with open(self.temp_path, "w", encoding="utf-8") as f:
            f.write(self.gedcom_content)

    def tearDown(self) -> None:
        """Удаляем временную директорию."""
        self.temp_dir.cleanup()

    def test_parse_gedcom_returns_persons_and_families(self) -> None:
        """parse_gedcom_file возвращает персон и семьи."""
        result = parse_gedcom_file(self.temp_path)

        self.assertIn("persons", result)
        self.assertIn("families", result)
        self.assertIn("errors", result)
        self.assertEqual(len(result["persons"]), 2)
        self.assertEqual(len(result["families"]), 1)

    def test_parse_person_data(self) -> None:
        """parse_gedcom_file корректно парсит данные персоны."""
        result = parse_gedcom_file(self.temp_path)

        person = result["persons"][0]
        self.assertEqual(person["gedcom_id"], "I1")
        self.assertEqual(person["first_name"], "Иван")
        self.assertEqual(person["last_name"], "Иванов")
        self.assertEqual(person["gender"], "M")
        self.assertEqual(person["birth_date"], "1990-01-15")
        self.assertEqual(person["birth_place"], "Москва, Россия")
        self.assertEqual(person["death_date"], "2020-12-20")
        self.assertEqual(person["death_place"], "Санкт-Петербург, Россия")

    def test_parse_person_with_approx_date(self) -> None:
        """parse_gedcom_file корректно обрабатывает приближённые даты."""
        result = parse_gedcom_file(self.temp_path)

        person = result["persons"][1]
        self.assertEqual(person["first_name"], "Мария")
        self.assertEqual(person["last_name"], "Петрова")
        self.assertEqual(person["birth_date"], "1992-01-01")
        self.assertTrue(person["birth_date_approx"])

    def test_parse_family_data(self) -> None:
        """parse_gedcom_file корректно парсит данные семьи."""
        result = parse_gedcom_file(self.temp_path)

        family = result["families"][0]
        self.assertEqual(family["gedcom_id"], "F1")
        self.assertEqual(family["husband_gedcom_id"], "I1")
        self.assertEqual(family["wife_gedcom_id"], "I2")
        self.assertEqual(family["marriage_date"], "2015-06-10")
        self.assertEqual(family["marriage_place"], "Москва")

    def test_parse_gedcom_with_real_file(self) -> None:
        """Интеграционный тест с реальным GEDCOM-файлом из проекта."""
        real_gedcom_path = "20888844-27f4-48f4-a9cf-81335ab27759.ged"

        if os.path.exists(real_gedcom_path):
            result = parse_gedcom_file(real_gedcom_path)

            # Должно быть хотя бы несколько персон
            self.assertGreater(len(result["persons"]), 0)
            # Не должно быть критических ошибок
            self.assertEqual(len(result["errors"]), 0)


class GedcomImportViewTest(TestCase):
    """Тесты GedcomImportView."""

    def setUp(self) -> None:
        """Создаём пользователя и дерево для тестов."""
        self.user = User.objects.create_user(username="testuser", password="pass123")
        self.tree = Tree.objects.create(name="Тестовое дерево")
        TreeCollaborator.objects.create(tree=self.tree, user=self.user, role=CollaboratorRoleEnum.OWNER)

    def test_gedcom_import_requires_login(self) -> None:
        """GedcomImportView требует авторизации."""
        url = reverse("genealogy:gedcom_import")
        response = self.client.get(url)
        self.assertEqual(response.status_code, 302)
        self.assertIn("/accounts/login/", response.url)

    def test_gedcom_import_page_accessible(self) -> None:
        """Страница импорта GEDCOM доступна авторизованному пользователю."""
        self.client.login(username="testuser", password="pass123")
        url = reverse("genealogy:gedcom_import")
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)

    def test_gedcom_import_rejects_large_file(self) -> None:
        """GedcomImportView отклоняет файлы больше 20 МБ."""
        self.client.login(username="testuser", password="pass123")

        # Создаём временный файл размером 21 МБ
        large_content = b"0 HEAD\n" + b"0 @I1@ INDI\n1 NAME Test /User/\n" * 1000000
        temp_file = tempfile.NamedTemporaryFile(suffix=".ged", delete=False)  # noqa: SIM115
        try:
            temp_file.write(large_content)
        finally:
            temp_file.close()

        try:
            with open(temp_file.name, "rb") as f:
                url = reverse("genealogy:gedcom_import")
                response = self.client.post(
                    url,
                    {"gedcom_file": f, "import_mode": "new", "tree_name": "Тест"},
                    format="multipart",
                )

                # Должна быть ошибка о размере файла
                self.assertEqual(response.status_code, 200)
                self.assertContains(response, "Файл слишком большой")
        finally:
            if os.path.exists(temp_file.name):
                os.unlink(temp_file.name)
