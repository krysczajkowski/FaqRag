from django.shortcuts import render
from django.contrib.auth.mixins import LoginRequiredMixin
from django.urls import reverse_lazy
from django.views.generic import CreateView, ListView, UpdateView, DeleteView, DetailView, View
from .forms import DocumentForm, DocumentTitleForm
from .models import Document
from .rag import chat_model
from django.http import HttpResponse, HttpResponseBadRequest, HttpResponseForbidden, JsonResponse
from django.shortcuts import get_object_or_404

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
    

class ChatAskView(LoginRequiredMixin, View):
    # Czym rózni się view od detalview?
    def post(self, request, pk):
        doc = get_object_or_404(Document, user=request.user, pk=pk)
        message = request.POST.get("message", "").strip()

        if len(message) > 4000 or len(message) < 2:
            return HttpResponseBadRequest("Message is too long")
        if not message:
            return HttpResponseBadRequest("Message doesn't exist.")
        
        try:
            result = chat_model(request.user, message, doc)
        except PermissionError:
            return HttpResponseForbidden("No access.")
        except Exception as e:
            return JsonResponse({"error": f"Error while generating the answer. {e}"}, status=500)
        
        return JsonResponse(result, status=200)