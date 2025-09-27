from django.contrib import admin, messages
from .models import Document, ChatSession, Message, DocumentChunk
from .rag_index import build_indexes_for_document

@admin.register(Document)
class DocumentAdmin(admin.ModelAdmin):
    list_display = ('title', 'user')
    list_filter = ('user', 'title')
    search_fields = ('title', )
    actions = ["rebuild_chunks", ]

    @admin.action(description="Rebuild indexes for selected documents")
    def rebuild_chunks(self, request, queryset):
        # Queryset dostarcza django - to zestaw zaznaczonych elementów w admin
        total_chunks = 0
        for doc in queryset:
            n = build_indexes_for_document(doc)
            total_chunks += n
        messages.success(request, f"Created {total_chunks} indexes.")

@admin.register(ChatSession)
class ChatSessionAdmin(admin.ModelAdmin):
    list_display = ('id', 'user', 'document', 'title', 'updated_at')
    list_filter = ('user', )
    search_fields = ('title', )

@admin.register(Message)
class MessageAdmin(admin.ModelAdmin):
    list_display = ('id', 'session', 'role', 'created_at')
    list_filter = ('role', 'session__user')
    search_fields = ('text', )


@admin.register(DocumentChunk)
class DocumentChunk(admin.ModelAdmin):
    list_filter = ('document', )