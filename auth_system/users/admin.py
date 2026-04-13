from django.contrib import admin

from .models import User, UserToken


class UserTokenInline(admin.TabularInline):
    model = UserToken
    extra = 0
    readonly_fields = ("key", "created_at")


@admin.register(User)
class UserAdmin(admin.ModelAdmin):
    list_display = ("email", "first_name", "last_name", "is_active", "roles_list")
    list_filter = ("is_active",)
    search_fields = ("email", "first_name", "last_name")
    filter_horizontal = ("roles",)
    inlines = [UserTokenInline]

    def roles_list(self, obj):
        return ", ".join(r.name for r in obj.roles.all()) or "—"

    roles_list.short_description = "Roles"


@admin.register(UserToken)
class UserTokenAdmin(admin.ModelAdmin):
    list_display = ("user", "key", "created_at")
    list_filter = ("created_at",)
    search_fields = ("user__email",)
    readonly_fields = ("key", "created_at")
