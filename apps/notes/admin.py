from django.contrib import admin

from apps.notes.models import Note


@admin.register(Note)
class NoteAdmin(admin.ModelAdmin):
    list_display = ["title", "owner", "archived_at", "created_at"]
    search_fields = ["title"]
    raw_id_fields = ["owner"]
