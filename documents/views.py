from django.shortcuts import render
from django.contrib.auth.mixins import LoginRequiredMixin
from django.urls import reverse_lazy
from django.views.generic import CreateView, ListView, UpdateView, DeleteView, DetailView, View
from django.views.generic.edit import FormMixin
from .forms import DocumentForm, DocumentTitleForm
from .models import Document, ChatSession
from .rag import chat_model, DjangoChatMessageHistory
from django.http import HttpResponse, HttpResponseBadRequest, HttpResponseForbidden, JsonResponse
from django.shortcuts import get_object_or_404
from langchain_core.messages import AIMessage, HumanMessage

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

# FormMixin dodaje do widoku obsługe formularzy
class MyDocumentListView(LoginRequiredMixin, FormMixin, ListView):
    model = Document
    template_name = 'documents/document_list.html'
    context_object_name = 'documents'

    # Add document form
    form_class = DocumentForm
    success_url = reverse_lazy('doc_list')

    def get_queryset(self):
        return Document.objects.filter(user=self.request.user).order_by('-created_at')
    
    def post(self, request, *args, **kwargs):
        self.object_list = self.get_queryset()
        form = self.get_form()

        if form.is_valid():
            form.instance.user = request.user
            form.save()
            return self.form_valid(form)
        return self.form_invalid(form) # Render with errors
        
    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['form'] = self.get_form()

        return ctx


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

        # Get previous messages
        pk = self.kwargs.get('pk')
        doc = Document.objects.get(pk=pk)
        chat_session, created = ChatSession.objects.get_or_create(
            user=self.request.user, 
            document=doc,
            defaults={'title': 'title'}
        )
        session_id = chat_session.pk
        django_chat_history = DjangoChatMessageHistory(session_id).messages

        # Convert format so the roles are visible
        chat_history = []
        for el in django_chat_history:
            if isinstance(el, HumanMessage):
                chat_history.append({"role": "human", "content": el.content})
            elif isinstance(el, AIMessage):
                chat_history.append({"role": "ai", "content": el.content})

        ctx['chat_history'] = chat_history

        return ctx
    

class ChatAskView(LoginRequiredMixin, View):
    # Czym rózni się view od detalview?
    def post(self, request, pk):
        doc = get_object_or_404(Document, user=request.user, pk=pk)
        message = request.POST.get("message", "").strip()

        print(f"Message: {message}")

        if len(message) > 4000 or len(message) < 2:
            return HttpResponseBadRequest("Message is too long or too short.")
        if not message:
            return HttpResponseBadRequest("Message doesn't exist.")
        
        try:
            result = chat_model(request.user, message, doc)
        except PermissionError:
            return HttpResponseForbidden("No access.")
        except Exception as e:
            return JsonResponse({"error": f"Error while generating the answer. {e}"}, status=500)
        
        return JsonResponse(result, status=200)