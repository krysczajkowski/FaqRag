from django.shortcuts import render
from django.contrib.auth.mixins import LoginRequiredMixin
from django.urls import reverse_lazy
from django.views.generic import CreateView, ListView
from .forms import DocumentForm
from .models import Document

# Create your views here.
class DocumentUploadView(LoginRequiredMixin, CreateView):
    form_class = DocumentForm
    success_url = reverse_lazy('doc_list')
    template_name = 'documents/document_form.html'

    def form_valid(self, form):
        form.instance.user = self.request.user
        return super().form_valid(form)
    

class MyDocumentListView(LoginRequiredMixin, ListView):
    model = Document
    template_name = 'documents/document_list.html'
    context_object_name = 'documents'

    def get_queryset(self):
        return Document.objects.filter(user=self.request.user).order_by('-created_at')
    
    