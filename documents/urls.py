from django.urls import path
from .views import DocumentUploadView, MyDocumentListView, DocumentUpdateView, DocumentDeleteView, ChatPageView, ChatAskView

urlpatterns = [
    path('', MyDocumentListView.as_view(), name='doc_list'),
    path('upload/', DocumentUploadView.as_view(), name='doc_upload'),
    path('<int:pk>/edit/', DocumentUpdateView.as_view(), name='doc_edit'),
    path('<int:pk>/delete/', DocumentDeleteView.as_view(), name='doc_delete'),
    path('<int:pk>/chat/', ChatPageView.as_view(), name='doc_chat'),
    path('<int:pk>/chat/ask/', ChatAskView.as_view(), name='doc_chat_ask')
]