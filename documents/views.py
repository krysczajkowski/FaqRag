from django.shortcuts import render
from django.contrib.auth.mixins import LoginRequiredMixin
from django.urls import reverse_lazy
from django.views.generic import CreateView, ListView, UpdateView, DeleteView, DetailView
from .forms import DocumentForm, DocumentTitleForm
from .models import Document

# Create your views here.
class DocumentUploadView(LoginRequiredMixin, CreateView):
    form_class = DocumentForm
    success_url = reverse_lazy('doc_list')
    template_name = 'documents/document_form.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Dodaj PDF'
        context['submit_btn'] = 'Dodaj'
        return context

    def form_valid(self, form):
        form.instance.user = self.request.user
        return super().form_valid(form)
    
class DocumentUpdateView(LoginRequiredMixin, UpdateView):
    form_class = DocumentTitleForm
    success_url = reverse_lazy('doc_list')
    template_name = 'documents/document_form.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = 'Edytuj PDF'
        context['submit_btn'] = 'Zapisz'
        return context

    def get_queryset(self):
        return Document.objects.filter(user=self.request.user).order_by('-created_at')

class MyDocumentListView(LoginRequiredMixin, ListView):
    model = Document
    template_name = 'documents/document_list.html'
    context_object_name = 'documents'

    def get_queryset(self):
        return Document.objects.filter(user=self.request.user).order_by('-created_at')
    

class DocumentDeleteView(LoginRequiredMixin, DeleteView):
    model = DeleteView
    success_url = reverse_lazy('doc_list')
    template_name = 'documents/document_confirm_delete.html'

    def get_queryset(self):
        return Document.objects.filter(user=self.request.user)
    

class ChatPageView(LoginRequiredMixin, DetailView):
    model=Document
    template_name = "documents/chat.html"
    context_object_name = "document"

    def get_queryset(self):
        return Document.objects.filter(user=self.request.user)
    
    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['page_title'] = "Czatuj z PDF"
        return ctx