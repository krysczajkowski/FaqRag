from django.contrib import admin
from .models import Document, ChatSession, Message

@admin.register(Document)
class DocumentAdmin(admin.ModelAdmin):
    list_display = ('title', 'user')
    list_filter = ('user', 'title')
    search_fields = ('title', )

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


