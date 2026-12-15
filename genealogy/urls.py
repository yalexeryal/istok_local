"""
URL-маршруты приложения genealogy.
"""

from django.contrib.auth import views as auth_views
from django.urls import path

from . import views

app_name = "genealogy"

urlpatterns = [
    # === Публичные страницы ===
    path("", views.WelcomeView.as_view(), name="welcome"),
    path("accounts/register/", views.RegisterView.as_view(), name="register"),
    # === Аутентификация ===
    path("accounts/login/", auth_views.LoginView.as_view(template_name="registration/login.html"), name="login"),
    path("accounts/logout/", auth_views.LogoutView.as_view(), name="logout"),
    path(
        "accounts/password_change/",
        auth_views.PasswordChangeView.as_view(
            template_name="registration/password_change.html", success_url="/accounts/password_change/done/"
        ),
        name="password_change",
    ),
    path(
        "accounts/password_change/done/",
        auth_views.PasswordChangeDoneView.as_view(template_name="registration/password_change_done.html"),
        name="password_change_done",
    ),
    # === Деревья ===
    path("trees/", views.TreeListView.as_view(), name="tree_list"),
    path("tree/add/", views.TreeCreateView.as_view(), name="tree_create"),
    path("tree/<int:pk>/", views.TreeDetailView.as_view(), name="tree_detail"),
    path("tree/<int:tree_pk>/export-csv/", views.TreeKinshipExportView.as_view(), name="tree_export_csv"),
    path("tree/<int:tree_pk>/duplicates/", views.DuplicateReviewView.as_view(), name="duplicate_review"),
    path("tree/<int:tree_pk>/duplicates/merge/", views.DuplicateMergeView.as_view(), name="duplicate_merge"),
    # === API ===
    path("api/tree/<int:pk>/data/", views.tree_data_api, name="tree_data_api"),
    path("api/tree/<int:tree_pk>/hierarchy/", views.TreeHierarchyAPI.as_view(), name="tree_hierarchy_api"),
    path("api/tree/<int:tree_pk>/ancestors/", views.TreeAncestorsAPI.as_view(), name="tree_ancestors_api"),
    path("api/tree/<int:tree_pk>/upcoming-events/", views.UpcomingEventsAPI.as_view(), name="api_upcoming_events"),
    path("api/tree/<int:tree_pk>/statistics/", views.TreeStatisticsAPI.as_view(), name="api_tree_statistics"),
    path("tree/<int:pk>/statistics/", views.TreeStatisticsView.as_view(), name="tree_statistics"),
    path("tree/<int:tree_pk>/export-pdf/", views.TreePDFExportView.as_view(), name="tree_export_pdf"),
    # === Экспорт/Импорт ===
    path("tree/<int:pk>/export/", views.TreeExportView.as_view(), name="tree_export"),
    path("tree/<int:pk>/export/result/<int:task_pk>/", views.TreeExportResultView.as_view(), name="tree_export_result"),
    path("import/", views.TreeImportView.as_view(), name="tree_import"),
    path("import/gedcom/", views.GedcomImportView.as_view(), name="gedcom_import"),
    path("import/gedcom/result/<int:tree_pk>/", views.GedcomImportResultView.as_view(), name="gedcom_import_result"),
    # === Персоны (CRUD) ===
    path("tree/<int:tree_pk>/person/add/", views.PersonCreateView.as_view(), name="person_create"),
    path("person/<int:pk>/", views.PersonDetailView.as_view(), name="person_detail"),
    path("person/<int:pk>/edit/", views.PersonUpdateView.as_view(), name="person_update"),
    path("person/<int:pk>/delete/", views.PersonDeleteView.as_view(), name="person_delete"),
    path("person/<int:pk>/pdf/", views.PersonPDFView.as_view(), name="person_pdf"),
    path("tree/<int:tree_pk>/link-relative/", views.LinkRelativeView.as_view(), name="link_relative"),
    path("tree/<int:pk>/audit-log/", views.TreeAuditLogView.as_view(), name="tree_audit_log"),
    path("tree/<int:pk>/search/", views.TreeSearchView.as_view(), name="tree_search"),
    # === События жизни ===
    path("person/<int:person_pk>/event/add/", views.LifeEventCreateView.as_view(), name="life_event_create"),
    path("event/<int:pk>/edit/", views.LifeEventUpdateView.as_view(), name="life_event_update"),
    path("event/<int:pk>/delete/", views.LifeEventDeleteView.as_view(), name="life_event_delete"),
    # === Родственные связи ===
    path("tree/<int:tree_pk>/relationship/add/", views.RelationshipCreateView.as_view(), name="relationship_create"),
    path("relationship/<int:pk>/delete/", views.RelationshipDeleteView.as_view(), name="relationship_delete"),
    # === Фотографии ===
    path("person/<int:person_pk>/photo/upload/", views.PersonPhotoUploadView.as_view(), name="person_photo_upload"),
    path("photo/<int:photo_pk>/delete/", views.PersonPhotoDeleteView.as_view(), name="person_photo_delete"),
    path(
        "photo/<int:photo_pk>/set-primary/", views.PersonPhotoSetPrimaryView.as_view(), name="person_photo_set_primary"
    ),
    path(
        "import/conflicts/<int:task_pk>/",
        views.ImportConflictResolutionView.as_view(),
        name="import_conflict_resolution",
    ),
    path("import/gedcom/", views.GedcomImportView.as_view(), name="gedcom_import"),
    # Безопасная отдача файлов экспорта
    path("export/download/<int:task_pk>/", views.SecureExportFileView.as_view(), name="secure_export_download"),
    # Безопасная отдача фотографий персон
    path("person/<int:person_pk>/photo/", views.SecurePersonPhotoView.as_view(), name="secure_person_photo"),
]
