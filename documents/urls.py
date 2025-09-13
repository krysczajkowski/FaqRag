from django.urls import path
from .views import DocumentUploadView, MyDocumentListView, DocumentUpdateView, DocumentDeleteView

urlpatterns = [
    path('', MyDocumentListView.as_view(), name='doc_list'),
    path('upload/', DocumentUploadView.as_view(), name='doc_upload'),
    path('edit/<int:pk>', DocumentUpdateView.as_view(), name='doc_edit'),
    path('delete/<int:pk>', DocumentDeleteView.as_view(), name='doc_delete')
]