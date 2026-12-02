from django.contrib import admin

from apps.media.models import Image, Media


class MediaAdmin(admin.ModelAdmin):
    search_fields = ["public_id", "file_name"]
    autocomplete_fields = ["owner"]
    list_display = ["public_id", "file_name", "file_type", "status", "created_at"]
    list_filter = ["file_type", "status"]


class ImageAdmin(admin.ModelAdmin):
    search_fields = ["public_id"]
    autocomplete_fields = ["owner"]
    list_display = ["public_id", "file", "type", "created_at"]
    list_filter = ["type"]


admin.site.register(Media, MediaAdmin)
admin.site.register(Image, ImageAdmin)
