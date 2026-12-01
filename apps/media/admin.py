from django.contrib import admin

from apps.media.models import Image, Media


class MediaAdmin(admin.ModelAdmin):
    search_fields = ["uid", "file_name"]
    autocomplete_fields = ["actor"]
    list_display = ["uid", "file_name", "file_type", "status", "created_on"]
    list_filter = ["file_type", "status"]


class ImageAdmin(admin.ModelAdmin):
    search_fields = ["uid"]
    autocomplete_fields = ["actor"]
    list_display = ["uid", "file", "type", "created_on"]
    list_filter = ["type"]


admin.site.register(Media, MediaAdmin)
admin.site.register(Image, ImageAdmin)
