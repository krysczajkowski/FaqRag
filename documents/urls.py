from django.urls import path
from .views import DocumentUploadView, MyDocumentListView

urlpatterns = [
    path('', MyDocumentListView.as_view(), name='doc_list'),
    path('upload/', DocumentUploadView.as_view(), name='doc_upload'),
]