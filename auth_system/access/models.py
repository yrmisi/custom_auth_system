from django.db import models


class Action(models.Model):
    """Типы действий: read, create, update, delete, execute"""

    name = models.CharField(max_length=50, unique=True, verbose_name="Действие")

    def __str__(self):
        return self.name


class Resource(models.Model):
    """Объекты доступа: vpn_orders, server_stats, user_management"""

    name = models.CharField(max_length=100, unique=True, verbose_name="Имя ресурса")
    description = models.TextField(blank=True, verbose_name="Описание ресурса")

    def __str__(self):
        return self.name


class AccessRule(models.Model):
    """Конкретное правило: 'Кто-то' может 'Читать' 'Заказы'"""

    resource = models.ForeignKey(Resource, on_delete=models.CASCADE, related_name="rules")
    action = models.ForeignKey(Action, on_delete=models.CASCADE, related_name="rules")

    class Meta:
        unique_together = ("resource", "action")
        verbose_name = "Правило доступа"

    def __str__(self):
        return f"{self.resource.name} -> {self.action.name}"


class Role(models.Model):
    """Группа прав: Admin, Operator, Customer"""

    name = models.CharField(max_length=50, unique=True, verbose_name="Название роли")
    access_rules = models.ManyToManyField(
        AccessRule, related_name="roles", verbose_name="Список правил"
    )

    def __str__(self):
        return self.name
