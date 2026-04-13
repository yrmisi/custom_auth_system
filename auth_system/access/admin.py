from django.contrib import admin

from .models import AccessRule, Action, Resource, Role


class AccessRuleInline(admin.TabularInline):
    model = Role.access_rules.through
    extra = 1


@admin.register(Action)
class ActionAdmin(admin.ModelAdmin):
    list_display = ("name",)
    search_fields = ("name",)


@admin.register(Resource)
class ResourceAdmin(admin.ModelAdmin):
    list_display = ("name", "description")
    search_fields = ("name",)


@admin.register(AccessRule)
class AccessRuleAdmin(admin.ModelAdmin):
    list_display = ("resource", "action")
    list_filter = ("resource", "action")


@admin.register(Role)
class RoleAdmin(admin.ModelAdmin):
    list_display = ("name", "rules_count")
    search_fields = ("name",)
    filter_horizontal = ("access_rules",)

    def rules_count(self, obj):
        return obj.access_rules.count()

    rules_count.short_description = "Rules"
