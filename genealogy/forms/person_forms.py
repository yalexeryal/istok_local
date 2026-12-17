"""
Формы для работы с персонами.
"""

from django import forms
from django.core.exceptions import ValidationError

from genealogy.models import GenderEnum, Person, Relationship, RelationshipTypeEnum
from genealogy.utils.duplicates import find_duplicates


class PersonForm(forms.ModelForm):
    """Форма создания/редактирования персоны с полями отца/матери."""

    father = forms.ModelChoiceField(
        queryset=Person.objects.none(),
        required=False,
        label="Отец",
        widget=forms.Select(
            attrs={
                "class": "w-full px-4 py-2 border border-gray-300 rounded-md focus:ring-2 focus:ring-blue-500 focus:border-blue-500 tom-select"
            }
        ),
    )
    mother = forms.ModelChoiceField(
        queryset=Person.objects.none(),
        required=False,
        label="Мать",
        widget=forms.Select(
            attrs={
                "class": "w-full px-4 py-2 border border-gray-300 rounded-md focus:ring-2 focus:ring-blue-500 focus:border-blue-500 tom-select"
            }
        ),
    )

    is_deceased = forms.BooleanField(
        required=False,
        label="Умер(ла), но точная дата неизвестна",
        widget=forms.CheckboxInput(attrs={"class": "w-4 h-4 text-red-600 border-gray-300 rounded focus:ring-red-500"}),
    )

    # 🔒 Поля для брака (не сохраняются в модель Person, но передаются в create_spouse_relationship)
    marriage_date = forms.DateField(
        required=False,
        label="Дата брака",
        widget=forms.DateInput(
            attrs={
                "type": "date",
                "class": "w-full px-4 py-2 border border-gray-300 rounded-md focus:ring-2 focus:ring-blue-500 focus:border-blue-500",
            }
        ),
    )
    marriage_place = forms.CharField(
        required=False,
        label="Место брака",
        widget=forms.TextInput(
            attrs={
                "class": "w-full px-4 py-2 border border-gray-300 rounded-md focus:ring-2 focus:ring-blue-500 focus:border-blue-500",
                "placeholder": "Например: г. Москва, ЗАГС №1",
            }
        ),
    )

    class Meta:
        model = Person
        fields = [
            "first_name",
            "middle_name",
            "last_name",
            "maiden_name",
            "gender",
            "birth_date",
            "is_birth_date_approx",
            "death_date",
            "is_death_date_approx",
            "is_deceased",
            "birth_place",
            "death_place",
            "burial_place",
            "culture",
            "notes",
        ]
        widgets = {
            "first_name": forms.TextInput(
                attrs={
                    "class": "w-full px-4 py-2 border border-gray-300 rounded-md focus:ring-2 focus:ring-blue-500 focus:border-blue-500",
                    "placeholder": "Иван",
                }
            ),
            "middle_name": forms.TextInput(
                attrs={
                    "class": "w-full px-4 py-2 border border-gray-300 rounded-md focus:ring-2 focus:ring-blue-500 focus:border-blue-500",
                    "placeholder": "Иванович",
                }
            ),
            "last_name": forms.TextInput(
                attrs={
                    "class": "w-full px-4 py-2 border border-gray-300 rounded-md focus:ring-2 focus:ring-blue-500 focus:border-blue-500",
                    "placeholder": "Иванов",
                }
            ),
            "maiden_name": forms.TextInput(
                attrs={
                    "class": "w-full px-4 py-2 border border-gray-300 rounded-md focus:ring-2 focus:ring-blue-500 focus:border-blue-500",
                    "placeholder": "Только для женщин",
                }
            ),
            "gender": forms.Select(
                attrs={
                    "class": "w-full px-4 py-2 border border-gray-300 rounded-md focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
                }
            ),
            "birth_date": forms.DateInput(
                attrs={
                    "type": "date",
                    "class": "w-full px-4 py-2 border border-gray-300 rounded-md focus:ring-2 focus:ring-blue-500 focus:border-blue-500",
                },
                format="%Y-%m-%d",
            ),
            "death_date": forms.DateInput(
                attrs={
                    "type": "date",
                    "class": "w-full px-4 py-2 border border-gray-300 rounded-md focus:ring-2 focus:ring-blue-500 focus:border-blue-500",
                },
                format="%Y-%m-%d",
            ),
            "birth_place": forms.TextInput(
                attrs={
                    "class": "w-full px-4 py-2 border border-gray-300 rounded-md focus:ring-2 focus:ring-blue-500 focus:border-blue-500",
                    "placeholder": "Москва, Россия",
                }
            ),
            "death_place": forms.TextInput(
                attrs={
                    "class": "w-full px-4 py-2 border border-gray-300 rounded-md focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
                }
            ),
            "burial_place": forms.TextInput(
                attrs={
                    "class": "w-full px-4 py-2 border border-gray-300 rounded-md focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
                }
            ),
            "culture": forms.TextInput(
                attrs={
                    "class": "w-full px-4 py-2 border border-gray-300 rounded-md focus:ring-2 focus:ring-blue-500 focus:border-blue-500",
                    "placeholder": "Русский",
                }
            ),
            "notes": forms.Textarea(
                attrs={
                    "class": "w-full px-4 py-2 border border-gray-300 rounded-md focus:ring-2 focus:ring-blue-500 focus:border-blue-500",
                    "rows": 4,
                    "placeholder": "Дополнительная информация о персоне...",
                }
            ),
        }

    def __init__(self, *args, tree=None, user=None, **kwargs):
        # 🔒 КЛЮЧЕВОЕ ИСПРАВЛЕНИЕ: Извлекаем show_marriage_fields из kwargs ДО вызова super()
        # Если его там нет, по умолчанию будет False
        self.show_marriage_fields = kwargs.pop("show_marriage_fields", False)

        super().__init__(*args, **kwargs)
        self.tree = tree
        self.user = user
        self.duplicates_found = []
        self.exact_duplicate = None

        if tree and not self.instance.pk:
            self.instance.tree = tree

        if tree:
            self.fields["father"].queryset = Person.objects.filter(tree=tree, gender=GenderEnum.MALE).order_by(
                "last_name", "first_name"
            )
            self.fields["mother"].queryset = Person.objects.filter(tree=tree, gender=GenderEnum.FEMALE).order_by(
                "last_name", "first_name"
            )

        if self.instance.pk:
            parents = self.instance.get_parents()
            for parent in parents:
                rel = Relationship.objects.filter(
                    from_person=parent,
                    to_person=self.instance,
                    relationship_type__in=[
                        RelationshipTypeEnum.BIOLOGICAL_PARENT,
                        RelationshipTypeEnum.ADOPTIVE_PARENT,
                        RelationshipTypeEnum.STEP_PARENT,
                    ],
                ).first()
                if rel:
                    if parent.gender == GenderEnum.MALE:
                        self.fields["father"].initial = parent.pk
                    elif parent.gender == GenderEnum.FEMALE:
                        self.fields["mother"].initial = parent.pk

        self.fields["first_name"].required = True
        self.fields["gender"].required = True
        if self.instance.gender and self.instance.gender != GenderEnum.FEMALE:
            self.fields["maiden_name"].help_text = "Доступно только для женщин"

        # 🔒 Скрываем поля брака, если флаг не установлен
        if not self.show_marriage_fields:
            self.fields["marriage_date"].widget = forms.HiddenInput()
            self.fields["marriage_place"].widget = forms.HiddenInput()

    def clean(self):
        cleaned_data = super().clean()
        first_name = cleaned_data.get("first_name")
        middle_name = cleaned_data.get("middle_name")
        last_name = cleaned_data.get("last_name")
        gender = cleaned_data.get("gender")
        maiden_name = cleaned_data.get("maiden_name")
        birth_date = cleaned_data.get("birth_date")
        birth_place = cleaned_data.get("birth_place")
        death_date = cleaned_data.get("death_date")

        # Сбрасываем флаги дубликатов
        self.exact_duplicate = None
        self.duplicates_found = []

        if first_name and self.tree:
            queryset = Person.objects.filter(first_name=first_name, last_name=last_name or "", tree=self.tree)
            if self.instance.pk:
                queryset = queryset.exclude(pk=self.instance.pk)

            # 1. Ищем ТОЧНЫЙ дубликат (Имя + Фамилия + (Дата рождения ИЛИ Девичья фамилия))
            for person in queryset:
                if (birth_date and person.birth_date == birth_date) or (
                    maiden_name and person.maiden_name == maiden_name
                ):
                    self.exact_duplicate = person
                    break

            # 2. Ищем просто похожих (для информации, НЕ блокирует сохранение!)
            self.duplicates_found = self._find_duplicates(first_name, middle_name, last_name, birth_date, birth_place)

        # Стандартные проверки
        if birth_date and death_date and death_date < birth_date:
            raise ValidationError({"death_date": "Дата смерти не может быть раньше даты рождения."})

        if maiden_name and gender != GenderEnum.FEMALE:
            raise ValidationError({"maiden_name": "Девичья фамилия указывается только для женщин."})

        return cleaned_data

    def _find_duplicates(self, first_name, middle_name, last_name, birth_date, birth_place):
        """Использует унифицированный алгоритм поиска дубликатов."""
        # Собираем данные о связях из формы (если они выбраны)
        incoming_relations = {}
        father = self.cleaned_data.get("father")
        mother = self.cleaned_data.get("mother")

        if father:
            incoming_relations["father_id"] = father.pk
        if mother:
            incoming_relations["mother_id"] = mother.pk

        duplicates_with_scores = find_duplicates(
            tree=self.tree,
            first_name=first_name,
            last_name=last_name or "",
            middle_name=middle_name or "",
            birth_date=birth_date,
            birth_place=birth_place or "",
            exclude_pk=self.instance.pk if self.instance.pk else None,
            incoming_relations=incoming_relations if incoming_relations else None,
        )

        # Возвращаем только список персон, как ожидал старый код
        return [dup[0] for dup in duplicates_with_scores]

    def save(self, commit=True):
        person = super().save(commit=False)
        if self.user:
            person.updated_by = self.user
        if person.pk:
            person.sync_version += 1
        if commit:
            person.save()
            self._update_parent_relationships(person)
        return person

    def _update_parent_relationships(self, person):
        father = self.cleaned_data.get("father")
        mother = self.cleaned_data.get("mother")

        Relationship.objects.filter(
            to_person=person,
            relationship_type__in=[
                RelationshipTypeEnum.BIOLOGICAL_PARENT,
                RelationshipTypeEnum.ADOPTIVE_PARENT,
                RelationshipTypeEnum.STEP_PARENT,
            ],
        ).delete()

        if father:
            Relationship.objects.get_or_create(
                from_person=father,
                to_person=person,
                relationship_type=RelationshipTypeEnum.BIOLOGICAL_PARENT,
                defaults={"created_by": self.user},
            )
        if mother:
            Relationship.objects.get_or_create(
                from_person=mother,
                to_person=person,
                relationship_type=RelationshipTypeEnum.BIOLOGICAL_PARENT,
                defaults={"created_by": self.user},
            )
