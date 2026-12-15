"""
Views (обработчики запросов) приложения genealogy.
"""

from .api_views import TreeAncestorsAPI, TreeHierarchyAPI, TreeStatisticsAPI, UpcomingEventsAPI
from .auth_views import RegisterView, WelcomeView
from .duplicate_views import DuplicateMergeView, DuplicateReviewView
from .event_views import (
    LifeEventCreateView,
    LifeEventDeleteView,
    LifeEventUpdateView,
)
from .export_views import (
    ImportConflictResolutionView,
    TreeExportResultView,
    TreeExportView,
    TreeImportView,
)
from .gedcom_import_view import GedcomImportResultView, GedcomImportView
from .person_views import (
    LinkRelativeView,
    PersonCreateView,
    PersonDeleteView,
    PersonDetailView,
    PersonPDFView,
    PersonPhotoDeleteView,
    PersonPhotoSetPrimaryView,
    PersonPhotoUploadView,
    PersonUpdateView,
)
from .relationship_views import (
    RelationshipCreateView,
    RelationshipDeleteView,
)
from .secure_file_views import (
    SecureExportFileView,
    SecurePersonPhotoView,
)
from .tree_views import (
    TreeAuditLogView,
    TreeCreateView,
    TreeDetailView,
    TreeKinshipExportView,
    TreeListView,
    TreePDFExportView,
    TreeSearchView,
    TreeStatisticsView,
    tree_data_api,
)

__all__ = [
    "DuplicateMergeView",
    "DuplicateReviewView",
    "GedcomImportResultView",
    "GedcomImportView",
    "ImportConflictResolutionView",
    "LifeEventCreateView",
    "LifeEventDeleteView",
    "LifeEventUpdateView",
    "LinkRelativeView",
    "PersonCreateView",
    "PersonDeleteView",
    "PersonDetailView",
    "PersonPDFView",
    "PersonPhotoDeleteView",
    "PersonPhotoSetPrimaryView",
    "PersonPhotoUploadView",
    "PersonUpdateView",
    "RegisterView",
    "RelationshipCreateView",
    "RelationshipDeleteView",
    "SecureExportFileView",
    "SecurePersonPhotoView",
    "TreeAncestorsAPI",
    "TreeAuditLogView",
    "TreeCreateView",
    "TreeDetailView",
    "TreeExportResultView",
    "TreeExportView",
    "TreeHierarchyAPI",
    "TreeImportView",
    "TreeKinshipExportView",
    "TreeListView",
    "TreePDFExportView",
    "TreeSearchView",
    "TreeStatisticsAPI",
    "TreeStatisticsView",
    "UpcomingEventsAPI",
    "WelcomeView",
    "tree_data_api",
]
